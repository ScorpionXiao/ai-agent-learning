"""Lesson 1: call a model from code.

This is the chat box without the website: you send a list of messages,
the model sends one message back.
"""
import anthropic

# Reads your key from the ANTHROPIC_API_KEY environment variable.
client = anthropic.Anthropic()

response = client.messages.create(
    model="claude-opus-5-5",
    max_tokens=16000,
    system="You are a concise teacher.",  # the "system prompt": standing instructions
    messages=[
        {"role": "user", "content": "In two sentences, what is an AI agent?"},
    ],
)

# The reply is a list of "content blocks". For now we only care about text blocks.
for block in response.content:
    if block.type == "text":
        print(block.text)

# Why the model stopped ("end_turn" = it finished normally) and what the call cost in tokens.
print("\nstop_reason:", response.stop_reason)
print("tokens in/out:", response.usage.input_tokens, "/", response.usage.output_tokens)
