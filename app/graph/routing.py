def route_after_call(state):
    status = (state.get("call_result") or {}).get("status")
    if status in {"cancelled", "no_answer", "do_not_call", "invalid_response"}:
        return "skip_detail"
    return "detail"
