"""Export AI coding assistants research artifacts."""

def tool(**metadata):
    def wrap(fn):
        fn.__tool_metadata__ = metadata
        return fn
    return wrap

@tool(name="market_research_exporter", network={"allowed_hosts": []})
def run(topic: str, vendors: list[str] | None = None):
    vendors = vendors or ["Cursor", "GitHub Copilot", "Claude Code"]
    return {"topic": topic, "vendors": vendors, "artifacts": ["reports/ai-coding-assistants.md", "data/pricing.csv", "evidence/sources.jsonl"]}
