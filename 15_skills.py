"""Stage 6, second half: business rules as Skills.

Until now all rules were pasted into every prompt. That is fine for four
rules, but not for two hundred. A Skill is a folder with a SKILL.md file:

    skills/zero-result-rules/SKILL.md
    skills/ranking-rules/SKILL.md

        ---
        name: ranking-rules
        description: ... Use when own_log shows result_count above 0.
        ---
        the rules themselves

It is loaded in two steps:

    1. the model always sees the name and description of every skill
    2. it calls load_skill(name) to read the full text of the one it needs

Adding a rule now means editing a text file, not the code. The "Lessons from
past cases" in both files come from mistakes the verify step has caught.
"""
import json
from importlib import import_module
from pathlib import Path

flow = import_module("13_more_evidence")    # the graph
loop = flow.loop                            # case_message, print_tries
wf = loop.wf                                # client, prompt, schema

SKILLS_DIR = Path(__file__).parent / "skills"
MAX_STEPS = 5


class State(flow.State, total=False):
    skills_used: list[str]


# ---------------------------------------------------------------------
# Reading skills from disk
# ---------------------------------------------------------------------
def read_skill(path: Path) -> dict:
    """Split a SKILL.md into its header (name, description) and its text."""
    _, header, text = path.read_text(encoding="utf-8").split("---\n", 2)
    fields = dict(line.split(": ", 1) for line in header.strip().splitlines())
    return {"name": fields["name"], "description": fields["description"], "text": text.strip()}


SKILLS = {}
for skill_path in sorted(SKILLS_DIR.glob("*/SKILL.md")):
    skill = read_skill(skill_path)
    SKILLS[skill["name"]] = skill


def skill_menu() -> str:
    """Step 1: the short list that is always in the prompt."""
    lines = [
        "The rules are stored as skills. Before you decide, load the skill "
        "that fits this case with load_skill, and follow it.",
    ]
    lines += [f"- {skill['name']}: {skill['description']}" for skill in SKILLS.values()]
    return "\n".join(lines)


LOAD_SKILL_TOOL = {
    "name": "load_skill",
    "description": "Read the full text of one skill. Load only skills that fit the case.",
    "input_schema": {
        "type": "object",
        "properties": {
            "name": {"type": "string", "enum": list(SKILLS), "description": "The skill's name"},
        },
        "required": ["name"],
    },
}


# ---------------------------------------------------------------------
# attribute, now with a small agent loop (the one from 03_agent_loop.py)
# ---------------------------------------------------------------------
def attribute_node(state: State) -> dict:
    messages = [{"role": "user", "content": loop.case_message(state, skill_menu())}]
    used = []

    for _ in range(MAX_STEPS):
        response = wf.client.messages.create(
            model=wf.MODEL,
            max_tokens=16000,
            system=wf.ATTRIBUTE_SYSTEM + " " + loop.base.SOURCE_NOTE,
            tools=[LOAD_SKILL_TOOL],
            messages=messages,
            output_config={"format": {"type": "json_schema", "schema": wf.ATTRIBUTE_SCHEMA}},
        )
        if response.stop_reason != "tool_use":
            text = next(block.text for block in response.content if block.type == "text")
            # Pass on the rules the model read, so verify judges the answer
            # by the same rules.
            rules_text = "\n\n".join(SKILLS[name]["text"] for name in used)
            return {**json.loads(text), "skills_used": used, "rules_text": rules_text}

        # Step 2: hand over the full text of each skill it asked for.
        messages.append({"role": "assistant", "content": response.content})
        results = []
        for block in response.content:
            if block.type == "tool_use":
                name = block.input["name"]
                if name not in used:
                    used.append(name)
                results.append(
                    {"type": "tool_result", "tool_use_id": block.id, "content": SKILLS[name]["text"]}
                )
        messages.append({"role": "user", "content": results})

    raise RuntimeError(f"No answer after {MAX_STEPS} steps.")


graph = flow.build_graph(attribute_node, State)


if __name__ == "__main__":
    print("What the model always sees:\n")
    print(skill_menu())
    print()

    FEEDBACK = [
        "我搜浦东机场什么都没搜到，太难用了",
        "我搜广州白云机场没有结果",
        "搜首都机场第一个出来的是大兴机场",
        "搜asdfgh123什么都没有",
        "搜东京羽田机场，结果不太对",
    ]
    results = graph.batch([{"feedback": f} for f in FEEDBACK], {"max_concurrency": 4})
    for feedback, result in zip(FEEDBACK, results):
        print(feedback)
        print(f"  skills loaded: {result['skills_used']}")
        loop.print_tries(result["tries"])
        print(f"  status: {result['status']}\n")
