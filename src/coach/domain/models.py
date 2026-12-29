"""Immutable domain models and validation helpers for the interview coach."""

from dataclasses import dataclass
from datetime import date, datetime
from enum import StrEnum

from coach.domain.errors import ValidationError

MIN_RATING = 1
MAX_RATING = 5
MIN_DIMENSIONS = 3
MAX_DIMENSIONS = 6
REQUIRED_NEXT_DRILLS = 3
MAX_STORED_INT = 2**63 - 1


class Track(StrEnum):
    """Supported interview and practice tracks."""

    SDE = "sde"
    AI_ML = "ai-ml"
    BEHAVIORAL = "behavioral"
    GRE = "gre"
    ENGLISH = "english"
    CUSTOM = "custom"


class ErrorType(StrEnum):
    """Categories of mistakes recorded as weak spots."""

    CONCEPT_GAP = "concept-gap"
    MISSED_EDGE_CASE = "missed-edge-case"
    WEAK_TRADEOFF = "weak-tradeoff"
    LOGIC_ERROR = "logic-error"
    UNCLEAR_COMMUNICATION = "unclear-communication"


class Status(StrEnum):
    """Lifecycle status of a tracked weak spot."""

    OPEN = "open"
    CLOSED = "closed"


def normalize_key(text: str) -> str:
    """Fold case and collapse whitespace to match equivalent topics and names."""
    return " ".join(text.split()).casefold()


def _require_enum[E: StrEnum](value: object, enum_type: type[E], field: str) -> E:
    if not isinstance(value, enum_type):
        allowed = ", ".join(member.value for member in enum_type)
        raise ValidationError(field, f"must be one of: {allowed}")
    return value


def _optional_text(value: object, field: str) -> str:
    if not isinstance(value, str):
        raise ValidationError(field, "must be a string")
    if any("\ud800" <= char <= "\udfff" for char in value):
        raise ValidationError(field, "must be valid Unicode text")
    return value.strip()


def _require_text(value: object, field: str) -> str:
    trimmed = _optional_text(value, field)
    if not trimmed:
        raise ValidationError(field, "must not be blank")
    return trimmed


def _require_int(
    value: object,
    field: str,
    *,
    min_value: int | None = None,
    max_value: int | None = None,
) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValidationError(field, "must be an integer")
    if min_value is not None and max_value is not None:
        if not min_value <= value <= max_value:
            raise ValidationError(field, f"must be between {min_value} and {max_value}")
    elif min_value is not None and value < min_value:
        raise ValidationError(field, f"must be at least {min_value}")
    elif max_value is not None and value > max_value:
        raise ValidationError(field, f"must be at most {max_value}")
    return value


def _require_bool(value: object, field: str) -> bool:
    if not isinstance(value, bool):
        raise ValidationError(field, "must be a boolean")
    return value


def _require_date(value: object, field: str) -> date:
    if isinstance(value, datetime) or not isinstance(value, date):
        raise ValidationError(field, "must be a date")
    return value


def _require_text_tuple(
    value: object,
    field: str,
    *,
    min_len: int = 0,
    exact_len: int | None = None,
) -> tuple[str, ...]:
    if not isinstance(value, tuple):
        raise ValidationError(field, "must be a tuple")
    items = tuple(_require_text(item, f"{field}[{idx}]") for idx, item in enumerate(value))
    if exact_len is not None and len(items) != exact_len:
        raise ValidationError(field, f"must contain exactly {exact_len} items")
    if len(items) < min_len:
        raise ValidationError(field, f"must contain at least {min_len} items")
    return items


def _require_typed_tuple[T](
    value: object,
    item_type: type[T],
    field: str,
    *,
    min_len: int = 0,
    max_len: int | None = None,
) -> tuple[T, ...]:
    if not isinstance(value, tuple):
        raise ValidationError(field, "must be a tuple")
    for idx, item in enumerate(value):
        if not isinstance(item, item_type):
            raise ValidationError(f"{field}[{idx}]", f"must be a {item_type.__name__}")
    if len(value) < min_len:
        raise ValidationError(field, f"must contain at least {min_len} items")
    if max_len is not None and len(value) > max_len:
        raise ValidationError(field, f"must contain at most {max_len} items")
    return value


