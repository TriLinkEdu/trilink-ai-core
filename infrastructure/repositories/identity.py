"""
The backend and this service share one database but not their tables:
the backend owns `users` / `subjects`, this service owns `"user"` / `subject`.
These helpers bridge backend ids into AI-engine rows. They do nothing when the
backend tables are absent (standalone AI database).
"""


def _has_table(cur, name: str) -> bool:
    cur.execute("SELECT to_regclass(%s) IS NOT NULL", (f"public.{name}",))
    return cur.fetchone()[0]


def ensure_student(cur, student_id: str) -> None:
    """Create the AI-side user and profile rows for a backend student."""
    cur.execute("SELECT 1 FROM student_profile WHERE student_id = %s", (student_id,))
    if cur.fetchone() or not _has_table(cur, "users"):
        return
    cur.execute(
        """
        INSERT INTO "user" (user_id, email, password_hash, role, first_name, last_name)
        SELECT id, left(email, 254), repeat('-', 60), 'student', left(first_name, 60), left(last_name, 60)
        FROM users WHERE id = %s AND role = 'student'
        ON CONFLICT DO NOTHING
        """,
        (student_id,),
    )
    cur.execute(
        """
        INSERT INTO student_profile (student_id, grade_level, section)
        SELECT u.user_id,
               LEAST(GREATEST(COALESCE(NULLIF(left(regexp_replace(COALESCE(b.grade, ''), '\\D', '', 'g'), 2), '')::int, 9), 1), 12),
               left(COALESCE(b.section, 'A'), 10)
        FROM "user" u JOIN users b ON b.id = u.user_id
        WHERE u.user_id = %s
        ON CONFLICT DO NOTHING
        """,
        (student_id,),
    )


def resolve_subject_id(cur, subject_id: str) -> str:
    """Translate a backend subject id into the ingested subject of the same name."""
    cur.execute("SELECT 1 FROM subject WHERE subject_id = %s", (subject_id,))
    if cur.fetchone() or not _has_table(cur, "subjects"):
        return subject_id
    cur.execute(
        """
        SELECT s.subject_id
        FROM subjects b
        JOIN subject s ON lower(s.subject_name) = lower(b.name)
        LEFT JOIN topic t ON t.subject_id = s.subject_id
        WHERE b.id = %s
        GROUP BY s.subject_id
        ORDER BY count(t.topic_id) DESC
        LIMIT 1
        """,
        (subject_id,),
    )
    row = cur.fetchone()
    return str(row[0]) if row else subject_id
