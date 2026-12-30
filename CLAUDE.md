# AI agent learning project

This is a learning project. The owner is studying AI agent development by
building a small questionnaire-analysis agent step by step, on made-up data.
The goal is to understand every part well enough to explain it in a job
interview and to have a working project of their own.

Claude Code reads this file at the start of every session in this folder.
Read "How to work with me" and "Current step" before doing anything.

## How to work with me

- I am learning. Coach me; do not do the work for me. Set one small exercise
  at a time, let me write the code, then review what I wrote.
- Give one step per message. Several new things at once overwhelm me.
- Hints first. When I am clearly stuck or ask directly ("help me with this
  TODO", "give me a skeleton"), give concrete lines or a skeleton and leave a
  part for me to write.
- Explain plainly, with a small example from this project's own data. Subtle
  hints have not worked well.
- Do not create or edit my files unless I ask. When I ask you to edit, mark
  what is left for me with numbered `STEP` comments in the code.
- When I say "check", read the file and review it without changing it.
- I know Python and C++. New to me: agent concepts, LangGraph, regular
  expressions, SQL in practice, Elasticsearch.

## What the project is

An agent that reads free-text user feedback about flight/airport (POI) search
and decides why the user had the problem.

    信息提取  ->  证据检索  ->  规则判断  ->  LLM 问题归因
    (model)      (code)        (code)        (model)

Target feature list, which the stages below build toward:

1. LangGraph workflow with those four nodes, a State for intermediate
   results, and Conditional Edges for branching.
2. Tool calling across several evidence sources with one unified result
   schema: a competitor-query API and crawler, Elasticsearch search logs,
   Wiki/Web Search.
3. An execute -> verify -> feedback -> reprocess loop: supplementary
   retrieval, re-attribution, or handoff to a human when evidence is missing
   or conflicting.
4. Case storage in MySQL with query and replay; frequent business rules
   turned into Skills.
5. Batch runs and accuracy measured on a labelled set.

## Stages

| Stage | Content | Status |
|---|---|---|
| 0 | Tools, agent loop, human approval, search tool (`03_agent_loop.py`) | done |
| 1 | 信息提取 with structured output (`04_extract.py`) and a labelled eval (`05_eval.py`) | done |
| 2 | Four-node workflow in plain Python with a state dict and two branches (`06_workflow.py`) | done |
| 3 | The same workflow in LangGraph (`07_graph.py`) | done |
| 4 | Several evidence sources with one result schema; crawling; Elasticsearch basics | **in progress** |
| 5 | Verify -> feedback -> retry -> hand off to a human | not started |
| 6 | Case storage in SQL with replay; rules as a Skill | not started |
| 7 | Batch runs and accuracy on a larger labelled set | not started |

## Current step

Keep this section up to date: rewrite it whenever a step is finished.

Stage 3 was finished on 2026-12-02: `07_graph.py` runs all four nodes in
LangGraph with two Conditional Edges and three endings (`attributed`,
`needs_human`, `no_query`).

Stage 4, Exercise 10, in `08_sources.py`. Every evidence source returns a
dict in one unified shape:

    {"source": "own_log", "query": ..., "language": ...,
     "found": bool, "result_count": int | None, "top": str | None}

Done on 2026-12-29 (I asked Claude to finish this part so I could see the
whole thing): `08_sources.py` has three sources (`own_log_source` written by
me, `competitor_source`, `catalog_source`) and `gather_evidence(query)`.
`09_graph_sources.py` is the LangGraph workflow fed by these sources: only
`retrieve` and `rules` changed, and the rules no longer need regular
expressions. Retrieval, rules and routing were tested without the model.

Current step: run `09_graph_sources.py` myself (needs the API key) and
compare its six results with `06_workflow.py`. Then read `rule_node` in
`09_graph_sources.py` next to the one in `06_workflow.py` and be able to
say what the unified shape made simpler.

Next: replace the inside of one source with a real web request (crawling
basics), then Elasticsearch basics for the log source.

Small open items: `complaint_type` has a value spelled `stale-data` where the
others use underscores; rerun `05_eval.py` after any change to `04_extract.py`.

## Files

| File | What it is |
|---|---|
| `01_first_call.py`, `02_tool_use.py` | First lessons: one API call; one tool round trip |
| `03_agent_loop.py` | A file agent with tools, a loop, and a confirmation step before delete |
| `04_extract.py` | `extract(feedback)` returns `query`, `language`, `complaint_type` |
| `05_eval.py` | 13 labelled cases; prints mismatches and a score per field |
| `06_workflow.py` | The four node functions and `run(feedback)` in plain Python |
| `07_graph.py` | The LangGraph version; imports the node functions from `06_workflow.py` |
| `08_sources.py` | Evidence sources that all answer in one six-key shape, plus `gather_evidence` |
| `09_graph_sources.py` | The LangGraph workflow using `08_sources.py` for retrieval |
| `sandbox/search_log.txt` | Made-up records of our own search: query, result count, top result |
| `sandbox/competitor.txt` | Made-up competitor results for the same queries |
| `sandbox/poi_catalog.txt` | Made-up list of airports we have in our data |
| `sandbox/rules.txt` | Business rules R1 to R4 |
| `notes/` | Study notes |
| `.claude/skills/study-notes/` | A skill that writes a study note into `notes/` |

Files are imported with `import_module("04_extract")` because a module name
cannot start with a digit.

## Setup on a new computer

Windows, PowerShell:

    python -m venv .venv
    .\.venv\Scripts\pip install anthropic langgraph

The scripts read the API key from the `ANTHROPIC_API_KEY` environment
variable. Save it once per computer; never put it in a file in this
repository, in a commit, or in a chat message:

    [Environment]::SetEnvironmentVariable("ANTHROPIC_API_KEY", "your-key", "User")

Run a script:

    .\.venv\Scripts\python 07_graph.py

The model used in the scripts is `claude-opus-5-5`.

## Things already decided

- The extraction node names the symptom only; the cause is decided by the
  attribution node.
- `query` is null when the feedback names no search term, and is kept as the
  user typed it, typos included, because the log lookup needs the typed text.
- When a feedback has several complaints, the one about search results wins.
- Rules run as code first; the model is called only when judgement is needed.
  `insufficient_evidence` goes to a human with no model call.
