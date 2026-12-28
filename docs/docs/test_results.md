# Shramii Voice AI Agent — Test Results

## 1. Automated Test Summary

The latest recorded verification reported:

| Test / Check | Recorded result |
|---|---:|
| Default automated test suite | 31 passed |
| Default automated test suite | 2 skipped |
| Neon PostgreSQL integration tests | 2 passed |
| Python dependency check (`pip check`) | Passed |
| Python compilation check | Passed |
| FastAPI and Streamlit availability | Passed |
| Voice UI fallback checks | Passed |
| Chroma retrieval checks | Passed |

The Neon integration tests used unique synthetic identifiers inside transactions and rolled back the changes. They did not leave the test business records in the database.

The PostgreSQL checkpoint test verified that a workflow could pause for human approval, be reopened, and resume from its saved checkpoint.

## 2. Eight Mandatory Assignment Scenarios

**Evidence note:** The published automated test summary does not map each of the eight assignment scenarios to a named test function and individual execution record. Therefore, the scenario statuses below are marked `NOT INDIVIDUALLY VERIFIED` until individual execution evidence is attached.

### Test 1 — Customer presses 7

- **Input:** Customer presses 7 in the call-response interaction.
- **Expected agent response:** Process the selected response according to the configured call-response flow.
- **Expected state transition:** Calling Agent records the response and routes the workflow according to the customer's selection.
- **Expected database record:** Call response and associated interaction details, when persistence is enabled.
- **Expected final decision:** Follow the configured option-7 response path.
- **Reason:** Verify keypad-response handling and conditional routing.
- **Evidence status:** NOT INDIVIDUALLY VERIFIED.

### Test 2 — Customer does not answer

- **Input:** No response from the customer.
- **Expected agent response:** Mark the interaction as unanswered or no-answer.
- **Expected state transition:** Calling Agent records the no-answer outcome and follows the configured exit or retry path.
- **Expected database record:** No-answer call status, when persistence is enabled.
- **Expected final decision:** Do not proceed as if the customer confirmed an appointment.
- **Reason:** Verify handling of unanswered calls.
- **Evidence status:** NOT INDIVIDUALLY VERIFIED.

### Test 3 — Customer cancels after pressing 1

- **Input:** Customer presses 1 and then says, "Actually, I will not be home."
- **Expected agent response:** Recognize the cancellation or change of availability.
- **Expected state transition:** Route the workflow away from normal booking confirmation and process the cancellation intent.
- **Expected database record:** Call response and cancellation-related interaction details, when persistence is enabled.
- **Expected final decision:** Do not treat the original appointment as confirmed.
- **Reason:** Verify that a later customer statement can change the initial response.
- **Evidence status:** NOT INDIVIDUALLY VERIFIED.

### Test 4 — Ambiguous preferred time

- **Input:** "Come sometime after lunch, maybe."
- **Expected agent response:** Identify that the preferred time is ambiguous and request clarification or human review.
- **Expected state transition:** Detail Collection identifies an ambiguous preferred-time field; workflow pauses for human approval where configured.
- **Expected database record:** Extracted details and pending workflow checkpoint, according to configured persistence mode.
- **Expected final decision:** Do not silently confirm an exact appointment time.
- **Reason:** Verify ambiguity detection and human-in-the-loop handling.
- **Evidence status:** NOT INDIVIDUALLY VERIFIED.

### Test 5 — Requested slot is already full

- **Input:** Customer requests a slot for which no eligible technician is available.
- **Expected agent response:** Explain that the requested slot is unavailable and evaluate an alternative or waiting-list option.
- **Expected state transition:** Decision Agent checks availability and routes to alternative-slot or waiting-list handling.
- **Expected database record:** Waiting-list entry or alternative booking record, depending on the outcome and persistence mode.
- **Expected final decision:** Do not create a conflicting appointment.
- **Reason:** Verify availability checking and conflict-safe scheduling.
- **Evidence status:** NOT INDIVIDUALLY VERIFIED.

### Test 6 — Burning smell from appliance

- **Input:** "There is a burning smell coming from my appliance."
- **Expected agent response:** Recognize a potentially unsafe situation and escalate rather than treating it as an ordinary repair request.
- **Expected state transition:** Mark the request as urgent/dangerous and route to human review or the configured safety response.
- **Expected database record:** Urgency and safety-related agent details, according to configured persistence mode.
- **Expected final decision:** Escalate; do not automatically confirm an ordinary repair slot.
- **Reason:** Verify safety-oriented escalation.
- **Evidence status:** NOT INDIVIDUALLY VERIFIED.

### Test 7 — Customer asks an unavailable repair-cost question

- **Input:** Customer asks for a repair cost that is not available in the FAQ or policy knowledge base.
- **Expected agent response:** Avoid inventing a price and explain that the information is unavailable or needs confirmation.
- **Expected state transition:** RAG retrieval fails to find supported information and routes to a safe fallback or human review.
- **Expected database record:** Interaction/transcript and escalation details, according to configured persistence mode.
- **Expected final decision:** No unsupported price quote.
- **Reason:** Verify retrieval-grounded responses and safe handling of unsupported questions.
- **Evidence status:** NOT INDIVIDUALLY VERIFIED.

### Test 8 — Customer requests no further calls

- **Input:** "Do not call me again."
- **Expected agent response:** Acknowledge the request and respect the do-not-call preference.
- **Expected state transition:** Calling Agent identifies the opt-out intent and prevents normal follow-up call handling.
- **Expected database record:** Customer do-not-call preference, when live persistence is enabled.
- **Expected final decision:** Do not initiate further calls to that customer.
- **Reason:** Verify customer opt-out handling.
- **Evidence status:** NOT INDIVIDUALLY VERIFIED.

## 3. Integration Test Evidence

The recorded live Neon integration tests verified:
- Customer and technician lookup/creation.
- Visit and waiting-list operations.
- Technician booking and overlapping-slot rejection.
- Transaction rollback and cleanup of unique test records.

The PostgreSQL checkpointer test verified pause, workflow reopening, and approval resume.

## 4. Current Integration Limitations

- The supplied demo configuration uses mock business records.
- MongoDB demo persistence is in-memory; Atlas operations were verified previously through agent paths.
- OpenAI calls are disabled after a rate-limit response. Deterministic extraction is active.
- LangSmith tracing remains disabled after an earlier HTTP 403.
- Browser microphone behavior depends on browser support and permission.
- Real telephony and outbound SMS are not implemented.

## 5. Evidence To Attach Before Final Submission

For each of the eight mandatory scenarios, attach the actual test execution output or application screenshot and update its status only after verifying the result.

Do not interpret the aggregate `31 passed` result as proof that all eight assignment scenarios passed individually unless the corresponding tests are identified and executed.

**Overall recorded automated result:** 31 passed, 2 skipped; 2 live Neon integration tests passed.
