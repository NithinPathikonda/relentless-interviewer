"""Port protocols defining the boundary between services and adapters."""

from collections.abc import Generator, Sequence
from dataclasses import dataclass
from datetime import date
from enum import StrEnum
from pathlib import Path
from types import TracebackType
from typing import Protocol, Self

from coach.domain.models import Gap, Report, ReportSummary, Track, WeakSpot, WeakSpotCounts


class Clock(Protocol):
    """Provides the current calendar date for scheduling and timestamps."""

    def today(self) -> date:
        """Return today's local date."""
        ...


class WeakSpotRepository(Protocol):
    """Persistence interface for weak spots."""

    def get(self, weak_spot_id: int) -> WeakSpot | None:
        """Fetch one weak spot by its numeric identifier."""
        ...

    def find(self, track: Track, topic: str, subtopic: str) -> WeakSpot | None:
        """Find a weak spot matching track and normalized topic/subtopic."""
        ...

    def add(self, gap: Gap, today: date) -> WeakSpot:
        """Insert a new weak spot for `gap` and return it with its assigned id."""
        ...

    def update(self, spot: WeakSpot) -> None:
        """Persist updated state for an existing weak spot."""
        ...

    def list_open(self) -> tuple[WeakSpot, ...]:
        """Return all open weak spots for summary rendering."""
        ...

    def list_due(
        self,
        today: date,
        track: Track | None = None,
        limit: int | None = None,
    ) -> tuple[WeakSpot, ...]:
        """Return open weak spots due on or before `today`, ordered by priority."""
        ...

    def counts(self) -> WeakSpotCounts:
        """Return total and per-track open/closed weak-spot counts."""
        ...


class ReportStore(Protocol):
    """Persistence interface for saved session reports and deduplication digests."""

    def find_by_digest(self, digest: str) -> str | None:
        """Return the previously saved report path if `digest` already exists."""
        ...

    def add(self, digest: str, path: str, report: Report, today: date) -> None:
        """Record a newly saved report and its digest."""
        ...

    def recent(
        self,
        track: Track | None = None,
        limit: int = 10,
    ) -> tuple[ReportSummary, ...]:
        """Return recent report summaries ordered newest first."""
        ...


class UnitOfWork(Protocol):
    """Transactional context manager coordinating weak-spot and report stores."""

    @property
    def weak_spots(self) -> WeakSpotRepository:
        """Repository for weak spots within the active transaction."""
        ...

    @property
    def reports(self) -> ReportStore:
        """Store for session reports within the active transaction."""
        ...

    def __enter__(self) -> Self:
        """Begin a transaction and return the unit of work."""
        ...

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc_val: BaseException | None,
        exc_tb: TracebackType | None,
    ) -> None:
        """Commit on normal exit or roll back when an exception occurred."""
        ...


class ReportWriter(Protocol):
    """Writes and cleans up rendered session report files."""

    def write(self, report: Report, today: date, digest: str) -> Path:
        """Render and atomically write a report file, returning its path."""
        ...

    def discard(self, path: Path) -> None:
        """Remove a written report file when a transaction rolls back."""
        ...


class WeakSpotWriter(Protocol):
    """Renders the human-readable open weak-spots Markdown view."""

    def write(self, spots: Sequence[WeakSpot]) -> None:
        """Atomically overwrite the weak-spots Markdown summary."""
        ...


class MaterialsReader(Protocol):
    """Inspects the user's materials directory for session briefs."""

    def has_profile(self) -> bool:
        """Return whether `materials/profile.md` exists."""
        ...

    def list_files(self) -> tuple[str, ...]:
        """Return sorted names of files inside `materials/`."""
        ...


@dataclass(frozen=True, slots=True, kw_only=True)
class Reply:
    """What the interviewer said, and the tokens the whole conversation has used."""

    text: str
    total_tokens: int


@dataclass(frozen=True, slots=True, kw_only=True)
class ModelOption:
    """A model the user's plan offers."""

    id: str
    label: str


@dataclass(frozen=True, slots=True, kw_only=True)
class UsageLimit:
    """How much of one plan limit is left. Models in the same group share it."""

    models: str
    window: str
    remaining_percent: int
    resets_at: str | None


class ModelAccount(Protocol):
    """Reports the models and limits of the user's plan."""

    def models(self) -> tuple[ModelOption, ...]:
        """List the models that can be selected."""
        ...

    def limits(self) -> tuple[UsageLimit, ...]:
        """Return what is left of each limit now."""
        ...


class Interviewer(Protocol):
    """Holds one interview conversation."""

    @property
    def model(self) -> str:
        """Id of the model in use."""
        ...

    def use_model(self, model: str) -> None:
        """Switch model and keep the conversation."""
        ...

    def ask(self, text: str) -> Reply:
        """Send what the user said and return the interviewer's reply."""
        ...

    def reset(self) -> None:
        """Start again with an empty conversation."""
        ...


class RepoLibrary(Protocol):
    """Provides private copies of repositories to interview on."""

    def fetch(self, source: str) -> Path:
        """Copy the repository at a link or folder and return the copy's path."""
        ...


class VoiceState(StrEnum):
    """What the local voice is doing."""

    OFF = "off"
    LOADING = "loading"
    READY = "ready"
    SPEAKING = "speaking"
    SLEEPING = "sleeping"
    FAILED = "failed"
    NOT_INSTALLED = "not_installed"


@dataclass(frozen=True)
class VoiceStatus:
    """The voice switch, its state and the memory it holds."""

    enabled: bool
    state: VoiceState
    memory_gb: float | None = None
    reason: str | None = None


class Speaker(Protocol):
    """A human-sounding voice on this computer."""

    def status(self) -> VoiceStatus:
        """Say whether the voice is on and what it is doing."""
        ...

    def set_enabled(self, enabled: bool) -> None:
        """Switch the voice on or off and remember it."""
        ...

    def wake(self) -> None:
        """Start loading if the voice is on and installed."""
        ...

    def sleep(self) -> None:
        """Free the voice's memory until it is needed again."""
        ...

    def speak(self, text: str, speaker: str, style: str, pace: str) -> Generator[bytes]:
        """Return speech as pieces of audio, as it is made."""
        ...

    def close(self) -> None:
        """Stop for good."""
        ...
