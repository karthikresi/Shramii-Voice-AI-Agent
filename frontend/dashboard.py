import os
import requests
import streamlit as st

st.set_page_config(page_title="Shramii Voice AI", layout="wide")
API = os.getenv("SHRAMII_API_URL", "http://127.0.0.1:8000")

st.title("Shramii - Voice AI Repair Assistant")
st.caption("Browser voice and text simulation for a fictional appliance-repair service; no telephone calls")

def get(path):
    try:
        response = requests.get(API + path, timeout=3)
        response.raise_for_status()
        return response.json()
    except requests.RequestException as exc:
        st.error(f"FastAPI backend unavailable: {exc}")
        return None

overview = get("/health")
if overview:
    st.success(
        f"API status: {overview['status']} | PostgreSQL: "
        f"{overview['integrations']['postgres']['status']} | MongoDB: "
        f"{overview['integrations']['mongodb']['status']}"
    )
    st.caption(
        f"Extraction: {overview['integrations']['openai']} | "
        f"RAG: {overview['integrations']['rag']['retrieval']} / "
        f"{overview['integrations']['rag']['embeddings']} | "
        f"LangSmith: {overview['integrations']['langsmith']} | "
        f"Checkpoint: {overview['integrations']['workflow_checkpoint']}"
    )

st.subheader("Browser voice interaction")
st.write(
    "Open the voice console in a new browser tab so the browser can request "
    "microphone permission. Speech recognition and spoken replies use browser APIs."
)
st.link_button("Open voice console", API.rstrip("/") + "/voice")

col1, col2 = st.columns(2)
with col1:
    st.subheader("Customers")
    customers = get("/customers") or []
    st.dataframe(customers, use_container_width=True)
with col2:
    st.subheader("Tomorrow's schedule")
    schedule = get("/schedule/tomorrow") or {"schedule": []}
    st.dataframe(schedule["schedule"], use_container_width=True)

st.subheader("Simulated call")
customers = customers or []
customer_id = st.selectbox("Customer", [c["id"] for c in customers])
response = st.selectbox("Customer response",
                        ["1", "2", "3", "7", "No answer", "Do not call me again",
                         "Actually, I will not be home"])
detail_text = st.text_area("Natural-language repair details",
                           "Washing machine is not draining water")
if st.button("Run workflow"):
    try:
        result = requests.post(API + "/workflow/run", json={
            "customer_id": customer_id,
            "call_response": response,
            "detail_text": detail_text,
        }, timeout=30)
        result.raise_for_status()
        data = result.json()
        st.write("Agent progress:", " → ".join(data.get("agent_progress", [])))
        st.write("Extraction source:", data.get("extraction_source", "not reported"))
        st.json(data)
    except requests.RequestException as exc:
        st.error(str(exc))

st.subheader("Waiting list")
waiting = get("/waiting-list") or []
st.dataframe(waiting, use_container_width=True)

st.subheader("FAQ and RAG")
rag_query = st.text_input("Ask a repair or policy question",
                          "How much will the repair cost?")
if st.button("Ask"):
    try:
        result = requests.post(API + "/rag/query",
                               json={"query": rag_query}, timeout=30)
        result.raise_for_status()
        st.json(result.json())
    except requests.RequestException as exc:
        st.error(str(exc))

human = get("/human-review")
if human:
    st.subheader("Human-review cases")
    st.json(human)
