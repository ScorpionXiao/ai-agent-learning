"""Stage 3: the same workflow, built with LangGraph."""
from importlib import import_module
from typing import TypedDict

from langgraph.graph import END, START, StateGraph

wf = import_module("06_workflow")   # your four node functions live here


# The State: every key that can appear, with its type.
# In 06_workflow.py this was an ordinary dict with no declared shape.
class State(TypedDict, total=False):
    feedback: str
    query: str | None

    # TODO 1: add the other two keys that extract_node writes.
    language: str
    complaint_type: str
    evidence: list[str]
    ours: int | None
    theirs: int | None
    finding: str
    status: str
    cause: str
    explanation: str


def mark_no_query(state: State) -> dict:
    """A tiny node: record why we stopped."""
    return {"status": "no_query"}


def mark_needs_human(state: State) -> dict:
    return {"status": "needs_human"}


def mark_attributed(state: State) -> dict:
    return {"status": "attributed"}

def route_after_extract(state: State) -> str:
    # TODO: return "no_query" if the state has no query,
    #       otherwise return "retrieve".
    if state["query"] is None:
        return "no_query"
    return "retrieve"

def route_after_rules(state: State) -> str:
    if state["finding"] == "insufficient_evidence":
        return "needs_human"
    else:
        return "attribute"


builder = StateGraph(State)

# A node is a name plus a function.
builder.add_node("extract", wf.extract_node)
builder.add_node("retrieve", wf.retrieve_node)
builder.add_node("rules", wf.rule_node)
builder.add_node("attribute", wf.attribute_node)
builder.add_node("needs_human", mark_needs_human)
builder.add_node("attributed", mark_attributed)

builder.add_node("no_query", mark_no_query)

builder.add_conditional_edges("extract", route_after_extract, ["retrieve", "no_query"])
builder.add_edge("no_query", END)

# Edges say what runs after what. START and END are built in.
builder.add_edge(START, "extract")
builder.add_edge("retrieve", "rules")
builder.add_conditional_edges("rules", route_after_rules, ["attribute", "needs_human"])
builder.add_edge("attribute", "attributed")
builder.add_edge("attributed", END)

builder.add_edge("needs_human", END)


graph = builder.compile()

if __name__ == "__main__":
    # TODO 2: call the graph on one feedback and print the result.
    # It replaces run(feedback):   result = graph.invoke({"feedback": "..."})
    for feedback in [
        "我搜浦东机场什么都没搜到，太难用了",
        "我搜索青岛流亭机场，但是流亭机场已经停用了",
        "找不到机场啊",
    ]:
        result = graph.invoke({"feedback": feedback})
        print(result)
        print()