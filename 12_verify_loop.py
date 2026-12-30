"""Stage 5: check the answer, and send it back if it is not good enough.

Until now the model's first answer was final. This graph adds a check:

    ... rules -> attribute -> verify --- no problems ----------> attributed
                     ^          |
                     |          |------- still failing after
                     |          |        MAX_TRIES, or the cause
                     |          |        is undetermined -------> needs_human
                     +-- retry -+
                  (with the list of problems)

verify looks at two different things:
    the cause         checked by code: does it fit the numbers?
    the explanation   checked by a second model call: is every claim in it
                      shown by the evidence?
"""
import json
from importlib import import_module
from typing import TypedDict

from langgraph.graph import END, START, StateGraph

wf = import_module("06_workflow")          # extract_node, prompt, schema, rules
base = import_module("09_graph_sources")   # retrieve_node, rule_node, helpers

MAX_TRIES = 3


class State(TypedDict, total=False):
    feedback: str
    query: str | None
    language: str
    complaint_type: str
    evidence: list[dict]
    ours: int | None
    theirs: int | None
    finding: str
    cause: str
    explanation: str
    problems: list[str]       # what verify found wrong with the latest answer
    tries: list[dict]         # every answer so far, with its problems
    rules_text: str           # the rules the answer was based on, if not wf.RULES
    status: str


def ask_model(system: str, message: str, schema: dict) -> dict:
    """One model call that must answer in the given JSON shape."""
    response = wf.client.messages.create(
        model=wf.MODEL,
        max_tokens=16000,
        system=system,
        messages=[{"role": "user", "content": message}],
        output_config={"format": {"type": "json_schema", "schema": schema}},
    )
    text = next(block.text for block in response.content if block.type == "text")
    return json.loads(text)


# ---------------------------------------------------------------------
# attribute: as before, plus the problems when this is a retry
# ---------------------------------------------------------------------
def case_message(state: State, rules: str) -> str:
    """Everything the model needs to know about one case, as text."""
    message = f"""Feedback: {state['feedback']}
Search term: {state['query']}
Complaint type: {state['complaint_type']}
Rule finding: {state['finding']}

Evidence:
{base.evidence_as_text(state['evidence'])}

Business rules:
{rules}
"""
    if state.get("problems"):
        problem_lines = "\n".join(f"- {problem}" for problem in state["problems"])
        message += f"""
Your previous answer was checked and rejected.
Previous cause: {state['cause']}
Previous explanation: {state['explanation']}
Problems found:
{problem_lines}
Write a new answer that fixes these problems.
"""
    return message


def attribute_node(state: State) -> dict:
    return ask_model(
        wf.ATTRIBUTE_SYSTEM + " " + base.SOURCE_NOTE,
        case_message(state, wf.RULES),
        wf.ATTRIBUTE_SCHEMA,
    )


# ---------------------------------------------------------------------
# verify, part 1: does the cause fit the numbers? (plain code)
# ---------------------------------------------------------------------
def check_cause(state: State) -> list[str]:
    own = base.pick(state["evidence"], "own_log")
    competitor = base.pick(state["evidence"], "competitor")
    catalog = base.pick(state["evidence"], "catalog")
    in_catalog = catalog["found"] if catalog else None      # None = not asked
    ours, theirs = state["ours"], state["theirs"]
    # Compare airport codes when both sides have one: "三亚凤凰国际机场 SYX"
    # and "三亚凤凰机场 SYX" are the same place under different names.
    code = base.sources.airport_code
    if code(own["top"]) and code(competitor["top"]):
        same_top = code(own["top"]) == code(competitor["top"])
    else:
        same_top = own["top"] == competitor["top"]

    # What must be true for each cause to be possible.
    fits = {
        "missing_data": ours == 0 and in_catalog is False,
        "query_not_understood": ours == 0 and in_catalog is True,
        "ranking_issue": ours > 0 and not same_top,
        "invalid_query": ours == 0 and theirs == 0,
        # Not "and same_top": the competitor can be the one that is wrong.
        "no_fault": ours > 0,
        "undetermined": True,
    }
    if fits[state["cause"]]:
        return []
    return [
        f"The cause {state['cause']} does not fit the evidence: our results={ours}, "
        f"competitor results={theirs}, airport in our catalog={in_catalog}, "
        f"same top result={same_top}."
    ]


# ---------------------------------------------------------------------
# verify, part 2: is every claim shown by the evidence? (second model call)
# ---------------------------------------------------------------------
VERIFY_SYSTEM = (
    "You check another analyst's explanation of a flight search problem. "
    "You receive the user's feedback, a rule finding computed by code, the evidence, "
    "the business rules, the chosen cause and the explanation. "
    "List every factual claim in the explanation that this material does not show. "
    "The feedback shows what the user said, not that it is true. "
    "result_count is how many results there were, and top is the name of the first one only; "
    "the names of the other results are unknown. "
    "The chosen cause is checked separately. Do not list the cause itself, "
    "a restatement of its definition, or a correct reference to a business rule. "
    "Do not comment on style. If every claim is supported, return an empty list. "
)

