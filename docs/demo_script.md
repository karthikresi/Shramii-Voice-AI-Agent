# Three-Minute Demo Run Sheet

## Before recording

1. In PowerShell, start the API and Streamlit using the two commands in
   [README.md](../README.md).
2. Open `http://127.0.0.1:8501`. Confirm the health line says PostgreSQL and
   MongoDB are `mock` for this safe demo. Do not claim live database writes.
3. Use Chrome or Edge and allow microphone permission if prompted.

## Record (about 3 minutes)

**0:00–0:25 — Introduce**

Say: “This is a browser voice and text simulation for a home appliance repair
assistant. It does not place telephone calls. The visible status identifies
which integrations are live, mocked, or using fallback.”

**0:25–1:35 — Complete a repair request**

1. In Streamlit, click **Open voice console**.
2. Choose a sample customer and click **Start microphone**.
3. Say: “My washing machine is not draining. Please visit in the afternoon.”
   If recognition is unavailable, type that exact request instead.
4. Show the transcription and click **Send to repair agents**.
5. Point out Call Intake, Detail Collection, Scheduling, the extraction source,
   and the final decision.
6. Click **Speak last response** to demonstrate browser speech synthesis.

**1:35–2:20 — Human review**

1. In the request box, enter: “Come sometime after lunch, maybe.”
2. Submit it and show the human-approval interrupt.
3. Click **Approve human review** and show the resumed workflow. The pending
   checkpoint can also be restored after refreshing the console.

**2:20–3:00 — Supporting features and limitations**

Return to the Streamlit tab and show the RAG panel, waiting list, and health
integration labels. State that OpenAI extraction is disabled after a rate limit and deterministic
local fallbacks are active. LangSmith workflow runs were observed during final
verification; show trace screenshots only if you have confirmed one successful
and one genuinely failed run.

Do not claim real telephony or successful OpenAI extraction.