@dataclass(frozen=True, slots=True, kw_only=True)
class Gap:
    """A mistake observed during an interview or practice turn."""

    track: Track
    topic: str
    subtopic: str = ""
    error_type: ErrorType
    severity: int
    detail: str

    def __post_init__(self) -> None:
        """Validate and trim gap fields."""
        _require_enum(self.track, Track, "track")
        object.__setattr__(self, "topic", _require_text(self.topic, "topic"))
        object.__setattr__(self, "subtopic", _optional_text(self.subtopic, "subtopic"))
        _require_enum(self.error_type, ErrorType, "error_type")
        _require_int(self.severity, "severity", min_value=MIN_RATING, max_value=MAX_RATING)
        object.__setattr__(self, "detail", _require_text(self.detail, "detail"))


@dataclass(frozen=True, slots=True, kw_only=True)
class WeakSpot:
    """A tracked recurring mistake scheduled for spaced-repetition review."""

    id: int
    track: Track
    topic: str
    subtopic: str = ""
    error_type: ErrorType
    severity: int
    detail: str
    occurrences: int
    streak: int
    status: Status
    next_review: date | None
    created_on: date
    updated_on: date

    def __post_init__(self) -> None:
        """Validate weak-spot invariants and trim display text."""
        _require_int(self.id, "id", min_value=1)
        _require_enum(self.track, Track, "track")
        object.__setattr__(self, "topic", _require_text(self.topic, "topic"))
        object.__setattr__(self, "subtopic", _optional_text(self.subtopic, "subtopic"))
        _require_enum(self.error_type, ErrorType, "error_type")
        _require_int(self.severity, "severity", min_value=MIN_RATING, max_value=MAX_RATING)
        object.__setattr__(self, "detail", _require_text(self.detail, "detail"))
        _require_int(self.occurrences, "occurrences", min_value=1)
        _require_int(self.streak, "streak", min_value=0)
        _require_enum(self.status, Status, "status")
        self._validate_schedule_dates()

    def _validate_schedule_dates(self) -> None:
        if self.status is Status.CLOSED:
            if self.next_review is not None:
                raise ValidationError("next_review", "must be None when status is closed")
        elif self.next_review is None:
            raise ValidationError("next_review", "must be a date when status is open")
        else:
            _require_date(self.next_review, "next_review")
        _require_date(self.created_on, "created_on")
        _require_date(self.updated_on, "updated_on")
        if self.updated_on < self.created_on:
            raise ValidationError("updated_on", "must not be before created_on")


@dataclass(frozen=True, slots=True, kw_only=True)
class Review:
    """Outcome of testing an existing weak spot in a session or drill."""

    weak_spot_id: int
    passed: bool

    def __post_init__(self) -> None:
        """Validate review identifier and pass/fail flag."""
        _require_int(self.weak_spot_id, "weak_spot_id", min_value=1, max_value=MAX_STORED_INT)
        _require_bool(self.passed, "passed")


@dataclass(frozen=True, slots=True, kw_only=True)
class QuestionResult:
    """Detailed evaluation of a single interview question."""

    question: str
    answer_summary: str
    worked: tuple[str, ...]
    missed: tuple[str, ...]
    model_answer: str
    score: int
    confidence: int | None = None

    def __post_init__(self) -> None:
        """Validate question scores, confidence, and feedback text."""
        object.__setattr__(self, "question", _require_text(self.question, "question"))
        object.__setattr__(
            self, "answer_summary", _require_text(self.answer_summary, "answer_summary")
        )
        object.__setattr__(self, "worked", _require_text_tuple(self.worked, "worked"))
        object.__setattr__(self, "missed", _require_text_tuple(self.missed, "missed"))
        object.__setattr__(self, "model_answer", _require_text(self.model_answer, "model_answer"))
        _require_int(self.score, "score", min_value=MIN_RATING, max_value=MAX_RATING)
        if self.confidence is not None:
            _require_int(self.confidence, "confidence", min_value=MIN_RATING, max_value=MAX_RATING)


@dataclass(frozen=True, slots=True, kw_only=True)
class DimensionScore:
    """Score for one rubric dimension paired with concrete evidence."""

    name: str
    score: int
    evidence: str

    def __post_init__(self) -> None:
        """Validate dimension name, score range, and required evidence."""
        object.__setattr__(self, "name", _require_text(self.name, "name"))
        _require_int(self.score, "score", min_value=MIN_RATING, max_value=MAX_RATING)
        object.__setattr__(self, "evidence", _require_text(self.evidence, "evidence"))


