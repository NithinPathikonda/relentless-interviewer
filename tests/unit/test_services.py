"""Unit tests for WeakSpotService, ReportService, and BriefService."""

from dataclasses import replace
from datetime import date
from typing import cast

import pytest

from coach.domain.errors import NotFoundError, StorageError, ValidationError
from coach.domain.models import (
    DimensionScore,
    ErrorType,
    Gap,
    QuestionResult,
    Report,
    Review,
    Track,
)
from coach.services.brief import BriefService
from coach.services.reports import ReportService
from coach.services.weak_spots import WeakSpotService
from tests.unit.fakes import (
    FakeMaterialsReader,
    FakeReportWriter,
    FakeUnitOfWork,
    FakeWeakSpotWriter,
    FixedClock,
)


def _gap(
    *,
    track: Track = Track.SDE,
    topic: str = "Graphs",
    subtopic: str = "Cycle detection",
    severity: int = 3,
    detail: str = "Used visited set without recursion stack",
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
    overall_score: int = 3,
    gaps: tuple[Gap, ...] = (),
    reviews: tuple[Review, ...] = (),
) -> Report:
    return Report(
        track=track,
        topic=topic,
        level=3,
        verdict="Lean no hire",
        overall_score=overall_score,
        dimensions=(
            DimensionScore(name="Correctness", score=overall_score, evidence="Missed back-edge"),
            DimensionScore(name="Complexity", score=4, evidence="Stated O(V + E)"),
            DimensionScore(name="Communication", score=3, evidence="Clear outline"),
        ),
        summary="Understood graph traversal but missed directed cycle tracking.",
        questions=(
            QuestionResult(
                question="Detect a cycle in a directed graph.",
                answer_summary="Explained DFS approach.",
                worked=("Time complexity analysis",),
                missed=("3-color state tracking",),
                model_answer="Track unvisited, visiting, and visited states.",
                score=overall_score,
            ),
        ),
        next_drills=("Topological sort", "Directed cycles", "Union-Find"),
        gaps=gaps,
        reviews=reviews,
    )


def _with_questions(report: Report, questions: tuple[str, ...], level: int | None = None) -> Report:
    q_results = tuple(
        QuestionResult(
            question=q,
            answer_summary="Explained DFS approach.",
            worked=("Time complexity analysis",),
            missed=("3-color state tracking",),
            model_answer="Track unvisited, visiting, and visited states.",
            score=report.overall_score,
        )
        for q in questions
    )
    return replace(
        report,
        questions=q_results,
        level=report.level if level is None else level,
    )


def test_weak_spot_service_record_review_due_and_stats() -> None:
    clock = FixedClock(date(2026, 6, 1))
    uow = FakeUnitOfWork()
    ws_writer = FakeWeakSpotWriter()
    rep_writer = FakeReportWriter()
    ws_service = WeakSpotService(uow=uow, clock=clock, weak_spot_writer=ws_writer)
    rep_service = ReportService(
        uow=uow,
        clock=clock,
        report_writer=rep_writer,
        weak_spot_writer=ws_writer,
    )

    first = ws_service.record(_gap(severity=3))
    assert first.id == 1
    assert first.occurrences == 1
    assert len(ws_writer.writes) == 1

    # Matching with different case/whitespace increments the same spot
    repeated = ws_service.record(
        _gap(topic="  graphs ", subtopic="cycle   detection", severity=5, detail="Failed again")
    )
    assert repeated.id == 1
    assert repeated.occurrences == 2
    assert repeated.severity == 5
    assert repeated.detail == "Failed again"

    # Nothing due on creation day; due tomorrow
    assert ws_service.due() == ()
    clock.advance(1)
    assert len(ws_service.due(track=Track.SDE)) == 1
    assert ws_service.due(track=Track.AI_ML) == ()

    # Add a lower-severity spot and check due ordering
    clock.set_date(date(2026, 6, 1))
    low = ws_service.record(_gap(topic="Arrays", subtopic="", severity=2))
    clock.set_date(date(2026, 6, 2))
    due_ordered = ws_service.due()
    assert [s.id for s in due_ordered] == [first.id, low.id]
    assert [s.id for s in ws_service.due(limit=1)] == [first.id]

    # Review pass advances schedule
    passed = ws_service.review(Review(weak_spot_id=first.id, passed=True))
    assert passed.streak == 1
    assert passed.next_review == date(2026, 6, 5)

    # Early repeat pass is a no-op and does not trigger another markdown write
    writes_before = len(ws_writer.writes)
    unchanged = ws_service.review(Review(weak_spot_id=first.id, passed=True))
    assert unchanged == passed
    assert len(ws_writer.writes) == writes_before

    # Review missing id raises NotFoundError
    with pytest.raises(NotFoundError):
        ws_service.review(Review(weak_spot_id=999, passed=True))

    # Invalid due limit raises ValidationError
    with pytest.raises(ValidationError):
        ws_service.due(limit=0)
    with pytest.raises(ValidationError):
        ws_service.due(limit=cast(int, True))

    # Save 12 reports for SDE and check stats keeps last 10
    for i in range(12):
        clock.set_date(date(2026, 6, 3 + i))
        rep_service.save(
            _with_questions(
                _report(topic=f"Session {i}", overall_score=(i % 5) + 1),
                (f"Question {i}",),
                level=(i % 5) + 1,
            )
        )

    stats = ws_service.stats()
    assert stats.counts.open == 2
    assert stats.counts.closed == 0
    assert len(stats.recent_by_track) == 1
    sde_progress = stats.recent_by_track[0]
    assert sde_progress.track is Track.SDE
    assert len(sde_progress.recent) == 10
    assert sde_progress.recent[0].created_on == date(2026, 6, 14)
    assert sde_progress.recent[-1].created_on == date(2026, 6, 5)


