"""Lesson 2: give the model a tool.

The model cannot run code. It can only ASK you to run a function, by replying
with a "tool_use" block. Your code runs the function and sends the result back.
This script does that round trip once, step by step, and prints each step.
"""
from datetime import datetime

import anthropic

client = anthropic.Anthropic()
MODEL = "claude-opus-5-5"


# 1. A normal Python function. The model has no clock, so it needs this.
def get_current_time() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


# 2. A description of the function for the model. The model only ever sees this
#    description, never the Python code, so the description must be clear.
tools = [
    {
        "name": "get_current_time",
        "description": "Get the current local date and time on the user's computer.",
        "input_schema": {"type": "object", "properties": {}, "required": []},
    }
]

messages = [{"role": "user", "content": "How many days are left until New Year?"}]

# 3. First call: the model sees the question and the tool list.
response = client.messages.create(
    model=MODEL, max_tokens=16000, tools=tools, messages=messages
)
print("STEP 1 - stop_reason:", response.stop_reason)

tool_calls = [block for block in response.content if block.type == "tool_use"]
if not tool_calls:
    # The model chose to answer without the tool. That is allowed.
    print(next(b.text for b in response.content if b.type == "text"))
    raise SystemExit

# 4. Run what the model asked for.
call = tool_calls[0]
print("STEP 2 - model asked for:", call.name, call.input)
result = get_current_time()
print("STEP 3 - our code returned:", result)

# 5. Second call: send back the whole history plus the tool result.
#    The API has no memory, so every call carries the full conversation.
messages.append({"role": "assistant", "content": response.content})
messages.append(
    {
        "role": "user",
        "content": [
            {"type": "tool_result", "tool_use_id": call.id, "content": result}
        ],
    }
)
final = client.messages.create(
    model=MODEL, max_tokens=16000, tools=tools, messages=messages
)
print("STEP 4 - final answer:")
print(next(b.text for b in final.content if b.type == "text"))
