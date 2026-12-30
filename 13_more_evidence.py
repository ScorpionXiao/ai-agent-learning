"""Stage 5, second half: look for more evidence before giving up.

Until now, "insufficient_evidence" went straight to a human. This graph
makes one more attempt first:

    retrieve -> rules --- enough evidence --------> attribute -> verify ...
                 ^  |
                 |  +---- not enough, first time --> retrieve_more --+
                 |                                                   |
                 +---------------------------------------------------+
                 |
                 +------- still not enough --------> needs_human

retrieve_more does two things:
    1. asks the model for other names of the same place, and looks those up
       ("上海浦东机场" has no record, but "浦东机场" does)
    2. if that fails, looks the place up in a small wiki, so the human at
       least gets some background

A case handed to a human now carries a note saying what was already tried.
"""
import re
from importlib import import_module

from langgraph.graph import END, START, StateGraph

sources = import_module("08_sources")
base = import_module("09_graph_sources")
loop = import_module("12_verify_loop")     # attribute, verify, ask_model

MAX_NAMES = 8        # looking a name up is free, so be generous


class State(loop.State, total=False):
    names_tried: list[str]    # other names we looked up; missing = not tried yet
    handoff: str              # the note for the human


# ---------------------------------------------------------------------
# Other names for the same place (model)
# ---------------------------------------------------------------------
NAMES_SYSTEM = (
    "A user searched for a place on a flight website. "
    "List up to 8 other names people type for exactly the same place. "
    "Start with names in the same language as the search term: the shortest everyday "
    "name (for an airport, also without the city), then longer forms and the official name. "
    "After those, add the airport code and names in the other language (Chinese or English). "
    "Never list a different airport, and never list only the city when the user named an airport. "
    "If the text is not a real place, return an empty list. "
)

NAMES_SCHEMA = {
    "type": "object",
    "properties": {"names": {"type": "array", "items": {"type": "string"}}},
    "required": ["names"],
    "additionalProperties": False,
}


def other_names(query: str) -> list[str]:
    names = loop.ask_model(NAMES_SYSTEM, f"Search term: {query}", NAMES_SCHEMA)["names"]
    names = [name for name in names if name.lower() != query.lower()]
    return names[:MAX_NAMES]


# ---------------------------------------------------------------------
# A fourth source: a small wiki, in the usual six keys
# ---------------------------------------------------------------------
def wiki_source(query: str) -> dict:
    lines = (sources.SANDBOX / "wiki.txt").read_text(encoding="utf-8").splitlines()
    for line in lines:
        title, names, note = re.findall(r'"([^"]*)"', line)
        if query in [title] + names.split(","):
            return {
                "source": "wiki",
                "query": query,
                "language": None,
                "found": True,
                "result_count": 1,
                "top": f"{title}（{note}）",
            }
    return {
        "source": "wiki",
        "query": query,
        "language": None,
        "found": False,
        "result_count": None,
        "top": None,
    }


# ---------------------------------------------------------------------
# The new node
# ---------------------------------------------------------------------
def retrieve_more_node(state: State) -> dict:
    names = other_names(state["query"])

    for name in names:
        extra = sources.gather_evidence(name)
        if base.pick(extra, "own_log")["found"] and base.pick(extra, "competitor")["found"]:
            # The new answers go first, because pick() takes the first match.
            # The old "found=False" answers stay in the list, so the model can
            # see that these numbers belong to another spelling.
            return {"names_tried": names, "evidence": extra + state["evidence"]}

    # No spelling had a record. Get background for the human instead.
    wiki = wiki_source(state["query"])
    for name in names:
        if not wiki["found"]:
            wiki = wiki_source(name)
    return {"names_tried": names, "evidence": state["evidence"] + [wiki]}


# ---------------------------------------------------------------------
# Handing off with a note (plain code)
# ---------------------------------------------------------------------
def needs_human_node(state: State) -> dict:
    lines = [f"The user searched for {state['query']}."]
    if state["finding"] == "insufficient_evidence":
        tried = ", ".join(state["names_tried"]) or "none"
        lines.append(f"Not enough records to decide. Other names tried: {tried}.")
        wiki = base.pick(state["evidence"], "wiki")
        if wiki and wiki["found"]:
            lines.append(f"Background: {wiki['top']}.")
    else:
        lines.append(f"The model's answer ({state['cause']}) was not good enough.")
        lines += [f"Problem: {problem}" for problem in state["problems"]]
    return {"status": "needs_human", "handoff": "\n".join(lines)}


def route_after_rules(state: State) -> str:
    if state["finding"] != "insufficient_evidence":
        return "attribute"
    if "names_tried" not in state:
        return "retrieve_more"           # first time: try harder
    return "needs_human"                 # already tried: stop


# ---------------------------------------------------------------------
# The graph
# ---------------------------------------------------------------------
def build_graph(attribute_node=loop.attribute_node, state_class=State):
    """Connect the nodes. The attribute node can be swapped (see 15_skills.py)."""
    builder = StateGraph(state_class)
    builder.add_node("extract", loop.wf.extract_node)
    builder.add_node("retrieve", base.retrieve_node)
    builder.add_node("rules", base.rule_node)
    builder.add_node("retrieve_more", retrieve_more_node)
    builder.add_node("attribute", attribute_node)
    builder.add_node("verify", loop.verify_node)
    builder.add_node("no_query", lambda state: {"status": "no_query"})
    builder.add_node("needs_human", needs_human_node)
    builder.add_node("attributed", lambda state: {"status": "attributed"})

    builder.add_edge(START, "extract")
    builder.add_conditional_edges("extract", base.route_after_extract, ["retrieve", "no_query"])
    builder.add_edge("retrieve", "rules")
    builder.add_conditional_edges(
        "rules", route_after_rules, ["attribute", "retrieve_more", "needs_human"]
    )
    builder.add_edge("retrieve_more", "rules")
    builder.add_edge("attribute", "verify")
    builder.add_conditional_edges(
        "verify", loop.route_after_verify, ["attributed", "attribute", "needs_human"]
    )
    builder.add_edge("attributed", END)
    builder.add_edge("needs_human", END)
    builder.add_edge("no_query", END)
    return builder.compile()


graph = build_graph()


if __name__ == "__main__":
    FEEDBACK = [
        "我搜浦东机场什么都没搜到，太难用了",            # record found at once
        "我搜上海浦东机场，什么都没有",                  # recorded under another name
        "I searched London Heathrow and got nothing",    # the same, in English
        "我搜索青岛流亭机场，但是流亭机场已经停用了",    # no record under any name
    ]
    # batch() runs several feedbacks at the same time, here up to 4.
    results = graph.batch([{"feedback": f} for f in FEEDBACK], {"max_concurrency": 4})

    for feedback, result in zip(FEEDBACK, results):
        print(feedback)
        print(f"  search term: {result['query']}")
        if "names_tried" in result:
            # looked up in this order, stopping at the first one with a record
            print(f"  other names suggested: {result['names_tried']}")
        print("  evidence:")
        for line in base.evidence_as_text(result["evidence"]).splitlines():
            print(f"    {line}")
        loop.print_tries(result.get("tries", []))
        print(f"  status: {result['status']}")
        if "handoff" in result:
            print("  note for the human:")
            for line in result["handoff"].splitlines():
                print(f"    {line}")
        print()
