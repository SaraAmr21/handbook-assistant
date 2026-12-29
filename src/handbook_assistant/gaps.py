"""Remember the questions the handbook couldn't answer."""

import psycopg


def create_gap_table(conn: psycopg.Connection) -> None:
    conn.execute("""
        CREATE TABLE IF NOT EXISTS unanswered (
            question text NOT NULL,
            asked_at timestamptz NOT NULL DEFAULT now()
        )
    """)


def record_gap(conn: psycopg.Connection, question: str) -> None:
    # Keep a week of questions, no longer.
    conn.execute("DELETE FROM unanswered WHERE asked_at < now() - interval '7 days'")
    conn.execute("INSERT INTO unanswered (question) VALUES (%s)", (question,))


def list_gaps(conn: psycopg.Connection, limit: int = 20) -> list[tuple[str, int]]:
    """Return (question, times asked), most frequent first."""
    return conn.execute(
        """
        SELECT lower(trim(question)) AS asked, count(*)
        FROM unanswered
        WHERE asked_at > now() - interval '7 days'
        GROUP BY asked
        ORDER BY count(*) DESC, max(asked_at) DESC
        LIMIT %s
        """,
        (limit,),
    ).fetchall()