@dataclass(frozen=True, slots=True, kw_only=True)
class ReportSummary:
    """Compact summary of a saved session used to plan future sessions."""

    track: Track
    topic: str
    level: int
    overall_score: int
    questions: tuple[str, ...]
    created_on: date

    def __post_init__(self) -> None:
        """Validate summary fields and question list."""
        _require_enum(self.track, Track, "track")
        object.__setattr__(self, "topic", _require_text(self.topic, "topic"))
        _require_int(self.level, "level", min_value=MIN_RATING, max_value=MAX_RATING)
        _require_int(
            self.overall_score, "overall_score", min_value=MIN_RATING, max_value=MAX_RATING
        )
        object.__setattr__(
            self, "questions", _require_text_tuple(self.questions, "questions", min_len=1)
        )
        _require_date(self.created_on, "created_on")


@dataclass(frozen=True, slots=True, kw_only=True)
class Phrasing:
    """Comparison between what the candidate said and a stronger alternative."""

    said: str
    stronger: str

    def __post_init__(self) -> None:
        """Validate and trim phrasing strings."""
        object.__setattr__(self, "said", _require_text(self.said, "said"))
        object.__setattr__(self, "stronger", _require_text(self.stronger, "stronger"))


@dataclass(frozen=True, slots=True, kw_only=True)
class Report:
    """Complete debrief payload produced at the end of a session."""

    track: Track
    topic: str
    level: int
    verdict: str
    overall_score: int
    dimensions: tuple[DimensionScore, ...]
    summary: str
    questions: tuple[QuestionResult, ...]
    phrasing: tuple[Phrasing, ...] = ()
    study_notes: tuple[str, ...] = ()
    next_drills: tuple[str, ...]
    gaps: tuple[Gap, ...] = ()
    reviews: tuple[Review, ...] = ()

    def __post_init__(self) -> None:
        """Validate full report structure, scoring bounds, and uniqueness."""
        _require_enum(self.track, Track, "track")
        object.__setattr__(self, "topic", _require_text(self.topic, "topic"))
        _require_int(self.level, "level", min_value=MIN_RATING, max_value=MAX_RATING)
        object.__setattr__(self, "verdict", _require_text(self.verdict, "verdict"))
        _require_int(
            self.overall_score, "overall_score", min_value=MIN_RATING, max_value=MAX_RATING
        )
        self._validate_dimensions()
        object.__setattr__(self, "summary", _require_text(self.summary, "summary"))
        _require_typed_tuple(self.questions, QuestionResult, "questions", min_len=1)
        _require_typed_tuple(self.phrasing, Phrasing, "phrasing")
        object.__setattr__(
            self, "study_notes", _require_text_tuple(self.study_notes, "study_notes")
        )
        object.__setattr__(
            self,
            "next_drills",
            _require_text_tuple(self.next_drills, "next_drills", exact_len=REQUIRED_NEXT_DRILLS),
        )
        _require_typed_tuple(self.gaps, Gap, "gaps")
        self._validate_reviews()

    def _validate_dimensions(self) -> None:
        dims = _require_typed_tuple(
            self.dimensions,
            DimensionScore,
            "dimensions",
            min_len=MIN_DIMENSIONS,
            max_len=MAX_DIMENSIONS,
        )
        seen_names: set[str] = set()
        for idx, dim in enumerate(dims):
            key = normalize_key(dim.name)
            if key in seen_names:
                raise ValidationError(f"dimensions[{idx}].name", "must be unique")
            seen_names.add(key)

    def _validate_reviews(self) -> None:
        revs = _require_typed_tuple(self.reviews, Review, "reviews")
        seen_ids: set[int] = set()
        for idx, rev in enumerate(revs):
            if rev.weak_spot_id in seen_ids:
                raise ValidationError(
                    f"reviews[{idx}].weak_spot_id",
                    "duplicate review for the same weak spot",
                )
            seen_ids.add(rev.weak_spot_id)


@dataclass(frozen=True, slots=True, kw_only=True)
class TrackCounts:
    """Open and closed weak-spot counts for one track."""

    track: Track
    open: int = 0
    closed: int = 0


@dataclass(frozen=True, slots=True, kw_only=True)
class WeakSpotCounts:
    """Total and per-track weak-spot counts."""

    open: int
    closed: int
    by_track: tuple[TrackCounts, ...]
