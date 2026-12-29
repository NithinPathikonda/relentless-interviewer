"""Application service for assembling the pre-session brief."""

from dataclasses import dataclass

from coach.domain.errors import ValidationError
from coach.domain.models import Track, WeakSpot, WeakSpotCounts
from coach.domain.progress import collect_recent_questions, suggest_level
from coach.ports import Clock, MaterialsReader, UnitOfWork

DEFAULT_DUE_LIMIT = 3
RECENT_REPORTS_WINDOW = 5
RECENT_QUESTIONS_LIMIT = 20


@dataclass(frozen=True, slots=True, kw_only=True)
class SessionBrief:
    """Compact context handed to the interviewer at the start of a session."""

    track: Track | None
    due_spots: tuple[WeakSpot, ...]
    counts: WeakSpotCounts
    suggested_level: int | None
    recent_questions: tuple[str, ...]
    has_profile: bool
    material_files: tuple[str, ...]


class BriefService:
    """Gathers due weak spots, difficulty suggestion, recent questions, and materials."""

    def __init__(
        self,
        *,
        uow: UnitOfWork,
        clock: Clock,
        materials: MaterialsReader,
    ) -> None:
        """Inject transactional storage, clock, and materials reader."""
        self._uow = uow
        self._clock = clock
        self._materials = materials

    def build(
        self,
        track: Track | None = None,
        limit: int = DEFAULT_DUE_LIMIT,
    ) -> SessionBrief:
        """Build the startup brief for an optional track and due-spot limit."""
        if isinstance(limit, bool) or limit < 1:
            raise ValidationError("limit", "must be at least 1")

        today = self._clock.today()
        with self._uow as uow:
            due_spots = uow.weak_spots.list_due(today, track=track, limit=limit)
            counts = uow.weak_spots.counts()
            if track is not None:
                recent_reports = uow.reports.recent(track=track, limit=RECENT_REPORTS_WINDOW)
                suggested_level: int | None = suggest_level(recent_reports)
                recent_questions = collect_recent_questions(
                    recent_reports,
                    limit=RECENT_QUESTIONS_LIMIT,
                )
            else:
                suggested_level = None
                recent_questions = ()

        return SessionBrief(
            track=track,
            due_spots=due_spots,
            counts=counts,
            suggested_level=suggested_level,
            recent_questions=recent_questions,
            has_profile=self._materials.has_profile(),
            material_files=self._materials.list_files(),
        )
