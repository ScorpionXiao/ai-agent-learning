"""Stage 2: the workflow in plain Python.

One state dict travels through the nodes. Each node reads what it needs
from the state and adds its own results.
"""

import json
import anthropic
from importlib import import_module
from pathlib import Path
import re

extract = import_module("04_extract").extract

SANDBOX = Path(__file__).parent / "sandbox"
EVIDENCE_FILES = ["search_log.txt", "competitor.txt"]


client = anthropic.Anthropic()
MODEL = "claude-opus-5-5"
RULES = (SANDBOX / "rules.txt").read_text(encoding="utf-8")


def extract_node(state: dict) -> dict:
    """Add query, language and complaint_type to the state."""
    fields = extract(state["feedback"])
    # TODO 1: copy the three fields from `fields` into `state`.
    # Hint: a dict has a method that merges another dict into it.
    state.update(fields)
    return state


def retrieve_node(state: dict) -> dict:
    """Find lines mentioning the query in the evidence files."""
    evidence = []
    for file_name in EVIDENCE_FILES:
        path = SANDBOX / file_name
        # TODO 2: read the file line by line. For each line that contains
        # state["query"], append f"{file_name}: {line}" to evidence.
        # This is your search_file logic with a fixed list of files.
        lines = path.read_text(encoding="utf-8").splitlines()
        for line in lines:
            if state["query"].lower() in line.lower():
                evidence.append(f"{file_name}: {line}")
    state["evidence"] = evidence
    return state


def run(feedback: str) -> dict:
    """Run one feedback through the workflow and return the final state."""
    state = {"feedback": feedback}
    state = extract_node(state)

    # TODO 3: the branch.
    # If there is no query, set state["status"] = "no_query" and return.
    # Otherwise call retrieve_node, set state["status"] = "retrieved",
    # and return.
    if state["query"] is None:
        state["status"] = "no_query"
        return state
    else:
        state = retrieve_node(state)
        state = rule_node(state)
        state["status"] = "judged"
        return state

# 规则判断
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

    # TODO: set `finding` to one of these four strings.
    #   "insufficient_evidence"  - we have no log line for this query
    #   "possible_recall_issue"  - we returned 0, the competitor returned some  (rule R1)
    #   "invalid_query"          - both returned 0                             (rule R4)
    #   "no_issue_by_count"      - we returned results                         (rule R2)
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

# the LLM 问题归因 node

# TODO 1: the instructions. Who the model is, what it receives,
# what to decide, and that it must rely only on the evidence given.
ATTRIBUTE_SYSTEM = ("You are an analyst for a flight search business. "
                    "You will receive one piece of user feedback, and it may be described in vague terms or even be incorrect. "
                    "You will also receive evidence lines found for the user's search term. "
                    "Lines from search_log.txt are our own search records; "
                    "lines from competitor.txt are a competitor's results for the same term. "
                    "You will receive rule findings. The finding was computed by code from the result counts, it is reliable about the numbers, "
                    "and the word 'possible' means it still needs confirming."
                    "")

ATTRIBUTE_SCHEMA = {
    "type": "object",
    "properties": {
        "cause": {
            "type": "string",
            "enum": ["missing_data", "query_not_understood", "ranking_issue", "invalid_query", "no_fault", "undetermined"],           # TODO 2: your list of causes
            "description": "missing_data: the place is real but is not in our search data. "
                           "Choose when we returned 0 results and the competitor returned the place the user wanted. "
                           
                           "query_not_understood: "
                           "ranking_issue: "
                           "invalid_query: the search term is not a real place, e.g. random characters. "
                           "Choose when both we and the competitor returned 0 results. "
                           "no_fault: "
                           "undetermined: ",    # TODO 2: one line defining each cause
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
    # TODO 3: build the text the model will read. Include the feedback,
    # the query, the complaint type, the evidence lines, the rule finding,
    # and RULES. Label each part so the model can tell them apart.
    message = f"""..."""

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


if __name__ == "__main__":
    # TODO 4: three feedbacks: one about 浦东机场, one about a search term
    # that is in neither file, and one with no search term.
    FEEDBACK = [
        "我搜浦东机场什么都没搜到，太难用了",
        "我搜索青岛流亭机场，但是流亭机场已经停用了",
        "找不到机场啊"
    ]
    for feedback in FEEDBACK:
        state = run(feedback)
        print(feedback)
        for key, value in state.items():
            print(f"  {key}: {value!r}")
        print()