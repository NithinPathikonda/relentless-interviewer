"""Pure spaced-repetition scheduling rules for weak spots."""

from datetime import date, timedelta

from coach.domain.models import Gap, Status, WeakSpot

FAIL_INTERVAL_DAYS = 1
STREAK_ONE_INTERVAL_DAYS = 3
STREAK_TWO_INTERVAL_DAYS = 14
CLOSE_STREAK = 3


def open_new(gap: Gap, spot_id: int, today: date) -> WeakSpot:
    """Create a newly opened weak spot due for its first review tomorrow."""
    return WeakSpot(
        id=spot_id,
        track=gap.track,
        topic=gap.topic,
        subtopic=gap.subtopic,
        error_type=gap.error_type,
        severity=gap.severity,
        detail=gap.detail,
        occurrences=1,
        streak=0,
        status=Status.OPEN,
        next_review=today + timedelta(days=FAIL_INTERVAL_DAYS),
        created_on=today,
        updated_on=today,
    )


def record_repeat(spot: WeakSpot, gap: Gap, today: date) -> WeakSpot:
    """Reopen or reset a weak spot when the same mistake recurs."""
    return WeakSpot(
        id=spot.id,
        track=spot.track,
        topic=spot.topic,
        subtopic=spot.subtopic,
        error_type=gap.error_type,
        severity=max(spot.severity, gap.severity),
        detail=gap.detail,
        occurrences=spot.occurrences + 1,
        streak=0,
        status=Status.OPEN,
        next_review=today + timedelta(days=FAIL_INTERVAL_DAYS),
        created_on=spot.created_on,
        updated_on=today,
    )


def apply_review(spot: WeakSpot, passed: bool, today: date) -> WeakSpot:
    """Advance or reset a weak spot's spaced-repetition schedule after a review."""
    if not passed:
        return WeakSpot(
            id=spot.id,
            track=spot.track,
            topic=spot.topic,
            subtopic=spot.subtopic,
            error_type=spot.error_type,
            severity=spot.severity,
            detail=spot.detail,
            occurrences=spot.occurrences,
            streak=0,
            status=Status.OPEN,
            next_review=today + timedelta(days=FAIL_INTERVAL_DAYS),
            created_on=spot.created_on,
            updated_on=today,
        )

    if spot.status is Status.CLOSED or spot.next_review is None or spot.next_review > today:
        return spot

    new_streak = spot.streak + 1
    if new_streak >= CLOSE_STREAK:
        return WeakSpot(
            id=spot.id,
            track=spot.track,
            topic=spot.topic,
            subtopic=spot.subtopic,
            error_type=spot.error_type,
            severity=spot.severity,
            detail=spot.detail,
            occurrences=spot.occurrences,
            streak=CLOSE_STREAK,
            status=Status.CLOSED,
            next_review=None,
            created_on=spot.created_on,
            updated_on=today,
        )

    interval_days = STREAK_ONE_INTERVAL_DAYS if new_streak == 1 else STREAK_TWO_INTERVAL_DAYS
    return WeakSpot(
        id=spot.id,
        track=spot.track,
        topic=spot.topic,
        subtopic=spot.subtopic,
        error_type=spot.error_type,
        severity=spot.severity,
        detail=spot.detail,
        occurrences=spot.occurrences,
        streak=new_streak,
        status=Status.OPEN,
        next_review=today + timedelta(days=interval_days),
        created_on=spot.created_on,
        updated_on=today,
    )
