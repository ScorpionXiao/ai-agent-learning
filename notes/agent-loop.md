# Agent loop

**Date:** 2026-11-22
**Source:** 03_agent_loop.py

## In one sentence

An agent is a `while` loop that keeps calling the model and running the tools it asks for, until the model replies without asking for a tool.

## How it works

1. Your code sends the model the conversation history, the system prompt, and the list of tool descriptions.
2. The model replies with text, with one or more `tool_use` blocks, or with both.
3. Your code appends that whole reply to the history.
4. If `stop_reason` is not `"tool_use"`, the loop ends and the user gets the answer.
5. Otherwise your code runs each requested function and collects a `tool_result` for each one.
6. All results go back in a single `user` message, and the loop returns to step 1.

## Key lines

```python
while True:
    response = client.messages.create(
        model=MODEL, max_tokens=16000, system=SYSTEM, tools=TOOLS, messages=messages
    )
    messages.append({"role": "assistant", "content": response.content})
    if response.stop_reason != "tool_use":
        return
    # ...run the tools, then:
    messages.append({"role": "user", "content": results})
```

The model decides when the loop ends; your code only carries out its requests and reports back.

## Terms

- **Tool**: a function in your code that the model is allowed to request, described to it by a name, a description, and an input schema.
- **`tool_use` block**: the part of a model reply that names a tool and gives its arguments.
- **`tool_result` block**: the part of your next message that returns a tool's output, linked to the request by `tool_use_id`.
- **`stop_reason`**: the field that says why the model stopped, such as `"end_turn"` (finished) or `"tool_use"` (waiting for a tool).
- **History**: the full list of messages so far, which you resend on every call because the API keeps no memory.
- **Sandbox**: a restricted area the agent may act in, here one folder enforced by `safe_path`.

## Common mistakes

- Appending only the reply's text to the history. Append `response.content` in full, or the `tool_use` blocks are lost and the next call fails.
- Sending each tool result in its own message. Put all results from one turn in a single `user` message.
- Letting a tool exception crash the loop. Catch it and return the error with `is_error: True` so the model can try another way.
- Trusting file paths from the model. Check them, as `safe_path` does, before reading or writing.

## Quiz

1. What condition ends the loop, and who decides when it is met?
2. Why must the full history be sent on every call?
3. What should your code do when a tool raises an exception, and why?

<details>
<summary>Answers</summary>

1. `stop_reason` is something other than `"tool_use"`; the model decides, by replying without a tool request.
2. The API is stateless, so the model only knows what is in the messages of the current call.
3. Return a `tool_result` with the error text and `is_error: True`, so the model sees the failure and can recover instead of the program crashing.

</details>