def test_report_service_rejects_contradictory_passed_review_and_gap() -> None:
    clock = FixedClock(date(2026, 6, 1))
    uow = FakeUnitOfWork()
    ws_writer = FakeWeakSpotWriter()
    rep_writer = FakeReportWriter()
    ws_service = WeakSpotService(uow=uow, clock=clock, weak_spot_writer=ws_writer)
    rep_service = ReportService(
        uow=uow,
        clock=clock,
        report_writer=rep_writer,
        weak_spot_writer=ws_writer,
    )

    spot = ws_service.record(_gap())
    clock.advance(1)

    contradictory = _report(
        reviews=(Review(weak_spot_id=spot.id, passed=True),),
        gaps=(_gap(topic="  GRAPHS ", subtopic="cycle   detection", detail="Still confused"),),
    )

    with pytest.raises(ValidationError) as exc_info:
        rep_service.save(contradictory)
    assert exc_info.value.field == "gaps[0]"

    # Verify rollback left spot and report store untouched
    assert uow.weak_spots.get(spot.id) == spot
    assert rep_writer.files == {}
    assert uow.reports.recent(Track.SDE) == ()


def test_report_service_failed_review_combined_with_gap_counts_once() -> None:
    clock = FixedClock(date(2026, 6, 1))
    uow = FakeUnitOfWork()
    ws_writer = FakeWeakSpotWriter()
    rep_writer = FakeReportWriter()
    ws_service = WeakSpotService(uow=uow, clock=clock, weak_spot_writer=ws_writer)
    rep_service = ReportService(
        uow=uow,
        clock=clock,
        report_writer=rep_writer,
        weak_spot_writer=ws_writer,
    )

    spot = ws_service.record(_gap(severity=3))
    clock.advance(1)
    # Pass once so streak is 1
    ws_service.review(Review(weak_spot_id=spot.id, passed=True))
    clock.advance(3)

    saved = rep_service.save(
        _report(
            reviews=(Review(weak_spot_id=spot.id, passed=False),),
            gaps=(
                replace(
                    _gap(
                        severity=5,
                        detail="Still conflated undirected and directed cycles",
                    ),
                    error_type=ErrorType.CONCEPT_GAP,
                ),
            ),
        )
    )
    assert saved.created is True
    assert len(saved.updated_spots) == 1
    updated = saved.updated_spots[0]
    assert updated.id == spot.id
    assert updated.occurrences == 2
    assert updated.streak == 0
    assert updated.severity == 5
    assert updated.error_type is ErrorType.CONCEPT_GAP
    assert updated.detail == "Still conflated undirected and directed cycles"
    assert updated.next_review == date(2026, 6, 6)


