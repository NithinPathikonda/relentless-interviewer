"""Unit tests for domain models, enums, and validation rules."""

from datetime import date, datetime
from typing import cast

import pytest

from coach.domain.errors import ValidationError
from coach.domain.models import (
    DimensionScore,
    ErrorType,
    Gap,
    Phrasing,
    QuestionResult,
    Report,
    ReportSummary,
    Review,
    Status,
    Track,
    WeakSpot,
    normalize_key,
)


def _make_dimensions(count: int = 3) -> tuple[DimensionScore, ...]:
    names = ("Correctness", "Clarity", "Tradeoffs", "Testing", "Depth", "Structure")
    return tuple(
        DimensionScore(name=names[i], score=3, evidence=f"Observed evidence {i + 1}")
        for i in range(count)
    )


def _make_question(score: int = 3, confidence: int | None = None) -> QuestionResult:
    return QuestionResult(
        question="Explain LRU cache eviction.",
        answer_summary="Used hash map and doubly linked list.",
        worked=("Correct O(1) design",),
        missed=("Empty capacity check",),
        model_answer="Handle capacity 0 before inserting.",
        score=score,
        confidence=confidence,
    )


def _make_report(
    *,
    dimensions: tuple[DimensionScore, ...] | None = None,
    questions: tuple[QuestionResult, ...] | None = None,
    next_drills: tuple[str, ...] = ("Drill 1", "Drill 2", "Drill 3"),
    reviews: tuple[Review, ...] = (),
) -> Report:
    return Report(
        track=Track.SDE,
        topic="Data Structures",
        level=3,
        verdict="Borderline hire",
        overall_score=3,
        dimensions=_make_dimensions(3) if dimensions is None else dimensions,
        summary="Solid core idea, missed edge cases.",
        questions=(_make_question(),) if questions is None else questions,
        phrasing=(Phrasing(said="I guess it is fast", stronger="It runs in O(1) time"),),
        study_notes=("Review sentinel nodes",),
        next_drills=next_drills,
        gaps=(),
        reviews=reviews,
    )


def test_normalize_key_folds_case_and_collapses_whitespace() -> None:
    assert normalize_key("  Dynamic   Programming \t ") == "dynamic programming"


def test_gap_trims_text_and_allows_blank_subtopic() -> None:
    gap = Gap(
        track=Track.SDE,
        topic="  Graphs  ",
        subtopic="   ",
        error_type=ErrorType.MISSED_EDGE_CASE,
        severity=4,
        detail="  Forgot disconnected components  ",
    )
    assert gap.topic == "Graphs"
    assert gap.subtopic == ""
    assert gap.detail == "Forgot disconnected components"


@pytest.mark.parametrize("bad_severity", [0, 6, True, False, "3"])
def test_gap_rejects_invalid_severity(bad_severity: object) -> None:
    with pytest.raises(ValidationError) as exc_info:
        Gap(
            track=Track.SDE,
            topic="Graphs",
            error_type=ErrorType.LOGIC_ERROR,
            severity=cast(int, bad_severity),
            detail="Off by one",
        )
    assert exc_info.value.field == "severity"


def test_gap_rejects_blank_topic_and_bad_enum() -> None:
    with pytest.raises(ValidationError) as exc_info:
        Gap(
            track=Track.SDE,
            topic="   ",
            error_type=ErrorType.LOGIC_ERROR,
            severity=3,
            detail="Detail",
        )
    assert exc_info.value.field == "topic"

    with pytest.raises(ValidationError) as exc_info2:
        Gap(
            track=cast(Track, "invalid-track"),
            topic="Graphs",
            error_type=ErrorType.LOGIC_ERROR,
            severity=3,
            detail="Detail",
        )
    assert exc_info2.value.field == "track"


