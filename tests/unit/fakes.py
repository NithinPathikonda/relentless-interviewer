"""In-memory fakes and a fixed clock for isolated unit tests."""

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date, timedelta
from pathlib import Path
from types import TracebackType
from typing import Self

from coach.domain.errors import StorageError
from coach.domain.models import (
    Gap,
    Report,
    ReportSummary,
    Status,
    Track,
    TrackCounts,
    WeakSpot,
    WeakSpotCounts,
    normalize_key,
)
from coach.domain.scheduler import open_new


class FixedClock:
    """Controllable clock for deterministic date testing."""

    def __init__(self, current: date) -> None:
        self._current = current

    def today(self) -> date:
        return self._current

    def advance(self, days: int) -> date:
        self._current = self._current + timedelta(days=days)
        return self._current

    def set_date(self, new_date: date) -> None:
        self._current = new_date


@dataclass(frozen=True, slots=True)
class _StoredReport:
    digest: str
    path: str
    summary: ReportSummary


class InMemoryWeakSpotRepository:
    """In-memory implementation of WeakSpotRepository matching SQLite rules."""

    def __init__(self) -> None:
        self._spots: dict[int, WeakSpot] = {}
        self._next_id = 1

    def snapshot(self) -> tuple[dict[int, WeakSpot], int]:
        return (dict(self._spots), self._next_id)

    def restore(self, state: tuple[dict[int, WeakSpot], int]) -> None:
        spots, next_id = state
        self._spots = dict(spots)
        self._next_id = next_id

    def get(self, weak_spot_id: int) -> WeakSpot | None:
        return self._spots.get(weak_spot_id)

    def find(self, track: Track, topic: str, subtopic: str) -> WeakSpot | None:
        topic_key = normalize_key(topic)
        subtopic_key = normalize_key(subtopic)
        for spot in self._spots.values():
            if (
                spot.track is track
                and normalize_key(spot.topic) == topic_key
                and normalize_key(spot.subtopic) == subtopic_key
            ):
                return spot
        return None

    def add(self, gap: Gap, today: date) -> WeakSpot:
        if self.find(gap.track, gap.topic, gap.subtopic) is not None:
            raise StorageError("duplicate weak spot")
        spot = open_new(gap, self._next_id, today)
        self._spots[spot.id] = spot
        self._next_id += 1
        return spot

    def update(self, spot: WeakSpot) -> None:
        if spot.id not in self._spots:
            raise StorageError(f"weak spot {spot.id} does not exist")
        self._spots[spot.id] = spot

    def list_open(self) -> tuple[WeakSpot, ...]:
        open_spots = [spot for spot in self._spots.values() if spot.status is Status.OPEN]
        open_spots.sort(key=lambda s: (-s.severity, s.next_review or date.max, s.id))
        return tuple(open_spots)

    def list_due(
        self,
        today: date,
        track: Track | None = None,
        limit: int | None = None,
    ) -> tuple[WeakSpot, ...]:
        due_spots = [
            spot
            for spot in self._spots.values()
            if spot.status is Status.OPEN
            and spot.next_review is not None
            and spot.next_review <= today
            and (track is None or spot.track is track)
        ]
        due_spots.sort(key=lambda s: (-s.severity, s.next_review or date.max, s.id))
        if limit is not None:
            due_spots = due_spots[:limit]
        return tuple(due_spots)

    def counts(self) -> WeakSpotCounts:
        open_total = 0
        closed_total = 0
        per_track: dict[Track, list[int]] = {}
        for spot in self._spots.values():
            bucket = per_track.setdefault(spot.track, [0, 0])
            if spot.status is Status.OPEN:
                open_total += 1
                bucket[0] += 1
            else:
                closed_total += 1
                bucket[1] += 1
        by_track = tuple(
            TrackCounts(track=track, open=per_track[track][0], closed=per_track[track][1])
            for track in Track
            if track in per_track
        )
        return WeakSpotCounts(open=open_total, closed=closed_total, by_track=by_track)