def test_report_service_passed_review_combined_with_unrelated_gap() -> None:
    clock = FixedClock(date(2026, 6, 1))
    uow = FakeUnitOfWork()
    ws_writer = FakeWeakSpotWriter()
    rep_writer = FakeReportWriter()
    ws_service = WeakSpotService(uow=uow, clock=clock, weak_spot_writer=ws_writer)
    rep_service = ReportService(
        uow=uow,
        clock=clock,
        report_writer=rep_writer,
        weak_spot_writer=ws_writer,
    )

    spot = ws_service.record(_gap(topic="Graphs", subtopic="Cycles"))
    clock.advance(1)

    saved = rep_service.save(
        _report(
            reviews=(Review(weak_spot_id=spot.id, passed=True),),
            gaps=(_gap(topic="Trees", subtopic="LCA", detail="Missed parent pointers"),),
        )
    )
    assert saved.created is True
    assert len(saved.updated_spots) == 2
    by_topic = {s.topic: s for s in saved.updated_spots}
    assert by_topic["Graphs"].streak == 1
    assert by_topic["Graphs"].next_review == date(2026, 6, 5)
    assert by_topic["Trees"].occurrences == 1
    assert by_topic["Trees"].next_review == date(2026, 6, 3)


def test_report_service_duplicate_report_is_idempotent() -> None:
    clock = FixedClock(date(2026, 6, 1))
    uow = FakeUnitOfWork()
    ws_writer = FakeWeakSpotWriter()
    rep_writer = FakeReportWriter()
    rep_service = ReportService(
        uow=uow,
        clock=clock,
        report_writer=rep_writer,
        weak_spot_writer=ws_writer,
    )

    report = _report(gaps=(_gap(),))
    first = rep_service.save(report)
    assert first.created is True
    assert len(first.updated_spots) == 1
    assert len(rep_writer.files) == 1
    writes_after_first = len(ws_writer.writes)

    # Sending the exact same report on the same day changes nothing
    second = rep_service.save(report)
    assert second.created is False
    assert second.path == first.path
    assert second.updated_spots == ()
    assert len(rep_writer.files) == 1
    assert len(ws_writer.writes) == writes_after_first
    stored_spot = uow.weak_spots.find(Track.SDE, "Graphs", "Cycle detection")
    assert stored_spot is not None
    assert stored_spot.occurrences == 1

    # Sending the same report on a new day produces a new digest and saves
    clock.advance(1)
    third = rep_service.save(report)
    assert third.created is True
    assert third.path != first.path
    stored_spot_after = uow.weak_spots.find(Track.SDE, "Graphs", "Cycle detection")
    assert stored_spot_after is not None
    assert stored_spot_after.occurrences == 2


def test_report_service_rolls_back_on_report_writer_failure() -> None:
    clock = FixedClock(date(2026, 6, 1))
    uow = FakeUnitOfWork()
    ws_writer = FakeWeakSpotWriter()
    rep_writer = FakeReportWriter()
    ws_service = WeakSpotService(uow=uow, clock=clock, weak_spot_writer=ws_writer)
    rep_service = ReportService(
        uow=uow,
        clock=clock,
        report_writer=rep_writer,
        weak_spot_writer=ws_writer,
    )

    spot = ws_service.record(_gap())
    clock.advance(1)

    rep_writer.fail_on_write = True
    with pytest.raises(StorageError):
        rep_service.save(
            _report(
                reviews=(Review(weak_spot_id=spot.id, passed=True),),
                gaps=(_gap(topic="Heaps", subtopic=""),),
            )
        )

    assert uow.rollbacks == 1
    assert uow.weak_spots.get(spot.id) == spot
    assert uow.weak_spots.find(Track.SDE, "Heaps", "") is None
    assert rep_writer.files == {}


def test_report_service_discards_file_and_rolls_back_when_store_or_commit_fails() -> None:
    clock = FixedClock(date(2026, 6, 1))
    uow = FakeUnitOfWork()
    ws_writer = FakeWeakSpotWriter()
    rep_writer = FakeReportWriter()
    rep_service = ReportService(
        uow=uow,
        clock=clock,
        report_writer=rep_writer,
        weak_spot_writer=ws_writer,
    )

    uow.reports.fail_on_add = True
    with pytest.raises(StorageError):
        rep_service.save(_report(gaps=(_gap(),)))

    assert len(rep_writer.discarded) == 1
    assert rep_writer.files == {}
    assert uow.weak_spots.list_open() == ()

    # Now test commit failure after reports.add succeeds
    uow.reports.fail_on_add = False
    uow.fail_on_commit = True
    with pytest.raises(StorageError):
        rep_service.save(_report(gaps=(_gap(),)))

    assert len(rep_writer.discarded) == 2
    assert rep_writer.files == {}
    assert uow.weak_spots.list_open() == ()
    assert uow.reports.recent(Track.SDE) == ()


