import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.graph.workflow import ShramiiWorkflow

workflow = ShramiiWorkflow()
for customer_id, call_response, detail_text in [
    ("CUST-001", "1", "Washing machine is not draining water"),
    ("CUST-002", "Do not call me again", ""),
    ("CUST-003", "Actually, I will not be home", ""),
    ("CUST-004", "1", "Come sometime after lunch, maybe."),
]:
    print(workflow.run(customer_id, call_response, detail_text))