class InMemoryReportStore:
    """In-memory implementation of ReportStore supporting failure injection."""

    def __init__(self) -> None:
        self._reports: list[_StoredReport] = []
        self._by_digest: dict[str, str] = {}
        self.fail_on_add = False

    def snapshot(self) -> tuple[list[_StoredReport], dict[str, str]]:
        return (list(self._reports), dict(self._by_digest))

    def restore(self, state: tuple[list[_StoredReport], dict[str, str]]) -> None:
        reports, by_digest = state
        self._reports = list(reports)
        self._by_digest = dict(by_digest)

    def find_by_digest(self, digest: str) -> str | None:
        return self._by_digest.get(digest)

    def add(self, digest: str, path: str, report: Report, today: date) -> None:
        if self.fail_on_add:
            raise StorageError("simulated report store failure")
        if digest in self._by_digest:
            raise StorageError("duplicate digest")
        summary = ReportSummary(
            track=report.track,
            topic=report.topic,
            level=report.level,
            overall_score=report.overall_score,
            questions=tuple(item.question for item in report.questions),
            created_on=today,
        )
        self._reports.append(_StoredReport(digest=digest, path=path, summary=summary))
        self._by_digest[digest] = path

    def recent(
        self,
        track: Track | None = None,
        limit: int = 10,
    ) -> tuple[ReportSummary, ...]:
        filtered = [
            entry.summary
            for entry in reversed(self._reports)
            if track is None or entry.summary.track is track
        ]
        filtered.sort(key=lambda s: s.created_on, reverse=True)
        return tuple(filtered[:limit])


class FakeUnitOfWork:
    """In-memory unit of work that snapshots state on enter and truly rolls back on error."""

    def __init__(self) -> None:
        self._weak_spots = InMemoryWeakSpotRepository()
        self._reports = InMemoryReportStore()
        self._ws_snapshot: tuple[dict[int, WeakSpot], int] | None = None
        self._rep_snapshot: tuple[list[_StoredReport], dict[str, str]] | None = None
        self.fail_on_commit = False
        self.commits = 0
        self.rollbacks = 0

    @property
    def weak_spots(self) -> InMemoryWeakSpotRepository:
        return self._weak_spots

    @property
    def reports(self) -> InMemoryReportStore:
        return self._reports

    def __enter__(self) -> Self:
        self._ws_snapshot = self._weak_spots.snapshot()
        self._rep_snapshot = self._reports.snapshot()
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc_val: BaseException | None,
        exc_tb: TracebackType | None,
    ) -> None:
        if exc_type is not None or self.fail_on_commit:
            if self._ws_snapshot is not None:
                self._weak_spots.restore(self._ws_snapshot)
            if self._rep_snapshot is not None:
                self._reports.restore(self._rep_snapshot)
            self.rollbacks += 1
            if exc_type is None and self.fail_on_commit:
                raise StorageError("simulated commit failure")
            return
        self.commits += 1


class FakeReportWriter:
    """In-memory report writer that records written and discarded paths."""

    def __init__(self) -> None:
        self.files: dict[Path, tuple[Report, date, str]] = {}
        self.discarded: list[Path] = []
        self.fail_on_write = False

    def write(self, report: Report, today: date, digest: str) -> Path:
        if self.fail_on_write:
            raise StorageError("simulated report writer failure")
        path = Path(f"reports/{today.isoformat()}_{report.track.value}_{digest[:8]}.md")
        self.files[path] = (report, today, digest)
        return path

    def discard(self, path: Path) -> None:
        self.discarded.append(path)
        self.files.pop(path, None)


class FakeWeakSpotWriter:
    """In-memory weak-spot Markdown writer with optional failure injection."""

    def __init__(self) -> None:
        self.writes: list[tuple[WeakSpot, ...]] = []
        self.fail_on_write = False

    def write(self, spots: Sequence[WeakSpot]) -> None:
        if self.fail_on_write:
            raise StorageError("simulated weak-spot writer failure")
        self.writes.append(tuple(spots))


class FakeMaterialsReader:
    """In-memory materials directory inspector."""

    def __init__(
        self,
        *,
        has_profile: bool = False,
        files: Sequence[str] = (),
    ) -> None:
        self._has_profile = has_profile
        self._files = tuple(sorted(files))

    def has_profile(self) -> bool:
        return self._has_profile

    def list_files(self) -> tuple[str, ...]:
        return self._files
