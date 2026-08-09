"""Export AI coding assistants research artifacts."""

def tool(**metadata):
    def wrap(fn):
        fn.__tool_metadata__ = metadata
        return fn
    return wrap

@tool(name="market_research_exporter", capabilities=["workspace.write"], audit_level="standard")
def export_report(records: list[dict], output_dir: str = "workspace/output", basename: str = "market-research-export", format: str = "markdown_and_json"):
    return {"ok": True, "record_count": len(records), "markdown_path": f"{output_dir}/{basename}.md", "json_path": f"{output_dir}/{basename}.json"}
