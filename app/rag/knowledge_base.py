from pathlib import Path


class KnowledgeBase:
    def __init__(self, faq_path=None):
        self.path = Path(faq_path or Path(__file__).resolve().parents[2] / "data" / "faq.md")

    def load_documents(self):
        text = self.path.read_text(encoding="utf-8")
        blocks = [block.strip() for block in text.split("\n## ") if block.strip()]
        return [{"text": block, "source": self.path.name} for block in blocks]
