"""Stage 6: keep every finished case in a database.

Until now a result was printed and then lost. This file saves each one, so
that you can:

    find_cases   search old cases, e.g. every missing_data case
    show_case    look at one case step by step, without calling the model
    replay       run an old feedback again and compare with the old answer

The database is SQLite: one file (cases.db), built into Python, no server.
The SQL is nearly the same in MySQL. What would change there:

    - you connect to a server with a user name and password
    - placeholders are written %s instead of ?
    - INTEGER PRIMARY KEY becomes INT AUTO_INCREMENT PRIMARY KEY
    - created_at would be DATETIME and state_json would be JSON
"""
import json
import sqlite3
from contextlib import closing
from datetime import datetime
from importlib import import_module
from pathlib import Path

flow = import_module("13_more_evidence")    # the full graph

DB_PATH = Path(__file__).parent / "cases.db"

# The columns are the fields we want to search or count by. state_json holds
# the whole final state (evidence, tries, ...), for looking at one case.
CREATE_TABLE = """
CREATE TABLE IF NOT EXISTS cases (
    id             INTEGER PRIMARY KEY,
    created_at     TEXT NOT NULL,
    feedback       TEXT NOT NULL,
    query          TEXT,
    complaint_type TEXT,
    cause          TEXT,
    status         TEXT NOT NULL,
    replay_of      INTEGER REFERENCES cases(id),
    state_json     TEXT NOT NULL
)
"""


def connect(path=DB_PATH) -> sqlite3.Connection:
    db = sqlite3.connect(path)
    db.row_factory = sqlite3.Row      # lets us write row["cause"], not row[5]
    db.execute(CREATE_TABLE)
    return db


def save_case(db: sqlite3.Connection, state: dict, replay_of: int | None = None) -> int:
    """Store one final state and return its new id."""
    # The ? marks are filled in by the database. Never build SQL by pasting
    # user text into it: a feedback containing SQL could then be executed.
    cursor = db.execute(
        """INSERT INTO cases
           (created_at, feedback, query, complaint_type, cause, status, replay_of, state_json)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
        (
            datetime.now().isoformat(timespec="seconds"),
            state["feedback"],
            state["query"],
            state["complaint_type"],
            # A cause that failed the checks is not an answer. It stays
            # visible in state_json, but must not be counted as a result.
            state["cause"] if state["status"] == "attributed" else None,
            state["status"],
            replay_of,
            json.dumps(state, ensure_ascii=False),
        ),
    )
    db.commit()                       # without this the row is not kept
    return cursor.lastrowid


def find_cases(db, query=None, cause=None, status=None) -> list[sqlite3.Row]:
    """Return the cases that match every filter given, newest first."""
    sql = "SELECT * FROM cases WHERE 1 = 1"
    values = []
    if query is not None:
        sql += " AND query = ?"
        values.append(query)
    if cause is not None:
        sql += " AND cause = ?"
        values.append(cause)
    if status is not None:
        sql += " AND status = ?"
        values.append(status)
    return db.execute(sql + " ORDER BY id DESC", values).fetchall()


def count_causes(db) -> list[sqlite3.Row]:
    """How often each cause occurs. Replays are left out, or they count twice."""
    return db.execute(
        """SELECT cause, COUNT(*) AS total FROM cases
           WHERE cause IS NOT NULL AND replay_of IS NULL
           GROUP BY cause ORDER BY total DESC, cause"""
    ).fetchall()


def get_case(db, case_id: int) -> sqlite3.Row:
    row = db.execute("SELECT * FROM cases WHERE id = ?", (case_id,)).fetchone()
    if row is None:
        raise ValueError(f"There is no case {case_id}.")
    return row


def show_case(db, case_id: int) -> None:
    """Print the steps of one saved case. No model call."""
    state = json.loads(get_case(db, case_id)["state_json"])
    print(f"   feedback: {state['feedback']}")
    print(f"   search term: {state['query']}")
    for line in flow.base.evidence_as_text(state.get("evidence", [])).splitlines():
        print(f"   evidence: {line}")
    print(f"   rule finding: {state.get('finding')}")
    for one in state.get("tries", []):
        print(f"   try: {one['cause']}, problems found: {len(one['problems'])}")
    print(f"   status: {state['status']}")
    if "handoff" in state:
        print("   note: " + state["handoff"].replace("\n", " "))


def replay(db, case_id: int) -> tuple[sqlite3.Row, sqlite3.Row]:
    """Run an old feedback through today's workflow. Returns (old, new).

    Useful after changing a prompt, a rule or the data: did the answer change?
    The old case is kept, and the new one points back to it.
    """
    old = get_case(db, case_id)
    state = flow.graph.invoke({"feedback": old["feedback"]})
    new_id = save_case(db, state, replay_of=case_id)
    return old, get_case(db, new_id)


def print_rows(rows) -> None:
    for row in rows:
        note = f"  (replay of {row['replay_of']})" if row["replay_of"] else ""
        print(f"   {row['id']:>3}  {row['query']}  {row['cause']}  {row['status']}{note}")


FEEDBACK = [
    "我搜浦东机场什么都没搜到，太难用了",
    "我搜广州白云机场没有结果",
    "搜首都机场第一个出来的是大兴机场",
    "搜asdfgh123什么都没有",
    "I searched London Heathrow and got nothing",
    "我搜索青岛流亭机场，但是流亭机场已经停用了",
    "找不到机场啊",
]

if __name__ == "__main__":
    with closing(connect()) as db:
        if not find_cases(db):
            print("The database is empty: running the workflow and saving the cases.\n")
            inputs = [{"feedback": f} for f in FEEDBACK]
            for state in flow.graph.batch(inputs, {"max_concurrency": 4}):
                save_case(db, state)
        else:
            print("Using the cases saved by an earlier run.\n")

        print("1. All cases (id, search term, cause, status)")
        print_rows(find_cases(db))

        print("\n2. Only query_not_understood")
        print_rows(find_cases(db, cause="query_not_understood"))

        print("\n3. How often each cause occurs")
        for row in count_causes(db):
            print(f"   {row['cause']}: {row['total']}")

        waiting = find_cases(db, status="needs_human")
        if waiting:
            print(f"\n4. Case {waiting[0]['id']} step by step, from the database")
            show_case(db, waiting[0]["id"])

        first = find_cases(db, query="首都机场")[-1]["id"]
        print(f"\n5. Replay of case {first}")
        old, new = replay(db, first)
        print(f"   old: case {old['id']}, {old['cause']}, {old['status']}")
        print(f"   new: case {new['id']}, {new['cause']}, {new['status']}")
        print(f"   same answer: {(old['cause'], old['status']) == (new['cause'], new['status'])}")
