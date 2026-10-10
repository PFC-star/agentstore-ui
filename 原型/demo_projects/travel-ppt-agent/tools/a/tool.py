"""DevKit custom tool source.

Generated contracts live under trismind/generated/tools/<name>/tool.yaml.
"""

def tool(**metadata):
    def wrap(fn):
        fn.__tool_metadata__ = metadata
        return fn
    return wrap

@tool(name="a", network={"allowed_hosts": []})
def run(query: str):
    return {"ok": True, "tool": "a", "query": query}
