"""Stage 2: the workflow in plain Python.

One state dict travels through the nodes. Each node reads what it needs
from the state and adds its own results.

    extract_node  ->  retrieve_node  ->  rule_node  ->  attribute_node
    (model)           (code)             (code)         (model)

=====================================================================
WHAT IS LEFT TO DO  (search this file for "STEP" to jump to each one)

  STEP 1  Finish three cause definitions          in ATTRIBUTE_SCHEMA
  STEP 2  Finish the instructions                 in ATTRIBUTE_SYSTEM
  STEP 3  Build the text the model reads          in attribute_node
  STEP 4  Add the second branch                   in run

Do them in this order. The file runs after every step, so you can
test as you go. Nodes 1 to 3 are finished; don't change them.
=====================================================================
"""
import json
import re
from importlib import import_module
from pathlib import Path

import anthropic

extract = import_module("04_extract").extract

client = anthropic.Anthropic()
MODEL = "claude-opus-5-5"

SANDBOX = Path(__file__).parent / "sandbox"
EVIDENCE_FILES = ["search_log.txt", "competitor.txt"]
CATALOG = (SANDBOX / "poi_catalog.txt").read_text(encoding="utf-8").splitlines()
RULES = (SANDBOX / "rules.txt").read_text(encoding="utf-8")


# ---------------------------------------------------------------------
# Node 1: 信息提取 (calls the model)                               DONE
# ---------------------------------------------------------------------
def extract_node(state: dict) -> dict:
    """Add query, language and complaint_type to the state."""
    fields = extract(state["feedback"])
    state.update(fields)
    return state


# ---------------------------------------------------------------------
# Node 2: 证据检索 (plain code)                                    DONE
# ---------------------------------------------------------------------
def lookup_catalog(evidence: list) -> str | None:
    """Take the airport code from the competitor's top result and
    report whether our own catalog has that airport."""
    for line in evidence:
        if line.startswith("competitor.txt"):
            match = re.search(r'top="[^"]* ([A-Z]{3})"', line)
            if match:
                code = match.group(1)
                for entry in CATALOG:
                    if entry.startswith(f"code={code} "):
                        return f"poi_catalog.txt: {entry}"
                return f"poi_catalog.txt: no entry for code {code}"
    return None


def retrieve_node(state: dict) -> dict:
    """Collect the evidence lines for the query.

    Up to three lines end up in state["evidence"]:
      search_log.txt   what our search returned
      competitor.txt   what the competitor returned
      poi_catalog.txt  whether we have that airport in our own data
    """
    # Match the query field exactly. Looking for the bare term anywhere in
    # the line was a bug: "上海" also matched top="上海浦东国际机场 PVG".
    wanted = f'query="{state["query"]}"'.lower()

    evidence = []
    for file_name in EVIDENCE_FILES:
        path = SANDBOX / file_name
        lines = path.read_text(encoding="utf-8").splitlines()
        for line in lines:
            if wanted in line.lower():
                evidence.append(f"{file_name}: {line}")

    catalog_line = lookup_catalog(evidence)
    if catalog_line is not None:
        evidence.append(catalog_line)

    state["evidence"] = evidence
    return state


# ---------------------------------------------------------------------
# Node 3: 规则判断 (plain code)                                    DONE
# ---------------------------------------------------------------------
def count_results(evidence: list, file_name: str) -> int | None:
    """Return the results= number from the evidence line of one file,
    or None if that file has no line in the evidence."""
    for line in evidence:
        if line.startswith(file_name):
            match = re.search(r"results=(\d+)", line)
            if match:
                return int(match.group(1))
    return None


def rule_node(state: dict) -> dict:
    """Apply the fixed rules to the evidence and record a finding."""
    ours = count_results(state["evidence"], "search_log.txt")
    theirs = count_results(state["evidence"], "competitor.txt")

    if ours is None:
        finding = "insufficient_evidence"  # no log line for this query
    elif ours > 0:
        finding = "no_issue_by_count"  # R2: we did return results
    elif theirs is None:
        finding = "insufficient_evidence"  # we returned 0, but nothing to compare with
    elif theirs > 0:
        finding = "possible_recall_issue"  # R1: we returned 0, the competitor found some
    else:
        finding = "invalid_query"  # R4: both returned 0

    state["ours"] = ours
    state["theirs"] = theirs
    state["finding"] = finding
    return state


# ---------------------------------------------------------------------
# Node 4: LLM 问题归因 (calls the model)             STEPS 1, 2, 3 HERE
# ---------------------------------------------------------------------