def test_weak_spot_writer_failure_warns_without_failing_command() -> None:
    clock = FixedClock(date(2026, 6, 1))
    uow = FakeUnitOfWork()
    ws_writer = FakeWeakSpotWriter()
    rep_writer = FakeReportWriter()
    warnings: list[str] = []

    ws_service = WeakSpotService(
        uow=uow,
        clock=clock,
        weak_spot_writer=ws_writer,
        on_warning=warnings.append,
    )
    rep_service = ReportService(
        uow=uow,
        clock=clock,
        report_writer=rep_writer,
        weak_spot_writer=ws_writer,
        on_warning=warnings.append,
    )

    ws_writer.fail_on_write = True
    spot = ws_service.record(_gap())
    assert uow.weak_spots.get(spot.id) == spot
    assert len(warnings) == 1

    saved = rep_service.save(_report())
    assert saved.created is True
    assert len(warnings) == 2


def test_report_service_rejects_missing_review_spot() -> None:
    clock = FixedClock(date(2026, 6, 1))
    uow = FakeUnitOfWork()
    rep_service = ReportService(
        uow=uow,
        clock=clock,
        report_writer=FakeReportWriter(),
        weak_spot_writer=FakeWeakSpotWriter(),
    )

    with pytest.raises(NotFoundError):
        rep_service.save(_report(reviews=(Review(weak_spot_id=42, passed=True),)))


def test_brief_service_builds_track_scoped_and_global_briefs() -> None:
    clock = FixedClock(date(2026, 6, 1))
    uow = FakeUnitOfWork()
    ws_writer = FakeWeakSpotWriter()
    rep_writer = FakeReportWriter()
    materials = FakeMaterialsReader(has_profile=True, files=("resume.pdf", "profile.md"))

    ws_service = WeakSpotService(uow=uow, clock=clock, weak_spot_writer=ws_writer)
    rep_service = ReportService(
        uow=uow,
        clock=clock,
        report_writer=rep_writer,
        weak_spot_writer=ws_writer,
    )
    brief_service = BriefService(uow=uow, clock=clock, materials=materials)

    # Seed weak spots across two tracks
    ws_service.record(_gap(track=Track.SDE, topic="DP", severity=5))
    ws_service.record(_gap(track=Track.SDE, topic="Graphs", severity=4))
    ws_service.record(_gap(track=Track.SDE, topic="Trees", severity=3))
    ws_service.record(_gap(track=Track.SDE, topic="Strings", severity=2))
    ws_service.record(_gap(track=Track.AI_ML, topic="Transformers", severity=5))

    # Save 6 SDE reports and 1 AI/ML report to check 5-report window and track isolation
    for idx in range(6):
        clock.set_date(date(2026, 6, 2 + idx))
        rep_service.save(
            _with_questions(
                _report(track=Track.SDE, topic=f"SDE {idx}", overall_score=4),
                (f"SDE question {idx}", "Repeated question"),
                level=3,
            )
        )
    rep_service.save(
        _with_questions(
            _report(track=Track.AI_ML, topic="ML 1", overall_score=1),
            ("ML question 1",),
            level=2,
        )
    )

    sde_brief = brief_service.build(track=Track.SDE)
    assert sde_brief.track is Track.SDE
    assert len(sde_brief.due_spots) == 3
    assert [s.topic for s in sde_brief.due_spots] == ["DP", "Graphs", "Trees"]
    assert sde_brief.counts.open == 5
    assert sde_brief.suggested_level == 4
    # Only last 5 SDE reports: idx 5, 4, 3, 2, 1 (idx 0 excluded), deduplicated
    assert "SDE question 0" not in sde_brief.recent_questions
    assert "ML question 1" not in sde_brief.recent_questions
    assert sde_brief.recent_questions.count("Repeated question") == 1
    assert sde_brief.recent_questions[0] == "SDE question 5"
    assert sde_brief.has_profile is True
    assert sde_brief.material_files == ("profile.md", "resume.pdf")

    # Without a track: level is None, recent_questions is empty, due_spots spans tracks
    global_brief = brief_service.build(track=None, limit=2)
    assert global_brief.track is None
    assert global_brief.suggested_level is None
    assert global_brief.recent_questions == ()
    assert len(global_brief.due_spots) == 2

    with pytest.raises(ValidationError):
        brief_service.build(track=Track.SDE, limit=0)