VERIFY_SCHEMA = {
    "type": "object",
    "properties": {
        "unsupported_claims": {
            "type": "array",
            "items": {"type": "string"},
            "description": "One sentence per claim: the claim, and what the evidence really shows.",
        },
    },
    "required": ["unsupported_claims"],
    "additionalProperties": False,
}


def check_explanation(state: State) -> list[str]:
    # The checker must see everything the first model saw. Anything left out
    # here gets reported as "not shown", even when it is true.
    message = f"""Feedback: {state['feedback']}
Search term: {state['query']}
Complaint type: {state['complaint_type']}
Rule finding: {state['finding']}

Evidence:
{base.evidence_as_text(state['evidence'])}

Business rules:
{state.get('rules_text') or wf.RULES}

Cause definitions:
{wf.ATTRIBUTE_SCHEMA['properties']['cause']['description']}

Chosen cause: {state['cause']}
Explanation to check: {state['explanation']}
"""
    return ask_model(VERIFY_SYSTEM, message, VERIFY_SCHEMA)["unsupported_claims"]


def verify_node(state: State) -> dict:
    # The free check goes first. If the cause is wrong, the explanation has
    # to be rewritten anyway, so there is no point paying to check it.
    problems = check_cause(state) or check_explanation(state)
    this_try = {
        "cause": state["cause"],
        "explanation": state["explanation"],
        "problems": problems,
    }
    return {"problems": problems, "tries": state.get("tries", []) + [this_try]}


def route_after_verify(state: State) -> str:
    if state["cause"] == "undetermined":
        return "needs_human"             # the model itself says it can't tell
    if not state["problems"]:
        return "attributed"
    if len(state["tries"]) >= MAX_TRIES:
        return "needs_human"             # without a limit this could loop forever
    return "attribute"


# ---------------------------------------------------------------------
# The graph: 09_graph_sources.py plus verify and the way back
# ---------------------------------------------------------------------
builder = StateGraph(State)
builder.add_node("extract", wf.extract_node)
builder.add_node("retrieve", base.retrieve_node)
builder.add_node("rules", base.rule_node)
builder.add_node("attribute", attribute_node)
builder.add_node("verify", verify_node)
builder.add_node("no_query", lambda state: {"status": "no_query"})
builder.add_node("needs_human", lambda state: {"status": "needs_human"})
builder.add_node("attributed", lambda state: {"status": "attributed"})

builder.add_edge(START, "extract")
builder.add_conditional_edges("extract", base.route_after_extract, ["retrieve", "no_query"])
builder.add_edge("retrieve", "rules")
builder.add_conditional_edges("rules", base.route_after_rules, ["attribute", "needs_human"])
builder.add_edge("attribute", "verify")
builder.add_conditional_edges(
    "verify", route_after_verify, ["attributed", "attribute", "needs_human"]
)
builder.add_edge("attributed", END)
builder.add_edge("needs_human", END)
builder.add_edge("no_query", END)

graph = builder.compile()


def print_tries(tries: list[dict]) -> None:
    for number, one in enumerate(tries, start=1):
        print(f"  try {number}: {one['cause']}")
        print(f"    {one['explanation']}")
        for problem in one["problems"]:
            print(f"    PROBLEM: {problem}")
        if not one["problems"]:
            print("    no problems found")


if __name__ == "__main__":
    print("=== 1. The real mistake from Stage 4, checked and corrected ===")
    state = {
        "feedback": "搜首都机场第一个出来的是大兴机场",
        "query": "首都机场",
        "complaint_type": "wrong_results",
        "cause": "ranking_issue",
        "explanation": (
            "We returned results but our top result differs from the competitor's: "
            "own_log top='北京大兴国际机场 PKX' while competitor top='北京首都国际机场 PEK', "
            "and the catalog confirms PEK exists in our data, "
            "so the correct airport was ranked below Daxing."
        ),
    }
    state.update(base.retrieve_node(state))
    state.update(base.rule_node(state))
    state.update(verify_node(state))
    while route_after_verify(state) == "attribute":
        state.update(attribute_node(state))
        state.update(verify_node(state))
    print_tries(state["tries"])
    print("  ends at:", route_after_verify(state))

    print("\n=== 2. The whole graph ===")
    for feedback in [
        "我搜浦东机场什么都没搜到，太难用了",
        "我搜广州白云机场没有结果",
        "搜首都机场第一个出来的是大兴机场",
        "搜asdfgh123什么都没有",
        "我搜索青岛流亭机场，但是流亭机场已经停用了",
        "找不到机场啊",
    ]:
        result = graph.invoke({"feedback": feedback})
        print(feedback)
        print_tries(result.get("tries", []))
        print(f"  status: {result['status']}\n")
