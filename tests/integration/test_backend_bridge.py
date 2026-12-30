"""
Runs against a throwaway PostgreSQL with pgvector. Set TEST_POSTGRES_URL to enable.
Recreates a minimal copy of the backend's users/subjects tables next to the AI schema.
"""
import os
import uuid
from pathlib import Path

import psycopg2
import pytest

from infrastructure.db.postgres import init_pool
from infrastructure.repositories.analytics_repo import AnalyticsRepository
from infrastructure.repositories.student_repo import StudentRepository
from infrastructure.repositories.topic_repo import TopicRepository

POSTGRES_URL = os.getenv("TEST_POSTGRES_URL", "")
SCHEMA = Path(__file__).resolve().parents[2] / "infrastructure" / "db" / "schema.sql"


@pytest.fixture(scope="module")
def ids():
    if not POSTGRES_URL:
        pytest.skip("TEST_POSTGRES_URL not set")
    admin = psycopg2.connect(POSTGRES_URL)
    admin.autocommit = True
    database = f"ai_bridge_{uuid.uuid4().hex[:8]}"
    admin.cursor().execute(f"CREATE DATABASE {database}")
    url = POSTGRES_URL.rsplit("/", 1)[0] + f"/{database}"

    ids = {k: str(uuid.uuid4()) for k in ("student", "ai_subject", "topic", "backend_subject")}
    conn = psycopg2.connect(url)
    conn.autocommit = True
    cur = conn.cursor()
    cur.execute(SCHEMA.read_text())
    cur.execute(
        "CREATE TABLE users (id uuid PRIMARY KEY, email text, role text, first_name text,"
        " last_name text, grade text, section text)"
    )
    cur.execute("CREATE TABLE subjects (id uuid PRIMARY KEY, name text)")
    cur.execute(
        "INSERT INTO users VALUES (%s,'s@e2e.test','student','Sam','Student','Grade 10','B')",
        (ids["student"],),
    )
    cur.execute("INSERT INTO subjects VALUES (%s,'biology')", (ids["backend_subject"],))
    cur.execute(
        "INSERT INTO subject(subject_id,subject_name,subject_code,grade_level) VALUES(%s,'Biology','BIOL10',10)",
        (ids["ai_subject"],),
    )
    cur.execute(
        "INSERT INTO topic(topic_id,subject_id,topic_name,topic_code,difficulty_tier)"
        " VALUES(%s,%s,'Cells','BIOL10.1','easy')",
        (ids["topic"], ids["ai_subject"]),
    )
    init_pool(url)
    ids["cursor"] = cur

    yield ids

    conn.close()
    admin.cursor().execute(f"DROP DATABASE {database} WITH (FORCE)")
    admin.close()


def test_mastery_write_provisions_a_backend_student(ids):
    repo = StudentRepository()
    repo.save_mastery(ids["student"], ids["topic"], 0.5)
    repo.save_response(ids["student"], ids["topic"], True)

    ids["cursor"].execute(
        "SELECT grade_level, section FROM student_profile WHERE student_id=%s", (ids["student"],)
    )
    assert ids["cursor"].fetchone() == (10, "B")
    assert repo.get_mastery(ids["student"], ids["topic"]).mastery_level == 0.5


def test_backend_subject_id_resolves_to_ingested_subject(ids):
    assert [t.name for t in TopicRepository().get_by_subject(ids["backend_subject"])] == ["Cells"]
    assert len(StudentRepository().get_all_masteries(ids["student"], ids["backend_subject"])) == 1
    at_risk = AnalyticsRepository().get_at_risk_students(ids["backend_subject"])
    assert [row["student_id"] for row in at_risk] == [ids["student"]]


def test_at_risk_is_limited_to_the_given_students(ids):
    repo = AnalyticsRepository()
    mine = repo.get_at_risk_students(ids["backend_subject"], student_ids=[ids["student"]])
    assert [row["student_id"] for row in mine] == [ids["student"]]
    assert repo.get_at_risk_students(ids["backend_subject"], student_ids=[str(uuid.uuid4())]) == []


def test_unknown_student_is_rejected(ids):
    with pytest.raises(psycopg2.errors.ForeignKeyViolation):
        StudentRepository().save_mastery(str(uuid.uuid4()), ids["topic"], 0.5)


def test_topics_can_be_fetched_by_a_list_of_ids(ids):
    assert [t.name for t in TopicRepository().get_with_prerequisites([ids["topic"]])] == ["Cells"]


def test_class_performance_is_limited_to_the_given_students(ids):
    repo = AnalyticsRepository()
    mine = repo.get_class_performance(ids["backend_subject"], student_ids=[ids["student"]])
    assert mine["total_students"] == 1
    nobody = repo.get_class_performance(ids["backend_subject"], student_ids=[str(uuid.uuid4())])
    assert nobody["total_students"] == 0
    assert [t["avg_mastery"] for t in nobody["all_topics"]] == [None]


def test_topics_are_listed_for_a_backend_subject(ids):
    from api.routes.content import list_topics

    topics = list_topics(uuid.UUID(ids["backend_subject"]))["topics"]
    assert topics == [{"id": ids["topic"], "name": "Cells"}]
