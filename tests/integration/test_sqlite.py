"""Integration tests for SQLite persistence, schema guards, and index usage."""

import sqlite3
import threading
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
from pathlib import Path

import pytest

from coach.adapters.sqlite import SQLiteUnitOfWork
from coach.domain.errors import StorageError
from coach.domain.models import (
    DimensionScore,
    ErrorType,
    Gap,
    QuestionResult,
    Report,
    Status,
    Track,
)
from coach.domain.scheduler import apply_review, record_repeat


def _gap(
    *,
    track: Track = Track.SDE,
    topic: str = "Graphs",
    subtopic: str = "Cycle detection",
    severity: int = 3,
    detail: str = "Missed visiting state",
) -> Gap:
    return Gap(
        track=track,
        topic=topic,
        subtopic=subtopic,
        error_type=ErrorType.LOGIC_ERROR,
        severity=severity,
        detail=detail,
    )


def _report(
    *,
    track: Track = Track.SDE,
    topic: str = "Graphs",
    level: int = 3,
    score: int = 4,
    question: str = "Detect a cycle in a directed graph.",
) -> Report:
    return Report(
        track=track,
        topic=topic,
        level=level,
        verdict="Hire",
        overall_score=score,
        dimensions=(
            DimensionScore(name="Correctness", score=score, evidence="Clean 3-color DFS"),
            DimensionScore(name="Complexity", score=4, evidence="O(V + E)"),
            DimensionScore(name="Communication", score=4, evidence="Clear"),
        ),
        summary="Strong session.",
        questions=(
            QuestionResult(
                question=question,
                answer_summary="Used 3-color DFS.",
                worked=("Clear states",),
                missed=(),
                model_answer="Use unvisited, visiting, visited.",
                score=score,
            ),
        ),
        next_drills=("Topological sort", "SCC", "Bridges"),
    )


def test_damaged_database_raises_storage_error_and_is_left_untouched(tmp_path: Path) -> None:
    db_path = tmp_path / "data" / "coach.db"
    db_path.parent.mkdir(parents=True)
    corrupt_bytes = b"not a valid sqlite database file at all!!!"
    db_path.write_bytes(corrupt_bytes)

    with pytest.raises(StorageError):
        SQLiteUnitOfWork(db_path)

    assert db_path.read_bytes() == corrupt_bytes


def test_newer_schema_version_raises_storage_error_and_leaves_db_untouched(
    tmp_path: Path,
) -> None:
    db_path = tmp_path / "coach.db"
    conn = sqlite3.connect(db_path)
    try:
        conn.execute("PRAGMA user_version = 99")
        conn.commit()
    finally:
        conn.close()

    with pytest.raises(StorageError, match="schema version 99"):
        SQLiteUnitOfWork(db_path)

    verify = sqlite3.connect(db_path)
    try:
        version = verify.execute("PRAGMA user_version").fetchone()[0]
    finally:
        verify.close()
    assert version == 99


def test_repeated_weak_spot_matches_case_and_spacing_and_preserves_display_text(
    tmp_path: Path,
) -> None:
    db_path = tmp_path / "coach.db"
    uow = SQLiteUnitOfWork(db_path)
    try:
        day1 = date(2026, 6, 1)
        day2 = date(2026, 6, 3)

        with uow:
            first = uow.weak_spots.add(
                _gap(topic="Dynamic Programming", subtopic="State Transitions", severity=3),
                day1,
            )

        with uow:
            found = uow.weak_spots.find(
                Track.SDE,
                "  dynamic   programming ",
                "STATE   transitions",
            )
            assert found is not None
            assert found.id == first.id
            assert found.topic == "Dynamic Programming"
            assert found.subtopic == "State Transitions"

            updated = record_repeat(
                found,
                _gap(
                    topic="dynamic programming",
                    subtopic="state transitions",
                    severity=5,
                    detail="Missed base state",
                ),
                day2,
            )
            uow.weak_spots.update(updated)

        with uow:
            reloaded = uow.weak_spots.get(first.id)
            assert reloaded is not None
            assert reloaded.occurrences == 2
            assert reloaded.severity == 5
            assert reloaded.topic == "Dynamic Programming"
            assert reloaded.detail == "Missed base state"
    finally:
        uow.close()


def test_transaction_rolls_back_on_exception(tmp_path: Path) -> None:
    db_path = tmp_path / "coach.db"
    uow = SQLiteUnitOfWork(db_path)
    try:
        with pytest.raises(RuntimeError, match="abort"), uow:
            uow.weak_spots.add(_gap(topic="Heaps"), date(2026, 6, 1))
            raise RuntimeError("abort")

        with uow:
            assert uow.weak_spots.list_open() == ()
    finally:
        uow.close()


