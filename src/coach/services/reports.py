"""Application service for validating, deduplicating, and atomically saving reports."""

import hashlib
import json
from collections.abc import Callable, Sequence
from dataclasses import asdict, dataclass
from datetime import date
from pathlib import Path

from coach.domain.errors import NotFoundError, StorageError, ValidationError
from coach.domain.models import Gap, Report, Review, Track, WeakSpot, normalize_key
from coach.domain.scheduler import apply_review, record_repeat
from coach.ports import Clock, ReportWriter, UnitOfWork, WeakSpotWriter


@dataclass(frozen=True, slots=True, kw_only=True)
class SavedReport:
    """Outcome of saving a session report."""

    path: Path
    created: bool
    updated_spots: tuple[WeakSpot, ...]


def report_digest(report: Report, today: date) -> str:
    """Compute the canonical SHA-256 digest of a report for a given calendar date."""
    payload = {
        "date": today.isoformat(),
        "report": asdict(report),
    }
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


type SpotKey = tuple[Track, str, str]
type ResolvedReview = tuple[Review, WeakSpot]


def _spot_key(track: Track, topic: str, subtopic: str) -> SpotKey:
    return (track, normalize_key(topic), normalize_key(subtopic))


class ReportService:
    """Saves session reports and updates weak spots as one atomic operation."""

    def __init__(
        self,
        *,
        uow: UnitOfWork,
        clock: Clock,
        report_writer: ReportWriter,
        weak_spot_writer: WeakSpotWriter,
        on_warning: Callable[[str], None] | None = None,
    ) -> None:
        """Inject transactional storage, clock, file writers, and warning callback."""
        self._uow = uow
        self._clock = clock
        self._report_writer = report_writer
        self._weak_spot_writer = weak_spot_writer
        self._on_warning = on_warning

    def save(self, report: Report) -> SavedReport:
        """Save a report idempotently, updating reviewed and gapped weak spots together."""
        today = self._clock.today()
        digest = report_digest(report, today)
        written_path: Path | None = None

        try:
            with self._uow as uow:
                existing_path = uow.reports.find_by_digest(digest)
                if existing_path is not None:
                    return SavedReport(
                        path=Path(existing_path),
                        created=False,
                        updated_spots=(),
                    )

                updated_spots = self._apply_reviews_and_gaps(uow, report, today)
                written_path = self._report_writer.write(report, today, digest)
                uow.reports.add(digest, str(written_path), report, today)
                open_spots = uow.weak_spots.list_open()
        except BaseException:
            if written_path is not None:
                self._report_writer.discard(written_path)
            raise

        self._refresh_markdown(open_spots)
        return SavedReport(
            path=written_path,
            created=True,
            updated_spots=updated_spots,
        )

    def _apply_reviews_and_gaps(
        self,
        uow: UnitOfWork,
        report: Report,
        today: date,
    ) -> tuple[WeakSpot, ...]:
        resolved_reviews, reviewed_by_key = self._resolve_reviews(uow, report.reviews)
        failed_replaced_by_gap = self._check_gap_contradictions(report.gaps, reviewed_by_key)

        updated_by_id: dict[int, WeakSpot] = {}
        for rev, spot in resolved_reviews:
            if spot.id in failed_replaced_by_gap:
                continue
            updated = apply_review(spot, rev.passed, today)
            if updated != spot:
                uow.weak_spots.update(updated)
            updated_by_id[updated.id] = updated

        for gap in report.gaps:
            existing = uow.weak_spots.find(gap.track, gap.topic, gap.subtopic)
            if existing is None:
                spot = uow.weak_spots.add(gap, today)
            else:
                spot = record_repeat(existing, gap, today)
                uow.weak_spots.update(spot)
            updated_by_id[spot.id] = spot

        return tuple(updated_by_id.values())

    def _resolve_reviews(
        self,
        uow: UnitOfWork,
        reviews: Sequence[Review],
    ) -> tuple[list[ResolvedReview], dict[SpotKey, ResolvedReview]]:
        resolved: list[ResolvedReview] = []
        by_key: dict[SpotKey, ResolvedReview] = {}
        for rev in reviews:
            spot = uow.weak_spots.get(rev.weak_spot_id)
            if spot is None:
                raise NotFoundError(f"Weak spot {rev.weak_spot_id} not found")
            resolved.append((rev, spot))
            by_key[_spot_key(spot.track, spot.topic, spot.subtopic)] = (rev, spot)
        return resolved, by_key

    def _check_gap_contradictions(
        self,
        gaps: Sequence[Gap],
        reviewed_by_key: dict[SpotKey, ResolvedReview],
    ) -> set[int]:
        failed_replaced_by_gap: set[int] = set()
        for idx, gap in enumerate(gaps):
            matched = reviewed_by_key.get(_spot_key(gap.track, gap.topic, gap.subtopic))
            if matched is None:
                continue
            matched_review, matched_spot = matched
            if matched_review.passed:
                raise ValidationError(
                    f"gaps[{idx}]",
                    f"contradicts passed review for weak spot {matched_spot.id}",
                )
            failed_replaced_by_gap.add(matched_spot.id)
        return failed_replaced_by_gap

    def _refresh_markdown(self, open_spots: Sequence[WeakSpot]) -> None:
        try:
            self._weak_spot_writer.write(open_spots)
        except (StorageError, OSError) as exc:
            if self._on_warning is not None:
                self._on_warning(f"Warning: could not update weak spots markdown: {exc}")
