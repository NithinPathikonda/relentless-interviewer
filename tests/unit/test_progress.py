"""Unit tests for difficulty suggestion and recent-question collection."""

from datetime import date

from coach.domain.models import ReportSummary, Track
from coach.domain.progress import collect_recent_questions, suggest_level


def _summary(
    *,
    level: int,
    score: int,
    questions: tuple[str, ...] = ("Q1",),
    day: int = 1,
) -> ReportSummary:
    return ReportSummary(
        track=Track.SDE,
        topic="Algorithms",
        level=level,
        overall_score=score,
        questions=questions,
        created_on=date(2026, 6, day),
    )


def test_suggest_level_no_history_returns_two() -> None:
    assert suggest_level(()) == 2


def test_suggest_level_single_session() -> None:
    assert suggest_level((_summary(level=2, score=4),)) == 3
    assert suggest_level((_summary(level=2, score=3),)) == 2
    assert suggest_level((_summary(level=2, score=2),)) == 1


def test_suggest_level_two_sessions_at_same_level() -> None:
    # Average 4.0 -> up
    assert suggest_level((_summary(level=3, score=5), _summary(level=3, score=3))) == 4
    # Average 3.5 -> unchanged
    assert suggest_level((_summary(level=3, score=4), _summary(level=3, score=3))) == 3
    # Average 2.5 -> unchanged
    assert suggest_level((_summary(level=3, score=3), _summary(level=3, score=2))) == 3
    # Average 2.0 -> down
    assert suggest_level((_summary(level=3, score=1), _summary(level=3, score=3))) == 2


def test_suggest_level_mixed_levels_uses_newest_two_at_newest_level() -> None:
    history = (
        _summary(level=3, score=5, day=5),  # newest, level 3
        _summary(level=2, score=1, day=4),  # ignored: different level
        _summary(level=4, score=1, day=3),  # ignored: different level
        _summary(level=3, score=3, day=2),  # second at level 3 -> avg (5+3)/2 = 4.0
        _summary(level=3, score=1, day=1),  # third at level 3 -> outside window of 2
    )
    assert suggest_level(history) == 4


def test_suggest_level_clamps_at_both_limits() -> None:
    assert suggest_level((_summary(level=5, score=5), _summary(level=5, score=5))) == 5
    assert suggest_level((_summary(level=1, score=1), _summary(level=1, score=1))) == 1


def test_collect_recent_questions_deduplicates_and_caps_limit() -> None:
    history = (
        _summary(level=3, score=4, questions=("Design a rate limiter", "  Two   Sum  "), day=3),
        _summary(level=3, score=4, questions=("two sum", "Design an LRU cache"), day=2),
        _summary(level=3, score=4, questions=("DESIGN A RATE LIMITER", "Merge intervals"), day=1),
    )
    assert collect_recent_questions(history) == (
        "Design a rate limiter",
        "Two   Sum",
        "Design an LRU cache",
        "Merge intervals",
    )

    many = tuple(
        _summary(level=3, score=4, questions=(f"Question {i}",), day=min(28, i + 1))
        for i in range(25)
    )
    collected = collect_recent_questions(many, limit=20)
    assert len(collected) == 20
    assert collected[0] == "Question 0"
    assert collected[-1] == "Question 19"