def test_due_ordering_counts_recent_and_explain_query_plan_uses_indexes(tmp_path: Path) -> None:
    db_path = tmp_path / "coach.db"
    uow = SQLiteUnitOfWork(db_path)
    try:
        base = date(2026, 6, 1)
        with uow:
            s1 = uow.weak_spots.add(_gap(topic="A", severity=3), base)
            s2 = uow.weak_spots.add(_gap(topic="B", severity=5), base + timedelta(days=1))
            s3 = uow.weak_spots.add(_gap(topic="C", severity=5), base)
            s4 = uow.weak_spots.add(_gap(track=Track.AI_ML, topic="Attention", severity=4), base)

            # Close s4 across 3 due passes
            cur = s4
            for offset in (1, 4, 18):
                cur = apply_review(cur, passed=True, today=base + timedelta(days=offset))
            assert cur.status is Status.CLOSED
            uow.weak_spots.update(cur)

            r1_path = str(tmp_path / "r1.md")
            r2_path = str(tmp_path / "r2.md")
            r3_path = str(tmp_path / "r3.md")
            uow.reports.add("d1", r1_path, _report(topic="R1", question="Q1"), base)
            uow.reports.add(
                "d2",
                r2_path,
                _report(topic="R2", question="Q2"),
                base + timedelta(days=1),
            )
            uow.reports.add(
                "d3",
                r3_path,
                _report(track=Track.AI_ML, topic="ML1", question="QML"),
                base + timedelta(days=2),
            )

        with uow:
            due = uow.weak_spots.list_due(base + timedelta(days=3), track=Track.SDE)
            # Severity 5 before 3; among severity 5, earlier next_review (s3) before later (s2)
            assert [s.id for s in due] == [s3.id, s2.id, s1.id]

            counts = uow.weak_spots.counts()
            assert counts.open == 3
            assert counts.closed == 1

            recent_sde = uow.reports.recent(track=Track.SDE, limit=5)
            assert [r.topic for r in recent_sde] == ["R2", "R1"]
            assert uow.reports.find_by_digest("d2") == r2_path
            assert uow.reports.find_by_digest("missing") is None

            recent_all = uow.reports.recent(track=None, limit=2)
            assert [r.topic for r in recent_all] == ["ML1", "R2"]

        due_plan = " ".join(
            str(row["detail"])
            for row in uow.connection.execute(
                """
                EXPLAIN QUERY PLAN
                SELECT id FROM weak_spots
                WHERE status = 'open' AND next_review <= ? AND track = ?
                ORDER BY severity DESC, next_review ASC, id ASC
                LIMIT ?
                """,
                ("2026-06-10", "sde", 3),
            ).fetchall()
        )
        assert "idx_weak_spots_status_next_review" in due_plan

        recent_plan = " ".join(
            str(row["detail"])
            for row in uow.connection.execute(
                """
                EXPLAIN QUERY PLAN
                SELECT track, topic, level, overall_score, questions, created_on
                FROM reports
                WHERE track = ?
                ORDER BY created_on DESC, id DESC
                LIMIT ?
                """,
                ("sde", 5),
            ).fetchall()
        )
        assert "idx_reports_track_created_on" in recent_plan
    finally:
        uow.close()


def test_second_writer_waits_instead_of_failing(tmp_path: Path) -> None:
    db_path = tmp_path / "coach.db"
    first = SQLiteUnitOfWork(db_path)
    today = date(2026, 1, 1)
    started = threading.Event()

    def write_second() -> int:
        second = SQLiteUnitOfWork(db_path)
        try:
            started.set()
            with second as uow:
                existing = uow.weak_spots.find(Track.SDE, "Shared", "")
                assert existing is not None
                uow.weak_spots.update(record_repeat(existing, gap, today))
                return existing.id
        finally:
            second.close()

    gap = Gap(
        track=Track.SDE,
        topic="Shared",
        error_type=ErrorType.LOGIC_ERROR,
        severity=3,
        detail="Same mistake",
    )
    with ThreadPoolExecutor(max_workers=1) as pool:
        with first as uow:
            added = uow.weak_spots.add(gap, today)
            pending = pool.submit(write_second)
            assert started.wait(timeout=5)
        assert pending.result(timeout=10) == added.id

    with first as uow:
        stored = uow.weak_spots.get(added.id)
    first.close()
    assert stored is not None
    assert stored.occurrences == 2
