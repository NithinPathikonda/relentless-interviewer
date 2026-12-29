"""Application service for recording, reviewing, and summarizing weak spots."""

from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import date

from coach.domain.errors import NotFoundError, StorageError, ValidationError
from coach.domain.models import Gap, Review, Track, WeakSpot, WeakSpotCounts
from coach.domain.scheduler import apply_review, record_repeat
from coach.ports import Clock, UnitOfWork, WeakSpotWriter

STATS_RECENT_LIMIT = 10


@dataclass(frozen=True, slots=True, kw_only=True)
class ScorePoint:
    """One past session's date, difficulty level, and overall score."""

    created_on: date
    level: int
    overall_score: int


@dataclass(frozen=True, slots=True, kw_only=True)
class TrackProgress:
    """Recent score and level history for a single track."""

    track: Track
    recent: tuple[ScorePoint, ...]


@dataclass(frozen=True, slots=True, kw_only=True)
class Stats:
    """Weak-spot counts alongside the last 10 scores and levels per track."""

    counts: WeakSpotCounts
    recent_by_track: tuple[TrackProgress, ...]


class WeakSpotService:
    """Coordinates weak-spot updates, spaced-repetition reviews, and stats queries."""

    def __init__(
        self,
        *,
        uow: UnitOfWork,
        clock: Clock,
        weak_spot_writer: WeakSpotWriter,
        on_warning: Callable[[str], None] | None = None,
    ) -> None:
        """Inject transactional storage, clock, Markdown writer, and warning sink."""
        self._uow = uow
        self._clock = clock
        self._weak_spot_writer = weak_spot_writer
        self._on_warning = on_warning

    def record(self, gap: Gap) -> WeakSpot:
        """Create a new weak spot or increment an existing matching one."""
        today = self._clock.today()
        with self._uow as uow:
            existing = uow.weak_spots.find(gap.track, gap.topic, gap.subtopic)
            if existing is None:
                spot = uow.weak_spots.add(gap, today)
            else:
                spot = record_repeat(existing, gap, today)
                uow.weak_spots.update(spot)
            open_spots = uow.weak_spots.list_open()

        self._refresh_markdown(open_spots)
        return spot

    def review(self, review: Review) -> WeakSpot:
        """Apply a pass or fail review to an existing weak spot."""
        today = self._clock.today()
        open_spots: tuple[WeakSpot, ...] | None = None
        with self._uow as uow:
            existing = uow.weak_spots.get(review.weak_spot_id)
            if existing is None:
                raise NotFoundError(f"Weak spot {review.weak_spot_id} not found")
            updated = apply_review(existing, review.passed, today)
            if updated != existing:
                uow.weak_spots.update(updated)
                open_spots = uow.weak_spots.list_open()

        if open_spots is not None:
            self._refresh_markdown(open_spots)
        return updated

    def due(
        self,
        track: Track | None = None,
        limit: int | None = None,
    ) -> tuple[WeakSpot, ...]:
        """List open weak spots due on or before today."""
        if limit is not None and (isinstance(limit, bool) or limit < 1):
            raise ValidationError("limit", "must be at least 1")
        today = self._clock.today()
        with self._uow as uow:
            return uow.weak_spots.list_due(today, track=track, limit=limit)

    def stats(self) -> Stats:
        """Return weak-spot counts and up to 10 recent scores/levels per track."""
        with self._uow as uow:
            counts = uow.weak_spots.counts()
            recent_by_track: list[TrackProgress] = []
            for track in Track:
                summaries = uow.reports.recent(track=track, limit=STATS_RECENT_LIMIT)
                if summaries:
                    points = tuple(
                        ScorePoint(
                            created_on=summary.created_on,
                            level=summary.level,
                            overall_score=summary.overall_score,
                        )
                        for summary in summaries
                    )
                    recent_by_track.append(TrackProgress(track=track, recent=points))
        return Stats(counts=counts, recent_by_track=tuple(recent_by_track))

    def _refresh_markdown(self, open_spots: Sequence[WeakSpot]) -> None:
        try:
            self._weak_spot_writer.write(open_spots)
        except (StorageError, OSError) as exc:
            if self._on_warning is not None:
                self._on_warning(f"Warning: could not update weak spots markdown: {exc}")
