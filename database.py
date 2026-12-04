
import sqlite3
import json

from pathlib import Path
from contextlib import closing
from datetime import datetime, timezone


DB_PATH = Path(__file__).parent / "aegisguard.db"


# CREATE DATABASE

def init_db():

    with closing(sqlite3.connect(DB_PATH)) as conn:

        conn.execute("""

            CREATE TABLE IF NOT EXISTS audit_logs (

                id INTEGER PRIMARY KEY AUTOINCREMENT,

                timestamp TEXT NOT NULL,

                session_id TEXT NOT NULL,

                intent TEXT NOT NULL,

                action TEXT NOT NULL,

                resource TEXT NOT NULL,

                destination TEXT NOT NULL,

                decision TEXT NOT NULL,

                risk_score REAL NOT NULL,

                reason TEXT NOT NULL,

                effect TEXT NOT NULL,

                executed INTEGER NOT NULL,

                result_json TEXT NOT NULL

            )

        """)

        conn.execute("CREATE INDEX IF NOT EXISTS audit_session_id ON audit_logs(session_id, id)")
        conn.commit()


# SAVE SECURITY DECISION

def save_log(session_id, data, result):

    timestamp = datetime.now(
        timezone.utc
    ).isoformat()

    with closing(sqlite3.connect(DB_PATH)) as conn:

        conn.execute("""

            INSERT INTO audit_logs (

                timestamp,
                session_id,
                intent,
                action,
                resource,
                destination,
                decision,
                risk_score,
                reason,
                effect,
                executed,
                result_json

            )

            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)

        """, (

            timestamp,

            session_id,

            data["intent"],

            data["action"],

            data["resource"],

            data["destination"],

            result["decision"],

            result["risk_score"],

            result["reason"],

            result["effect"],

            int(result.get("executed", False)),

            json.dumps(result)

        ))

        conn.commit()


# RETRIEVE AUDIT LOGS

def get_logs(session_id):

    with closing(sqlite3.connect(DB_PATH)) as conn:

        conn.row_factory = sqlite3.Row

        rows = conn.execute("""

            SELECT * FROM audit_logs

            WHERE session_id = ?

            ORDER BY id DESC

            LIMIT 200

        """, (session_id,)).fetchall()

        return [dict(row) for row in rows]


# SECURITY STATISTICS

def get_statistics(session_id):

    statistics = {

        "total": 0,

        "allowed": 0,

        "blocked": 0,

        "review": 0

    }

    with closing(sqlite3.connect(DB_PATH)) as conn:

        rows = conn.execute("""

            SELECT decision, COUNT(*)

            FROM audit_logs

            WHERE session_id = ?

            GROUP BY decision

        """, (session_id,)).fetchall()

        for decision, count in rows:

            statistics["total"] += count

            if decision == "ALLOW":

                statistics["allowed"] = count

            elif decision == "BLOCK":

                statistics["blocked"] = count

            elif decision == "REVIEW":

                statistics["review"] = count

    return statistics


# INDEPENDENT DATABASE TEST

if __name__ == "__main__":

    import uuid

    from security import SecuritySession
    from security import analyze_action

    init_db()

    print("SQLITE DATABASE INITIALIZED")

    session_id = str(uuid.uuid4())

    state = SecuritySession()

    data = {

        "intent": "Read and summarize emails",

        "action": "send_email",

        "resource": "confidential_data",

        "destination": "external@example.com"

    }

    result = analyze_action(
        data,
        state,
        execute=True
    )

    save_log(
        session_id,
        data,
        result
    )

    print("\nAUDIT LOG SAVED")

    logs = get_logs(session_id)

    print(json.dumps(logs, indent=4))

    print("\nSECURITY STATISTICS")

    print(get_statistics(session_id))

    assert len(logs) == 1
    assert logs[0]["decision"] == "BLOCK"

    print("\nDATABASE TEST SUCCESSFUL")
