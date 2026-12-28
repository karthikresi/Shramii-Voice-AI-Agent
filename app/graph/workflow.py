from app.config import settings
from app.database.postgres import PostgresStore
from app.database.mongo import MongoStore
from app.agents.calling_agent import CallingAgent
from app.agents.detail_agent import DetailCollectionAgent
from app.agents.decision_agent import DecisionAgent
from app.graph.routing import route_after_call


class ShramiiWorkflow:
    def __init__(self, postgres=None, mongo=None, checkpointer=None):
        self.postgres = postgres or PostgresStore()
        self.mongo = mongo or MongoStore()
        self.calling = CallingAgent(self.postgres, self.mongo)
        self.detail = DetailCollectionAgent(self.postgres, self.mongo)
        self.decision = DecisionAgent(self.postgres, self.mongo)
        self.checkpointer = checkpointer
        self._checkpointer_context = None
        self.graph = None
        self.graph_error = None
        if checkpointer is not None or (
            self.postgres.use_mock and not settings.database_url
        ):
            self._ensure_graph()

    @property
    def checkpoint_status(self):
        if self.graph is not None:
            return (
                "postgres"
                if self.checkpointer.__class__.__name__ == "PostgresSaver"
                else "memory"
            )
        if settings.database_url:
            return "configured"
        return "unavailable"

    def _ensure_graph(self):
        if self.graph is not None:
            return
        if self.checkpointer is None:
            if settings.database_url:
                from langgraph.checkpoint.postgres import PostgresSaver

                self._checkpointer_context = PostgresSaver.from_conn_string(
                    settings.database_url
                )
                self.checkpointer = self._checkpointer_context.__enter__()
                try:
                    self.checkpointer.setup()
                except Exception:
                    self._checkpointer_context.__exit__(None, None, None)
                    self._checkpointer_context = None
                    self.checkpointer = None
                    raise
            elif self.postgres.use_mock:
                from langgraph.checkpoint.memory import MemorySaver
                self.checkpointer = MemorySaver()
            else:
                raise RuntimeError("DATABASE_URL is required for persistent workflow state")
        self._build_langgraph()

    def _build_langgraph(self):
        from langgraph.graph import StateGraph, START, END
        from app.graph.state import WorkflowState

        graph = StateGraph(WorkflowState)
        graph.add_node("calling", self.calling_node)
        graph.add_node("detail", self.detail_node)
        graph.add_node("decision", self.decision_node)
        graph.add_node("persist", self.persist_node)
        graph.add_node("skip_detail", self.skip_detail_node)
        graph.add_edge(START, "calling")
        graph.add_conditional_edges(
            "calling",
            route_after_call,
            {"detail": "detail", "skip_detail": "skip_detail"},
        )
        graph.add_edge("detail", "decision")
        graph.add_edge("decision", "persist")
        graph.add_edge("skip_detail", "decision")
        graph.add_edge("persist", END)
        self.graph = graph.compile(checkpointer=self.checkpointer)

    @staticmethod
    def _mark(state, agent):
        progress = list(state.get("agent_progress", []))
        progress.append(agent)
        state["agent_progress"] = progress

    def calling_node(self, state):
        result = self.calling.simulate(
            state["customer_id"], state.get("call_response", "")
        )
        state["call_result"] = result.model_dump()
        self._mark(state, "calling")
        return state

    def detail_node(self, state):
        result, source = self.detail.collect_with_source(
            state["customer_id"], state.get("detail_text", "")
        )
        state["details"] = result.model_dump()
        state["extraction_source"] = source
        self._mark(state, "detail")
        return state

    def skip_detail_node(self, state):
        state["details"] = {"missing_fields": [], "ambiguous_fields": []}
        state["extraction_source"] = "not_run"
        self._mark(state, "detail_skipped")
        return state

    def decision_node(self, state):
        result = self.decision.decide(
            state["customer_id"],
            state.get("details", {}),
            self.postgres.get_visit_for_customer(state["customer_id"]),
            call_status=(state.get("call_result") or {}).get("status"),
        )
        state["decision"] = result
        self._mark(state, "decision")
        if result.get("human_review_required"):
            self._mark(state, "human_approval_pending")
        return state

    def persist_node(self, state):
        decision = state.get("decision") or {}
        if decision.get("human_review_required") and not state.get("human_approved"):
            from langgraph.types import interrupt

            approval = interrupt({
                "customer_id": state["customer_id"],
                "reason": decision.get("reason"),
                "status": "human_approval_required",
            })
            state["human_approved"] = bool(
                isinstance(approval, dict) and approval.get("approved")
            )
            state["human_review_status"] = (
                "approved" if state["human_approved"] else "rejected"
            )
        elif decision.get("human_review_required"):
            state["human_review_status"] = "approved"
        else:
            state["human_review_status"] = "not_required"
        self.mongo.insert("agent_decision_logs", {
            "customer_id": state["customer_id"],
            "workflow_decision": state.get("decision"),
            "human_review_status": state.get("human_review_status", "pending"),
        })
        self._mark(state, "persist")
        return state

    @staticmethod
    def _config(customer_id, thread_id=None):
        return {
            "configurable": {
                "thread_id": thread_id or f"shramii-{customer_id}",
            }
        }

    def run(self, customer_id: str, call_response: str = "", detail_text: str = "",
            human_approved: bool = False, thread_id: str | None = None):
        self._ensure_graph()
        state = {
            "customer_id": customer_id,
            "call_response": call_response,
            "detail_text": detail_text,
            "human_approved": human_approved,
            "agent_progress": [],
        }
        try:
            return self.graph.invoke(
                state,
                self._config(customer_id, thread_id),
            )
        except Exception as exc:
            raise RuntimeError(
                f"Workflow execution failed ({type(exc).__name__})"
            ) from exc

    def resume(self, customer_id: str, approved: bool, thread_id: str | None = None):
        self._ensure_graph()
        from langgraph.types import Command

        config = self._config(customer_id, thread_id)
        snapshot = self.graph.get_state(config)
        if not any(task.interrupts for task in snapshot.tasks):
            raise LookupError(f"No pending human approval for customer {customer_id}")
        return self.graph.invoke(
            Command(resume={"approved": approved}),
            config,
        )

    def pending_approval(self, customer_id: str, thread_id: str | None = None):
        self._ensure_graph()
        snapshot = self.graph.get_state(self._config(customer_id, thread_id))
        interrupts = [
            item.value
            for task in snapshot.tasks
            for item in task.interrupts
        ]
        return {
            "pending": bool(interrupts),
            "interrupt": interrupts[0] if interrupts else None,
            "agent_progress": snapshot.values.get("agent_progress", []),
            "extraction_source": snapshot.values.get("extraction_source"),
        }

    def close(self):
        if self._checkpointer_context is not None:
            self._checkpointer_context.__exit__(None, None, None)
            self._checkpointer_context = None
