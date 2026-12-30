# AI agent learning project

This is a learning project. The owner is studying AI agent development by
building a small questionnaire-analysis agent step by step, on made-up data.
The goal is to understand every part well enough to explain it in a job
interview and to have a working project of their own.

Claude Code reads this file at the start of every session in this folder.
Read "How to work with me" and "Current step" before doing anything.

## How to work with me

- Since 2026-12-30: write complete, working files for me. Do not leave TODOs,
  STEPs or exercises. I read the finished code and look at the results.
- Run the file before showing it to me, and show me the real output.
- One topic per message. Several new things at once overwhelm me.
- Explain plainly, with a small example from this project's own data. Subtle
  hints have not worked well.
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
| 4 | Several evidence sources with one result schema; crawling; Elasticsearch basics | done |
| 5 | Verify -> feedback -> retry -> hand off to a human | done |
| 6 | Case storage in SQL with replay; rules as a Skill | done |
| 7 | Batch runs and accuracy on a larger labelled set | done |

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

On 2026-12-30 I ran `09_graph_sources.py` with the model: all six feedbacks
gave the same causes and statuses as `06_workflow.py`.

Done on 2026-12-30: `10_fetch.py` (crawling basics) downloads a page, parses
the results out of the HTML and answers in the same six keys. It uses a
pretend competitor website that it starts locally, and gives the same answers
as `competitor_source` for the four queries tested. The graph in
`09_graph_sources.py` still uses the text file.

Also done on 2026-12-30: `11_elasticsearch.py` (inverted index, `term` versus
`match`, and `es_log_source` in the same six keys). It talks to a pretend
server that it starts locally; it has not been tried on a real Elasticsearch.
Stage 4 is finished.

Stage 5, first half, done on 2026-12-30: `12_verify_loop.py` adds a verify
node after attribution. Code checks that the cause fits the numbers, and a
second model call checks that the evidence shows every claim. Problems go back
to the attribution node; after 3 failed tries the case goes to a human. Run
with the real model: it catches and corrects the case described below.
Lesson learned: the checker must see everything the first model saw, or it
reports true statements as unsupported.

Stage 5, second half, done on 2026-12-30: `13_more_evidence.py` makes one more
attempt when evidence is missing. The model suggests other names for the same
place and code looks them up; failing that, a small wiki gives background. A
case handed to a human carries a note of what was tried. Run with the real
model. Known limit: an airport code can move to a new airport (TAO went from
流亭 to 胶东), so a suggested code could bring evidence for the wrong place.

Stage 6, first half, done on 2026-12-30: `14_case_store.py` saves every
finished case in SQLite (`cases.db`, ignored by git), with search, counts, a
step-by-step view and replay. Not tried on MySQL; the differences are listed
at the top of the file.

Stage 6, second half, done on 2026-12-30: the rules now live in two skills
under `skills/`. In `15_skills.py` the attribution node sees only their names
and descriptions, and loads the one it needs with a `load_skill` tool. Run
with the real model. `14_case_store.py` still runs the graph from
`13_more_evidence.py`, without the skills.

Stage 7 done on 2026-12-30: `16_accuracy.py` runs the `15_skills.py` graph on
42 labelled cases (26 dev, 16 test) in about 45 seconds. Dev went from 24/26
to 26/26 after fixing `check_cause`, which had compared airport names as text
and assumed the competitor is always right. Test was 16/16 in two runs.
Limits: Claude wrote the data, the labels and the workflow, the cases are
tidy, and 16 cases only support "81% to 100%". Do not quote this as the
accuracy on real questionnaires.

All stages are finished. Possible next steps: I write my own, messier
labelled cases; a README; practising how to explain the project.

For Stage 5 (verification): in the 首都机场 case the model wrote that PEK was
"ranked below Daxing", but the log only shows our top result, so nothing
proves PEK was in our results at all. A good first case for a verify step.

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
| `10_fetch.py` | Crawling basics: fetch, parse, and a web version of the competitor source |
| `11_elasticsearch.py` | Elasticsearch basics: inverted index, term vs match, and a search-server version of the log source |
| `12_verify_loop.py` | The graph with a verify step, retry with feedback, and handoff to a human |
| `13_more_evidence.py` | The full graph so far: also tries other names and a wiki before handing off |
| `14_case_store.py` | Saves cases in SQLite: search, count, view, replay |
| `15_skills.py` | The newest graph: attribution loads its business rules from skills |
| `16_accuracy.py` | Accuracy of the whole graph on the labelled cases, per split and per answer |
| `eval/` | Labelled cases (`cases.json`) with their own made-up log, competitor, catalog and wiki data |
| `skills/` | The agent's own skills: `zero-result-rules` and `ranking-rules` |
| `sandbox/wiki.txt` | Small wiki: airports that have closed and what replaced them |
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
