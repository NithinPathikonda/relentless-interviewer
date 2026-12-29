"""Unit tests for pure spaced-repetition scheduling rules."""

from datetime import date

from coach.domain.models import ErrorType, Gap, Status, Track
from coach.domain.scheduler import apply_review, open_new, record_repeat


def _gap(
    *,
    severity: int = 3,
    detail: str = "Missed base case",
    error_type: ErrorType = ErrorType.MISSED_EDGE_CASE,
) -> Gap:
    return Gap(
        track=Track.SDE,
        topic="Recursion",
        subtopic="Base cases",
        error_type=error_type,
        severity=severity,
        detail=detail,
    )


def test_open_new_starts_streak_zero_due_next_day() -> None:
    day = date(2026, 6, 1)
    spot = open_new(_gap(), spot_id=7, today=day)
    assert spot.id == 7
    assert spot.occurrences == 1
    assert spot.streak == 0
    assert spot.status is Status.OPEN
    assert spot.next_review == date(2026, 6, 2)
    assert spot.created_on == day
    assert spot.updated_on == day


def test_full_pass_schedule_closes_after_three_due_passes() -> None:
    spot = open_new(_gap(), spot_id=1, today=date(2026, 6, 1))

    # First due pass -> streak 1, due in 3 days
    after_first = apply_review(spot, passed=True, today=date(2026, 6, 2))
    assert after_first.streak == 1
    assert after_first.status is Status.OPEN
    assert after_first.next_review == date(2026, 6, 5)
    assert after_first.updated_on == date(2026, 6, 2)

    # Repeating a pass on the same day does not skip the schedule
    same_day_repeat = apply_review(after_first, passed=True, today=date(2026, 6, 2))
    assert same_day_repeat == after_first

    # Second due pass (overdue by 1 day) -> streak 2, due in 14 days from today
    after_second = apply_review(after_first, passed=True, today=date(2026, 6, 6))
    assert after_second.streak == 2
    assert after_second.status is Status.OPEN
    assert after_second.next_review == date(2026, 6, 20)

    # Third due pass -> streak 3, closed, next_review cleared
    after_third = apply_review(after_second, passed=True, today=date(2026, 6, 20))
    assert after_third.streak == 3
    assert after_third.status is Status.CLOSED
    assert after_third.next_review is None
    assert after_third.updated_on == date(2026, 6, 20)

    # Passing when already closed leaves it unchanged
    closed_again = apply_review(after_third, passed=True, today=date(2026, 6, 25))
    assert closed_again == after_third


def test_early_pass_before_due_date_is_ignored() -> None:
    spot = open_new(_gap(), spot_id=1, today=date(2026, 6, 1))
    early = apply_review(spot, passed=True, today=date(2026, 6, 1))
    assert early == spot


def test_fail_after_two_passes_resets_streak_and_schedules_tomorrow() -> None:
    spot = open_new(_gap(), spot_id=1, today=date(2026, 6, 1))
    spot = apply_review(spot, passed=True, today=date(2026, 6, 2))
    spot = apply_review(spot, passed=True, today=date(2026, 6, 5))
    assert spot.streak == 2
    assert spot.next_review == date(2026, 6, 19)

    # Fail even before next_review resets immediately
    failed = apply_review(spot, passed=False, today=date(2026, 6, 10))
    assert failed.streak == 0
    assert failed.occurrences == 1
    assert failed.status is Status.OPEN
    assert failed.next_review == date(2026, 6, 11)
    assert failed.updated_on == date(2026, 6, 10)


def test_reopen_closed_spot_via_record_repeat_and_failed_review() -> None:
    spot = open_new(_gap(severity=3), spot_id=1, today=date(2026, 6, 1))
    spot = apply_review(spot, passed=True, today=date(2026, 6, 2))
    spot = apply_review(spot, passed=True, today=date(2026, 6, 5))
    closed = apply_review(spot, passed=True, today=date(2026, 6, 19))
    assert closed.status is Status.CLOSED

    # Reopen via record_repeat with higher severity and new error_type/detail
    reopened = record_repeat(
        closed,
        _gap(
            severity=5,
            detail="Stack overflow on cyclic graph",
            error_type=ErrorType.LOGIC_ERROR,
        ),
        today=date(2026, 7, 1),
    )
    assert reopened.status is Status.OPEN
    assert reopened.occurrences == 2
    assert reopened.streak == 0
    assert reopened.severity == 5
    assert reopened.error_type is ErrorType.LOGIC_ERROR
    assert reopened.detail == "Stack overflow on cyclic graph"
    assert reopened.next_review == date(2026, 7, 2)
    assert reopened.created_on == date(2026, 6, 1)
    assert reopened.updated_on == date(2026, 7, 1)

    # Repeat with lower severity preserves the higher severity
    kept_higher = record_repeat(
        reopened,
        _gap(severity=2, detail="Forgot empty input"),
        today=date(2026, 7, 2),
    )
    assert kept_higher.severity == 5
    assert kept_higher.occurrences == 3
    assert kept_higher.detail == "Forgot empty input"

    # Reopen a closed spot via plain failed review
    reopened_by_fail = apply_review(closed, passed=False, today=date(2026, 7, 3))
    assert reopened_by_fail.status is Status.OPEN
    assert reopened_by_fail.streak == 0
    assert reopened_by_fail.occurrences == 1
    assert reopened_by_fail.next_review == date(2026, 7, 4)
