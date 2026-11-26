"""Stage 1: the 信息提取 node.

Turn one piece of free-text user feedback into fixed fields.
"""
import json

import anthropic

client = anthropic.Anthropic()
MODEL = "claude-opus-5-5"

# TODO 1: instructions for the model.
# Say what the input is, what each field means, and what to do
# when the feedback doesn't mention what the user searched for.
# SYSTEM = "你是一个负责机票POI的分析员。你致力于寻找机票搜索的最佳用户体验.
# 主要工作包括分析用户反馈问卷，定位问题原因，处理用户反馈意见并归因。你接到的输入是用户对于机票搜索的反馈意见，他们会搜索城市，机场名字，机场编号，出发日期等内容来搜索机票。"
SYSTEM = ("You are an analyst responsible for flight-related POIs (Points of Interest). "
          "You are dedicated to finding the best user experience for flight searches. "
          "You will receive one piece of user feedback about flight search. "
          "Extract the fields defined in the output format: query, language and complaint_type. "
          "Use only what the feedback says. Do not guess the cause of the problem. "
          "If the feedback does not say what the user searched for, set query to null. Do not guess. ")

# TODO 2: the shape of the output.
# One property per field, like a tool schema.
SCHEMA = {
    "type": "object",
    "properties": {
        "query": {
            "type": ["string", "null"],
            "description": "The search term the user typed into the search box. It is conveyed from the feedback e.g. 浦东机场",          # TODO
        },
        "language": {
            "type": "string",
            "enum": ["zh", "en"],
            "description": "The language a user feedback use",          # TODO
        },
        "complaint_type": {
            "type": "string",
            "enum": ["no_results", "wrong_results", "searching_process_infinitely", "lack_of_search_guidance", "ui_aesthetics", "stale-data", "other"],                 # TODO: your list of categories
            "description": "Categories that classify feedback's type. "
                           "no_results: User types a name and gets nothing from the result. "
                           "wrong_results: User types a name and gets a result that they are not expected. "
                           "searching_process_infinitely: User fail to reach of seeing the result. "
                           "lack_of_search_guidance: User is unclear about how to use search ui. "
                           "ui_aesthetics: User do not like how the interface looks. "
                           "stale-data: User searches an airport but that airport has closed"
                           "other: Not belong to any other types that mentioned in the list. "
                           "If there are several complaints, choose the one about search results.",          # TODO
        },
    },
    "required": ["query", "language", "complaint_type"],
    "additionalProperties": False,
}


def extract(feedback: str) -> dict:
    """Send one feedback text to the model and return the extracted fields."""
    response = client.messages.create(
        model=MODEL,
        max_tokens=16000,
        system=SYSTEM,
        messages=[{"role": "user", "content": feedback}],
        output_config={"format": {"type": "json_schema", "schema": SCHEMA}},
    )
    text = next(block.text for block in response.content if block.type == "text")
    return json.loads(text)


# TODO 3: five made-up feedback texts.
# Include one that never says what was searched, and one in English.
FEEDBACK = [
    "我搜浦东机场什么都没搜到，太难用了",
    "搜不到我想要的机场",
    "界面一直在转",
    "It is processing infinitely after I tried to search an airport",
    "找不到按钮",
    "不喜欢界面的颜色，看着眼睛疼",
    "我搜浦东机场，结果第一个是虹桥机场"
]

if __name__ == "__main__":
    for feedback in FEEDBACK:
        print(feedback)
        print("  ->", extract(feedback))