# STEP 2: finish the instructions.
# The first seven lines describe what the model receives. Two things are
# missing; write them where marked.
ATTRIBUTE_SYSTEM = (
    "You are an analyst for a flight search business. "
    "You will receive one piece of user feedback, and it may be described in vague terms or even be incorrect. "
    "You will also receive evidence lines found for the user's search term. "
    "Lines from search_log.txt are our own search records; "
    "lines from competitor.txt are a competitor's results for the same term. "
    "A line from poi_catalog.txt says whether the airport the competitor found exists in our own data. "
    "You will receive a rule finding. The finding was computed by code from the result counts, "
    "it is reliable about the numbers, and the word 'possible' means it still needs confirming. "
    # STEP 2a: the task. One or two sentences: decide the cause, choose
    #          one value from the list, explain it briefly.
    "Decide the most likely cause of the user's problem and choose exactly one value from the list of causes. "
    "Explain your choice in one or two sentences, quoting the evidence line that supports it. "
    # STEP 2b: the guard rails. One sentence for each:
    #   - use only the evidence provided, do not invent facts
    #   - when the feedback and the evidence disagree, which one wins
    #   - if the evidence does not settle it, choose "undetermined"
    #   - follow the business rules provided
    "Do not invent facts; use only the evidence provided. "
    "When the feedback and the evidence disagree, use evidence. "
    "If the evidence does not settle the answer, choose 'undetermined' "
    "Follow the business rules given in the message. "
)

ATTRIBUTE_SCHEMA = {
    "type": "object",
    "properties": {
        "cause": {
            "type": "string",
            "enum": [
                "missing_data",
                "query_not_understood",
                "ranking_issue",
                "invalid_query",
                "no_fault",
                "undetermined",
            ],
            # STEP 1: three definitions are unfinished (marked below).
            # Pattern:  "name: what is wrong. Choose when <what the evidence shows>. "
            # End every piece with a space before the closing quote.
            "description": (
                "missing_data: the place is real but is not in our search data. "
                "Choose when we returned 0 results and poi_catalog.txt has no entry for the airport. "

                # STEP 1a: we returned 0 results, but poi_catalog.txt DOES
                #          have the airport. What went wrong, then?
                "query_not_understood: User input is vague. They might use alias, abbreviation or different language to search an airport. "
                                "Choose when we returned 0 results and poi_catalog.txt does have the airport. "

                "ranking_issue: we returned results, but the first one is not the place the user wanted. "
                "Choose when our top result is a different place from the one the user searched for. "

                "invalid_query: the search term is not a real place, e.g. random characters. "
                "Choose when both we and the competitor returned 0 results. "

                # STEP 1b: finish "Choose when". Do not compare result counts
                #          (rule R2). Compare the top results.
                "no_fault: we returned results and the place is real. "
                "Choose when our top result is the place the user searched for, even if the competitor's is different. "

                # STEP 1c: when should the model refuse to pick any other?
                "undetermined: None of above, or the evidence lines contradict each other. Will need human to determine "
            ),
        },
        "explanation": {
            "type": "string",
            "description": "One or two sentences giving the reason, citing the evidence.",
        },
    },
    "required": ["cause", "explanation"],
    "additionalProperties": False,
}


def attribute_node(state: dict) -> dict:
    """Ask the model for the cause, given everything in the state."""
    evidence_text = "\n".join(state["evidence"])

    # STEP 3: this is everything the model will know about the case.
    # The first two parts are done. Add four more in the same style:
    #   Complaint type   from state["complaint_type"]
    #   Evidence         use evidence_text (already built above)
    #   Rule finding     from state["finding"]
    #   Business rules   use RULES
    message = f"""Feedback: {state['feedback']}
    Search term: {state['query']}
    Complaint type: {state['complaint_type']}
    Rule finding: {state['finding']}

    Evidence:
    {evidence_text}

    Business rules:
    {RULES}
    """

    response = client.messages.create(
        model=MODEL,
        max_tokens=16000,
        system=ATTRIBUTE_SYSTEM,
        messages=[{"role": "user", "content": message}],
        output_config={"format": {"type": "json_schema", "schema": ATTRIBUTE_SCHEMA}},
    )
    text = next(block.text for block in response.content if block.type == "text")
    state.update(json.loads(text))
    return state


# ---------------------------------------------------------------------
# The workflow: which node runs after which
# ---------------------------------------------------------------------
def run(feedback: str) -> dict:
    """Run one feedback through the workflow and return the final state."""
    state = {"feedback": feedback}
    state = extract_node(state)

    # Branch 1: no search term, so there is nothing to look up.
    if state["query"] is None:
        state["status"] = "no_query"
        return state

    state = retrieve_node(state)
    state = rule_node(state)

    # STEP 4: branch 2. Replace the two lines below with:
    #   if the finding is "insufficient_evidence":
    #       set status to "needs_human" and return (no model call)
    #   otherwise:
    #       call attribute_node, set status to "attributed", and return
    if state["finding"] == "insufficient_evidence":
        state["status"] = "needs_human"
        return state
    else:
        attribute_node(state)
        state["status"] = "attributed"
        return state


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
        state = run(feedback)
        print(feedback)
        for key, value in state.items():
            print(f"  {key}: {value!r}")
        print()
