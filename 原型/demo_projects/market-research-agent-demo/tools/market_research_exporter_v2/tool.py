def tool(**metadata):
    def wrap(fn):
        fn.__tool_metadata__ = metadata
        return fn
    return wrap

@tool(name="market_research_exporter_v2")
def run(**kwargs):
    return {"ok": True}