def test_weak_spot_invariants_for_open_closed_and_dates() -> None:
    day = date(2026, 5, 1)
    with pytest.raises(ValidationError) as exc_info:
        WeakSpot(
            id=1,
            track=Track.SDE,
            topic="Trees",
            error_type=ErrorType.CONCEPT_GAP,
            severity=3,
            detail="Missed balance factor",
            occurrences=1,
            streak=3,
            status=Status.CLOSED,
            next_review=day,
            created_on=day,
            updated_on=day,
        )
    assert exc_info.value.field == "next_review"

    with pytest.raises(ValidationError) as exc_info2:
        WeakSpot(
            id=1,
            track=Track.SDE,
            topic="Trees",
            error_type=ErrorType.CONCEPT_GAP,
            severity=3,
            detail="Missed balance factor",
            occurrences=1,
            streak=0,
            status=Status.OPEN,
            next_review=None,
            created_on=day,
            updated_on=day,
        )
    assert exc_info2.value.field == "next_review"

    with pytest.raises(ValidationError) as exc_info3:
        WeakSpot(
            id=1,
            track=Track.SDE,
            topic="Trees",
            error_type=ErrorType.CONCEPT_GAP,
            severity=3,
            detail="Missed balance factor",
            occurrences=1,
            streak=0,
            status=Status.OPEN,
            next_review=date(2026, 5, 2),
            created_on=date(2026, 5, 5),
            updated_on=date(2026, 5, 4),
        )
    assert exc_info3.value.field == "updated_on"

    with pytest.raises(ValidationError) as exc_info4:
        WeakSpot(
            id=1,
            track=Track.SDE,
            topic="Trees",
            error_type=ErrorType.CONCEPT_GAP,
            severity=3,
            detail="Missed balance factor",
            occurrences=1,
            streak=0,
            status=Status.OPEN,
            next_review=cast(date, datetime(2026, 5, 2, 10, 0)),
            created_on=day,
            updated_on=day,
        )
    assert exc_info4.value.field == "next_review"


def test_review_rejects_bool_id_and_non_bool_passed() -> None:
    with pytest.raises(ValidationError) as exc_info:
        Review(weak_spot_id=cast(int, True), passed=True)
    assert exc_info.value.field == "weak_spot_id"

    with pytest.raises(ValidationError) as exc_info2:
        Review(weak_spot_id=1, passed=cast(bool, 1))
    assert exc_info2.value.field == "passed"


def test_question_result_confidence_and_score_validation() -> None:
    valid = _make_question(score=5, confidence=4)
    assert valid.confidence == 4

    with pytest.raises(ValidationError) as exc_info:
        _make_question(score=3, confidence=0)
    assert exc_info.value.field == "confidence"

    with pytest.raises(ValidationError) as exc_info2:
        _make_question(score=3, confidence=cast(int, True))
    assert exc_info2.value.field == "confidence"


def test_report_validates_dimensions_drills_questions_and_reviews() -> None:
    report = _make_report()
    assert len(report.dimensions) == 3

    with pytest.raises(ValidationError) as exc_info:
        _make_report(dimensions=_make_dimensions(2))
    assert exc_info.value.field == "dimensions"

    with pytest.raises(ValidationError) as exc_info2:
        _make_report(
            dimensions=(
                DimensionScore(name="Clarity", score=4, evidence="Clear framing"),
                DimensionScore(name=" clarity ", score=3, evidence="Duplicate name"),
                DimensionScore(name="Depth", score=4, evidence="Good depth"),
            )
        )
    assert exc_info2.value.field == "dimensions[1].name"

    with pytest.raises(ValidationError) as exc_info3:
        _make_report(next_drills=("Only one", "Only two"))
    assert exc_info3.value.field == "next_drills"

    with pytest.raises(ValidationError) as exc_info4:
        _make_report(questions=())
    assert exc_info4.value.field == "questions"

    with pytest.raises(ValidationError) as exc_info5:
        _make_report(
            reviews=(
                Review(weak_spot_id=2, passed=True),
                Review(weak_spot_id=2, passed=False),
            )
        )
    assert exc_info5.value.field == "reviews[1].weak_spot_id"


def test_report_summary_and_validation_error_str() -> None:
    summary = ReportSummary(
        track=Track.AI_ML,
        topic="  Attention  ",
        level=4,
        overall_score=4,
        questions=("  Why scale dot product? ",),
        created_on=date(2026, 6, 1),
    )
    assert summary.topic == "Attention"
    assert summary.questions == ("Why scale dot product?",)

    err = ValidationError("gaps[0].severity", "must be between 1 and 5")
    assert str(err) == "gaps[0].severity: must be between 1 and 5"
    assert str(ValidationError("", "generic")) == "generic"
