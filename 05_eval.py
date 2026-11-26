"""Stage 1, part 2: measure the 信息提取 node.

Run the extractor on labelled cases and count how often it matches.
"""
from importlib import import_module

# "import 04_extract" is not valid Python (a name can't start with a digit),
# so load the module by its name as a string.
extract = import_module("04_extract").extract

# Labelled cases: the feedback, plus the answers a human considers correct.
# Use None for query when the feedback names no search term.
CASES = [
    {
        "feedback": "我搜浦东机场什么都没搜到，太难用了",
        "query": "浦东机场",
        "complaint_type": "no_results",
    },
    {
        "feedback": "搜不到我想要的机场",
        "query": None,
        "complaint_type": "no_results",
    },
    {
        "feedback": "界面一直在转",
        "query": None,
        "complaint_type": "searching_process_infinitely",
    },
    {
        "feedback": "It is processing infinitely after I tried to search an airport",
        "query": None,
        "complaint_type": "searching_process_infinitely",
    },
    {
        "feedback": "找不到按钮",
        "query": None,
        "complaint_type": "lack_of_search_guidance",
    },
    {
        "feedback": "不喜欢界面的颜色，看着眼睛疼",
        "query": None,
        "complaint_type": "ui_aesthetics",
    },
    {
        "feedback": "我搜浦东机场，结果第一个是虹桥机场",
        "query": "浦东机场",
        "complaint_type": "wrong_results",
    },
    # --- Harder cases ---
    # Typo in the search term: keep what the user typed, don't correct it.
    {
        "feedback": "我搜浦东机厂没有结果",
        "query": "浦东机厂",
        "complaint_type": "no_results",
    },
    # English feedback quoting a Chinese search term.
    {
        "feedback": "I searched 虹桥机场 and the first result was an airport in another city",
        "query": "虹桥机场",
        "complaint_type": "wrong_results",
    },
    # English search term.
    {
        "feedback": "Searched for Heathrow Airport, nothing came up",
        "query": "Heathrow Airport",
        "complaint_type": "no_results",
    },
    # A search term AND endless loading.
    {
        "feedback": "输入北京以后一直加载不出来",
        "query": "北京",
        "complaint_type": "searching_process_infinitely",
    },
    # Not about search at all.
    {
        "feedback": "机票价格太贵了",
        "query": None,
        "complaint_type": "other",
    },
    # Two complaints in one text. The schema allows only one type,
    # and nothing says which should win. This label is a judgement call.
    {
        "feedback": "找不到搜索按钮，而且搜出来的结果也不对",
        "query": None,
        "complaint_type": "wrong_results",
    },
]

FIELDS = ["query", "complaint_type"]


def run_eval() -> None:
    # One counter per field: {"query": 0, "complaint_type": 0}
    correct = {field: 0 for field in FIELDS}

    for case in CASES:
        result = extract(case["feedback"])

        for field in FIELDS:
            expected = case[field]
            got = result[field]
            if got == expected:
                correct[field] += 1
            else:
                print(f"MISMATCH in {field}")
                print(f"  feedback: {case['feedback']}")
                print(f"  expected: {expected!r}")
                print(f"  got:      {got!r}")

    total = len(CASES)
    print()
    for field in FIELDS:
        print(f"{field}: {correct[field]}/{total}")


if __name__ == "__main__":
    run_eval()
