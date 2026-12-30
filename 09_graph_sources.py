"""Stage 4: the LangGraph workflow, now fed by the unified evidence sources.

Compared with 07_graph.py, only two nodes change:

    retrieve   asks every source through gather_evidence() and stores
               a list of dicts, all in the same six-key shape
    rules      reads those keys directly, with no regular expressions

extract and attribute are reused. The graph's edges are the same as before.
"""
import json
from importlib import import_module
from typing import TypedDict

from langgraph.graph import END, START, StateGraph

wf = import_module("06_workflow")       # extract_node, prompt and schema
sources = import_module("08_sources")   # gather_evidence


class State(TypedDict, total=False):
    feedback: str
    query: str | None
    language: str
    complaint_type: str
    evidence: list[dict]      # was list[str]: now one dict per source
    ours: int | None
    theirs: int | None
    finding: str
    cause: str
    explanation: str
    status: str


def pick(evidence: list[dict], source: str) -> dict | None:
    """Return the answer from one source, or None if it was not asked."""
    for answer in evidence:
        if answer["source"] == source:
            return answer
    return None


# ---------------------------------------------------------------------
# Changed node 1: retrieval goes through the sources
# ---------------------------------------------------------------------
def retrieve_node(state: State) -> dict:
    return {"evidence": sources.gather_evidence(state["query"])}


# ---------------------------------------------------------------------
# Changed node 2: the same rules as before, reading keys, not text
# ---------------------------------------------------------------------
def rule_node(state: State) -> dict:
    own = pick(state["evidence"], "own_log")
    competitor = pick(state["evidence"], "competitor")

    ours = own["result_count"] if own["found"] else None
    theirs = competitor["result_count"] if competitor["found"] else None

    if ours is None:
        finding = "insufficient_evidence"
    elif ours > 0:
        finding = "no_issue_by_count"        # R2
    elif theirs is None:
        finding = "insufficient_evidence"
    elif theirs > 0:
        finding = "possible_recall_issue"    # R1
    else:
        finding = "invalid_query"            # R4

    return {"ours": ours, "theirs": theirs, "finding": finding}


# ---------------------------------------------------------------------
# Attribution: the same prompt and schema as 06_workflow.py.
# Only the way the evidence is written into the message changes.
# ---------------------------------------------------------------------
SOURCE_NOTE = (
    "Evidence arrives as one line per source. "
    "own_log is our own search log, competitor is the competitor's results, "
    "and catalog says whether that airport exists in our own data. "
)


def evidence_as_text(evidence: list[dict]) -> str:
    lines = []
    for answer in evidence:
        lines.append(
            f"{answer['source']}: asked={answer['query']!r} found={answer['found']} "
            f"result_count={answer['result_count']} top={answer['top']!r}"
        )
    return "\n".join(lines)


def attribute_node(state: State) -> dict:
    message = f"""Feedback: {state['feedback']}
Search term: {state['query']}
Complaint type: {state['complaint_type']}
Rule finding: {state['finding']}

Evidence:
{evidence_as_text(state['evidence'])}

Business rules:
{wf.RULES}
"""
    response = wf.client.messages.create(
        model=wf.MODEL,
        max_tokens=16000,
        system=wf.ATTRIBUTE_SYSTEM + " " + SOURCE_NOTE,
        messages=[{"role": "user", "content": message}],
        output_config={"format": {"type": "json_schema", "schema": wf.ATTRIBUTE_SCHEMA}},
    )
    text = next(block.text for block in response.content if block.type == "text")
    return json.loads(text)


# ---------------------------------------------------------------------
# Routers and end markers: unchanged from 07_graph.py
# ---------------------------------------------------------------------
def route_after_extract(state: State) -> str:
    return "no_query" if state["query"] is None else "retrieve"


def route_after_rules(state: State) -> str:
    return "needs_human" if state["finding"] == "insufficient_evidence" else "attribute"


builder = StateGraph(State)
builder.add_node("extract", wf.extract_node)
builder.add_node("retrieve", retrieve_node)
builder.add_node("rules", rule_node)
builder.add_node("attribute", attribute_node)
builder.add_node("no_query", lambda state: {"status": "no_query"})
builder.add_node("needs_human", lambda state: {"status": "needs_human"})
builder.add_node("attributed", lambda state: {"status": "attributed"})

builder.add_edge(START, "extract")
builder.add_conditional_edges("extract", route_after_extract, ["retrieve", "no_query"])
builder.add_edge("retrieve", "rules")
builder.add_conditional_edges("rules", route_after_rules, ["attribute", "needs_human"])
builder.add_edge("attribute", "attributed")
builder.add_edge("attributed", END)
builder.add_edge("needs_human", END)
builder.add_edge("no_query", END)

graph = builder.compile()


if __name__ == "__main__":
    FEEDBACK = [
        "我搜浦东机场什么都没搜到，太难用了",            # we have it, returned 0
        "我搜广州白云机场没有结果",                      # not in our catalog
        "搜首都机场第一个出来的是大兴机场",              # wrong first result
        "搜asdfgh123什么都没有",                         # not a real place
        "我搜索青岛流亭机场，但是流亭机场已经停用了",    # no evidence at all
        "找不到机场啊",                                  # no search term
    ]
    for feedback in FEEDBACK:
        result = graph.invoke({"feedback": feedback})
        print(feedback)
        print(f"  query:    {result.get('query')!r}")
        print(f"  finding:  {result.get('finding', '-')}")
        print(f"  cause:    {result.get('cause', '-')}")
        print(f"  status:   {result['status']}")
        if "explanation" in result:
            print(f"  why:      {result['explanation']}")
        print()
