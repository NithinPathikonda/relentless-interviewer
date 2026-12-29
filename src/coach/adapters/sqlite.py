"""SQLite persistence adapter implementing WeakSpotRepository, ReportStore, and UnitOfWork."""

import json
import sqlite3
from datetime import date
from pathlib import Path
from types import TracebackType
from typing import Self

from coach.domain.errors import StorageError
from coach.domain.models import (
    ErrorType,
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

SCHEMA_VERSION = 1
BUSY_TIMEOUT_MS = 5000

_SCHEMA_STATEMENTS = (
    """
    CREATE TABLE IF NOT EXISTS weak_spots (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        track TEXT NOT NULL CHECK (
            track IN ('sde', 'ai-ml', 'behavioral', 'gre', 'english', 'custom')
        ),
        topic TEXT NOT NULL CHECK (length(trim(topic)) > 0),
        topic_key TEXT NOT NULL CHECK (length(topic_key) > 0),
        subtopic TEXT NOT NULL DEFAULT '',
        subtopic_key TEXT NOT NULL DEFAULT '',
        error_type TEXT NOT NULL CHECK (
            error_type IN (
                'concept-gap',
                'missed-edge-case',
                'weak-tradeoff',
                'logic-error',
                'unclear-communication'
            )
        ),
        severity INTEGER NOT NULL CHECK (severity BETWEEN 1 AND 5),
        detail TEXT NOT NULL CHECK (length(trim(detail)) > 0),
        occurrences INTEGER NOT NULL CHECK (occurrences >= 1),
        streak INTEGER NOT NULL CHECK (streak >= 0),
        status TEXT NOT NULL CHECK (status IN ('open', 'closed')),
        next_review TEXT CHECK (
            (status = 'open' AND next_review IS NOT NULL)
            OR (status = 'closed' AND next_review IS NULL)
        ),
        created_on TEXT NOT NULL,
        updated_on TEXT NOT NULL CHECK (updated_on >= created_on),
        UNIQUE(track, topic_key, subtopic_key)
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS reports (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        digest TEXT NOT NULL UNIQUE CHECK (length(digest) > 0),
        path TEXT NOT NULL CHECK (length(trim(path)) > 0),
        track TEXT NOT NULL CHECK (
            track IN ('sde', 'ai-ml', 'behavioral', 'gre', 'english', 'custom')
        ),
        topic TEXT NOT NULL CHECK (length(trim(topic)) > 0),
        level INTEGER NOT NULL CHECK (level BETWEEN 1 AND 5),
        overall_score INTEGER NOT NULL CHECK (overall_score BETWEEN 1 AND 5),
        questions TEXT NOT NULL,
        created_on TEXT NOT NULL
    )
    """,
    """
    CREATE INDEX IF NOT EXISTS idx_weak_spots_status_next_review
        ON weak_spots(status, next_review)
    """,
    """
    CREATE INDEX IF NOT EXISTS idx_reports_track_created_on
        ON reports(track, created_on)
    """,
)


def _row_to_weak_spot(row: sqlite3.Row) -> WeakSpot:
    next_review_raw = row["next_review"]
    return WeakSpot(
        id=int(row["id"]),
        track=Track(row["track"]),
        topic=str(row["topic"]),
        subtopic=str(row["subtopic"]),
        error_type=ErrorType(row["error_type"]),
        severity=int(row["severity"]),
        detail=str(row["detail"]),
        occurrences=int(row["occurrences"]),
        streak=int(row["streak"]),
        status=Status(row["status"]),
        next_review=date.fromisoformat(next_review_raw) if next_review_raw is not None else None,
        created_on=date.fromisoformat(row["created_on"]),
        updated_on=date.fromisoformat(row["updated_on"]),
    )


def _row_to_report_summary(row: sqlite3.Row) -> ReportSummary:
    raw_questions = json.loads(row["questions"])
    if not isinstance(raw_questions, list):
        raise StorageError("Stored report questions payload is not a JSON list")
    return ReportSummary(
        track=Track(row["track"]),
        topic=str(row["topic"]),
        level=int(row["level"]),
        overall_score=int(row["overall_score"]),
        questions=tuple(str(item) for item in raw_questions),
        created_on=date.fromisoformat(row["created_on"]),
    )


class SQLiteWeakSpotRepository:
    """SQLite-backed WeakSpotRepository operating on a shared connection."""

    def __init__(self, conn: sqlite3.Connection) -> None:
        """Bind repository operations to an open SQLite connection."""
        self._conn = conn

    def get(self, weak_spot_id: int) -> WeakSpot | None:
        """Fetch one weak spot by id, or return None."""
        try:
            row = self._conn.execute(
                """
                SELECT id, track, topic, subtopic, error_type, severity, detail,
                       occurrences, streak, status, next_review, created_on, updated_on
                FROM weak_spots
                WHERE id = ?
                """,
                (weak_spot_id,),
            ).fetchone()
        except sqlite3.Error as exc:
            raise StorageError(f"Failed to fetch weak spot {weak_spot_id}: {exc}") from exc
        return _row_to_weak_spot(row) if row is not None else None

    def find(self, track: Track, topic: str, subtopic: str) -> WeakSpot | None:
        """Find a weak spot matching track and normalized topic/subtopic keys."""
        try:
            row = self._conn.execute(
                """
                SELECT id, track, topic, subtopic, error_type, severity, detail,
                       occurrences, streak, status, next_review, created_on, updated_on
                FROM weak_spots
                WHERE track = ? AND topic_key = ? AND subtopic_key = ?
                """,
                (track.value, normalize_key(topic), normalize_key(subtopic)),
            ).fetchone()
        except sqlite3.Error as exc:
            raise StorageError(f"Failed to query weak spot: {exc}") from exc
        return _row_to_weak_spot(row) if row is not None else None

    def add(self, gap: Gap, today: date) -> WeakSpot:
        """Insert a new weak spot scheduled by `open_new` and return it with its id."""
        initial = open_new(gap, 1, today)
        if initial.next_review is None:
            raise StorageError("Newly opened weak spot must have a next_review date")
        try:
            cursor = self._conn.execute(
                """
                INSERT INTO weak_spots (
                    track, topic, topic_key, subtopic, subtopic_key,
                    error_type, severity, detail, occurrences, streak,
                    status, next_review, created_on, updated_on
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    initial.track.value,
                    initial.topic,
                    normalize_key(initial.topic),
                    initial.subtopic,
                    normalize_key(initial.subtopic),
                    initial.error_type.value,
                    initial.severity,
                    initial.detail,
                    initial.occurrences,
                    initial.streak,
                    initial.status.value,
                    initial.next_review.isoformat(),
                    initial.created_on.isoformat(),
                    initial.updated_on.isoformat(),
                ),
            )
        except sqlite3.Error as exc:
            raise StorageError(f"Failed to insert weak spot: {exc}") from exc

        new_id = cursor.lastrowid
        if new_id is None:
            raise StorageError("SQLite did not return a row id for inserted weak spot")
        return open_new(gap, int(new_id), today)

    def update(self, spot: WeakSpot) -> None:
        """Persist updated fields for an existing weak spot."""
        try:
            cursor = self._conn.execute(
                """
                UPDATE weak_spots
                SET error_type = ?,
                    severity = ?,
                    detail = ?,
                    occurrences = ?,
                    streak = ?,
                    status = ?,
                    next_review = ?,
                    updated_on = ?
                WHERE id = ?
                """,
                (
                    spot.error_type.value,
                    spot.severity,
                    spot.detail,
                    spot.occurrences,
                    spot.streak,
                    spot.status.value,
                    spot.next_review.isoformat() if spot.next_review is not None else None,
                    spot.updated_on.isoformat(),
                    spot.id,
                ),
            )
        except sqlite3.Error as exc:
            raise StorageError(f"Failed to update weak spot {spot.id}: {exc}") from exc
        if cursor.rowcount == 0:
            raise StorageError(f"Weak spot {spot.id} does not exist")

    def list_open(self) -> tuple[WeakSpot, ...]:
        """Return all open weak spots ordered by severity, next review date, and id."""
        try:
            rows = self._conn.execute(
                """
                SELECT id, track, topic, subtopic, error_type, severity, detail,
                       occurrences, streak, status, next_review, created_on, updated_on
                FROM weak_spots
                WHERE status = 'open'
                ORDER BY severity DESC, next_review ASC, id ASC
                """
            ).fetchall()
        except sqlite3.Error as exc:
            raise StorageError(f"Failed to list open weak spots: {exc}") from exc
        return tuple(_row_to_weak_spot(row) for row in rows)

    def list_due(
        self,
        today: date,
        track: Track | None = None,
        limit: int | None = None,
    ) -> tuple[WeakSpot, ...]:
        """Return open weak spots due on or before `today` using the status/date index."""
        select_cols = (
            "SELECT id, track, topic, subtopic, error_type, severity, detail, "
            "occurrences, streak, status, next_review, created_on, updated_on "
            "FROM weak_spots "
        )
        order_by = " ORDER BY severity DESC, next_review ASC, id ASC"
        if track is not None:
            sql = (
                select_cols + "WHERE status = 'open' AND next_review <= ? AND track = ?" + order_by
            )
            params: list[object] = [today.isoformat(), track.value]
        else:
            sql = select_cols + "WHERE status = 'open' AND next_review <= ?" + order_by
            params = [today.isoformat()]

        if limit is not None:
            sql += " LIMIT ?"
            params.append(limit)

        try:
            rows = self._conn.execute(sql, params).fetchall()
        except sqlite3.Error as exc:
            raise StorageError(f"Failed to list due weak spots: {exc}") from exc
        return tuple(_row_to_weak_spot(row) for row in rows)

    def counts(self) -> WeakSpotCounts:
        """Compute total and per-track open/closed counts in a single grouped query."""
        try:
            rows = self._conn.execute(
                """
                SELECT track, status, COUNT(*) AS cnt
                FROM weak_spots
                GROUP BY track, status
                """
            ).fetchall()
        except sqlite3.Error as exc:
            raise StorageError(f"Failed to count weak spots: {exc}") from exc

        open_total = 0
        closed_total = 0
        per_track: dict[Track, list[int]] = {}
        for row in rows:
            track = Track(row["track"])
            status = Status(row["status"])
            count = int(row["cnt"])
            bucket = per_track.setdefault(track, [0, 0])
            if status is Status.OPEN:
                open_total += count
                bucket[0] += count
            else:
                closed_total += count
                bucket[1] += count

        by_track = tuple(
            TrackCounts(track=track, open=per_track[track][0], closed=per_track[track][1])
            for track in Track
            if track in per_track
        )
        return WeakSpotCounts(open=open_total, closed=closed_total, by_track=by_track)


class SQLiteReportStore:
    """SQLite-backed ReportStore operating on a shared connection."""

    def __init__(self, conn: sqlite3.Connection) -> None:
        """Bind report persistence operations to an open SQLite connection."""
        self._conn = conn

    def find_by_digest(self, digest: str) -> str | None:
        """Return the stored report path for `digest`, if already saved."""
        try:
            row = self._conn.execute(
                "SELECT path FROM reports WHERE digest = ?",
                (digest,),
            ).fetchone()
        except sqlite3.Error as exc:
            raise StorageError(f"Failed to look up report digest: {exc}") from exc
        return str(row["path"]) if row is not None else None

    def add(self, digest: str, path: str, report: Report, today: date) -> None:
        """Store a report summary and deduplication digest."""
        questions_json = json.dumps(
            [item.question for item in report.questions],
            ensure_ascii=False,
        )
        try:
            self._conn.execute(
                """
                INSERT INTO reports (
                    digest, path, track, topic, level, overall_score, questions, created_on
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    digest,
                    path,
                    report.track.value,
                    report.topic,
                    report.level,
                    report.overall_score,
                    questions_json,
                    today.isoformat(),
                ),
            )
        except sqlite3.Error as exc:
            raise StorageError(f"Failed to store report record: {exc}") from exc

    def recent(
        self,
        track: Track | None = None,
        limit: int = 10,
    ) -> tuple[ReportSummary, ...]:
        """Return recent report summaries ordered newest first."""
        if track is not None:
            sql = (
                "SELECT track, topic, level, overall_score, questions, created_on "
                "FROM reports "
                "WHERE track = ? "
                "ORDER BY created_on DESC, id DESC "
                "LIMIT ?"
            )
            params: tuple[object, ...] = (track.value, limit)
        else:
            sql = (
                "SELECT track, topic, level, overall_score, questions, created_on "
                "FROM reports "
                "ORDER BY created_on DESC, id DESC "
                "LIMIT ?"
            )
            params = (limit,)

        try:
            rows = self._conn.execute(sql, params).fetchall()
        except sqlite3.Error as exc:
            raise StorageError(f"Failed to query recent reports: {exc}") from exc
        return tuple(_row_to_report_summary(row) for row in rows)


class SQLiteUnitOfWork:
    """Single-connection SQLite UnitOfWork with explicit transaction boundaries."""

    def __init__(self, db_path: Path) -> None:
        """Open and validate the SQLite database without ever replacing damaged files."""
        self._db_path = Path(db_path)
        self._conn = self._open_connection()
        self._weak_spots = SQLiteWeakSpotRepository(self._conn)
        self._reports = SQLiteReportStore(self._conn)
        self._in_tx = False

    def _open_connection(self) -> sqlite3.Connection:
        try:
            self._db_path.parent.mkdir(parents=True, exist_ok=True)
        except OSError as exc:
            raise StorageError(f"Cannot prepare database directory: {exc}") from exc

        conn: sqlite3.Connection | None = None
        try:
            conn = sqlite3.connect(self._db_path, isolation_level=None)
            conn.row_factory = sqlite3.Row
            conn.execute("PRAGMA foreign_keys = ON")
            conn.execute(f"PRAGMA busy_timeout = {BUSY_TIMEOUT_MS}")
            self._ensure_schema(conn)
        except StorageError:
            if conn is not None:
                conn.close()
            raise
        except sqlite3.Error as exc:
            if conn is not None:
                conn.close()
            raise StorageError(f"Database error opening {self._db_path}: {exc}") from exc
        return conn

    def _ensure_schema(self, conn: sqlite3.Connection) -> None:
        row = conn.execute("PRAGMA user_version").fetchone()
        version = int(row[0]) if row is not None else 0
        if version > SCHEMA_VERSION:
            raise StorageError(
                f"Database schema version {version} is newer than supported version "
                f"{SCHEMA_VERSION}"
            )
        if version == 0:
            conn.execute("BEGIN IMMEDIATE")
            try:
                for stmt in _SCHEMA_STATEMENTS:
                    conn.execute(stmt)
                conn.execute(f"PRAGMA user_version = {SCHEMA_VERSION}")
            except sqlite3.Error:
                conn.execute("ROLLBACK")
                raise
            else:
                conn.execute("COMMIT")

    @property
    def connection(self) -> sqlite3.Connection:
        """Expose the underlying connection for diagnostics such as EXPLAIN QUERY PLAN."""
        return self._conn

    @property
    def weak_spots(self) -> SQLiteWeakSpotRepository:
        """Weak-spot repository bound to this unit of work."""
        return self._weak_spots

    @property
    def reports(self) -> SQLiteReportStore:
        """Report store bound to this unit of work."""
        return self._reports

    def close(self) -> None:
        """Close the underlying SQLite connection."""
        self._conn.close()

    def __enter__(self) -> Self:
        """Begin a transaction, taking the write lock now so concurrent commands wait."""
        try:
            self._conn.execute("BEGIN IMMEDIATE")
        except sqlite3.Error as exc:
            raise StorageError(f"Failed to start transaction: {exc}") from exc
        self._in_tx = True
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc_val: BaseException | None,
        exc_tb: TracebackType | None,
    ) -> None:
        """Commit on normal completion or roll back on any exception."""
        if not self._in_tx:
            return
        self._in_tx = False
        try:
            if exc_type is not None:
                self._conn.execute("ROLLBACK")
            else:
                self._conn.execute("COMMIT")
        except sqlite3.Error as exc:
            if exc_type is None:
                raise StorageError(f"Failed to commit transaction: {exc}") from exc
