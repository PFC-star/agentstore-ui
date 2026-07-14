def tool(**metadata):
    def wrap(fn):
        fn.__tool_metadata__ = metadata
        return fn
    return wrap

@tool(name="missing")
def run(**kwargs):
    return {"ok": True}
