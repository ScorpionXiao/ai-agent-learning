"""Lesson 3: the agent loop.

Lesson 2 did one tool round trip by hand. An agent is the same thing in a loop:
keep calling the model and running the tools it asks for, until it stops asking.

This agent can list, read and write files, but only inside the "sandbox" folder.
Try: "Write a haiku about Python into poem.txt, then read it back and count the words."
"""
from pathlib import Path

import anthropic

client = anthropic.Anthropic()
MODEL = "claude-opus-5-5"
SANDBOX = (Path(__file__).parent / "sandbox").resolve()
SANDBOX.mkdir(exist_ok=True)


def safe_path(name: str) -> Path:
    """Resolve a file name inside the sandbox and refuse anything outside it."""
    path = (SANDBOX / name).resolve()
    if not path.is_relative_to(SANDBOX):
        raise ValueError("Path is outside the sandbox folder.")
    return path


# --- The tools: plain Python functions -------------------------------------
def list_files() -> str:
    names = [p.name for p in SANDBOX.iterdir()]
    return "\n".join(names) or "(the folder is empty)"


def read_file(name: str) -> str:
    return safe_path(name).read_text(encoding="utf-8")


def write_file(name: str, content: str) -> str:
    safe_path(name).write_text(content, encoding="utf-8")
    return f"Wrote {len(content)} characters to {name}."

def delete_file(name: str) -> str:
    answer = input(f"Delete {name}? (y/n)")
    if answer.lower() == "y":
        safe_path(name).unlink()
        return f"Deleted {name}."
    else:
        return (
        f"The user was asked to confirm and declined. {name} was NOT deleted. "
        "This is the user's decision, not an error. Do not try again unless the user asks."
        )

def search_file(query: str) -> str:
    matches = []
    for path in SANDBOX.iterdir():
        lines = path.read_text(encoding="utf-8").splitlines()
        for number, line in enumerate(lines, start=1):
            if query.lower() in line.lower():
                matches.append(f"{path.name}:{number}: {line}")

    return "\n".join(matches) or f"No line in any file contains '{query}'."



FUNCTIONS = {"list_files": list_files, "read_file": read_file, "write_file": write_file, "delete_file": delete_file, "search_file": search_file}

# --- The same tools, described for the model --------------------------------
TOOLS = [
    {
        "name": "list_files",
        "description": "List the names of all files in the working folder.",
        "input_schema": {"type": "object", "properties": {}, "required": []},
    },
    {
        "name": "read_file",
        "description": "Read a text file from the working folder and return its content.",
        "input_schema": {
            "type": "object",
            "properties": {"name": {"type": "string", "description": "File name, e.g. notes.txt"}},
            "required": ["name"],
        },
    },
    {
        "name": "write_file",
        "description": "Create or overwrite a text file in the working folder.",
        "input_schema": {
            "type": "object",
            "properties": {
                "name": {"type": "string", "description": "File name, e.g. notes.txt"},
                "content": {"type": "string", "description": "The full text to write"},
            },
            "required": ["name", "content"],
        },
    },
    {
        "name": "delete_file",
        "description": "Delete a text file from the working folder.",
        "input_schema": {
            "type": "object",
            "properties": {"name": {"type": "string", "description": "File name, e.g. notes.txt"},
            },
            "required": ["name"],
        }
    },
    {
        "name": "search_file",
        "description": "Search for a text from each file in the folder. The result will contain corresponding content of that line"
               ", file name, and line number. This tool is helpful when the user does not want to search for that content by going through "
               "reading each file.",
        "input_schema": {
            "type": "object",
            "properties": {"query": {"type": "string", "description": "Query string, e.g. banana"},
            },
            "required": ["query"],
        }
    }
]

SYSTEM = "You are a file assistant. Use the tools to work with files in the working folder."


def run_agent(messages: list) -> None:
    """Run the loop until the model answers without asking for a tool."""
    while True:
        response = client.messages.create(
            model=MODEL, max_tokens=16000, system=SYSTEM, tools=TOOLS, messages=messages
        )
        # Always keep the model's full reply in the history.
        messages.append({"role": "assistant", "content": response.content})

        for block in response.content:
            if block.type == "text":
                print(f"\nAgent: {block.text}")

        if response.stop_reason != "tool_use":
            return  # finished (or refused / ran out of tokens): hand back to the user

        # Run every tool the model asked for and send all results back together.
        results = []
        for block in response.content:
            if block.type != "tool_use":
                continue
            print(f"  [tool] {block.name}({block.input})")
            try:
                output = FUNCTIONS[block.name](**block.input)
                results.append({"type": "tool_result", "tool_use_id": block.id, "content": output})
            except Exception as error:
                # Tell the model about the failure so it can try something else.
                results.append(
                    {
                        "type": "tool_result",
                        "tool_use_id": block.id,
                        "content": f"Error: {error}",
                        "is_error": True,
                    }
                )
        messages.append({"role": "user", "content": results})


if __name__ == "__main__":
    print(f"Agent ready. It works in: {SANDBOX}\nType 'exit' to quit.")
    history = []
    while True:
        user_input = input("\nYou: ").strip()
        if user_input.lower() in ("exit", "quit"):
            break
        if not user_input:
            continue
        history.append({"role": "user", "content": user_input})
        run_agent(history)
