"""Atomic Markdown writers for session reports and the open weak-spots view."""

import contextlib
import re
import tempfile
import unicodedata
from collections.abc import Sequence
from datetime import date
from pathlib import Path

from coach.domain.errors import StorageError
from coach.domain.models import Report, WeakSpot

MAX_SLUG_LENGTH = 50
FALLBACK_SLUG = "session"
DIGEST_PREFIX_LENGTH = 8

_NON_ALNUM_RUN = re.compile(r"[^a-z0-9]+")


def slugify(text: str) -> str:
    """Build a safe ASCII filename slug of at most 50 characters."""
    ascii_text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode("ascii")
    slug = _NON_ALNUM_RUN.sub("-", ascii_text.lower()).strip("-")
    if len(slug) > MAX_SLUG_LENGTH:
        slug = slug[:MAX_SLUG_LENGTH].rstrip("-")
    return slug or FALLBACK_SLUG


def escape_table_cell(text: str) -> str:
    """Escape pipes and newlines so arbitrary text stays inside one Markdown table cell."""
    escaped = text.replace("|", r"\|")
    escaped = escaped.replace("\r\n", "<br>").replace("\r", "<br>").replace("\n", "<br>")
    return escaped.strip()


def _atomic_write(target: Path, content: str) -> None:
    try:
        target.parent.mkdir(parents=True, exist_ok=True)
    except OSError as exc:
        raise StorageError(f"Could not create directory {target.parent}: {exc}") from exc

    tmp_path: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            dir=target.parent,
            prefix=f".{target.name}.",
            suffix=".tmp",
            delete=False,
        ) as handle:
            tmp_path = Path(handle.name)
            handle.write(content)
            handle.flush()
        tmp_path.replace(target)
    except OSError as exc:
        if tmp_path is not None:
            with contextlib.suppress(OSError):
                tmp_path.unlink(missing_ok=True)
        raise StorageError(f"Could not write {target}: {exc}") from exc


def _render_questions(report: Report) -> list[str]:
    lines: list[str] = ["", "## Questions", ""]
    for idx, q in enumerate(report.questions, start=1):
        conf = f" | Confidence: {q.confidence}/5" if q.confidence is not None else ""
        lines.extend(
            [
                f"### {idx}. {q.question}",
                "",
                f"**Score:** {q.score}/5{conf}",
                "",
                f"**Answer summary:** {q.answer_summary}",
                "",
            ]
        )
        if q.worked:
            lines.append("**What worked:**")
            lines.extend(f"- {item}" for item in q.worked)
            lines.append("")
        if q.missed:
            lines.append("**What was missed:**")
            lines.extend(f"- {item}" for item in q.missed)
            lines.append("")
        lines.extend([f"**Model answer:** {q.model_answer}", ""])
    return lines


def _render_gaps_and_reviews(report: Report) -> list[str]:
    lines: list[str] = []
    if report.gaps:
        lines.extend(
            [
                "## Weak Spots Logged",
                "",
                "| Track | Topic | Subtopic | Type | Severity | Detail |",
                "| --- | --- | --- | --- | --- | --- |",
            ]
        )
        for gap in report.gaps:
            lines.append(
                f"| {gap.track.value} | {escape_table_cell(gap.topic)} | "
                f"{escape_table_cell(gap.subtopic)} | {gap.error_type.value} | "
                f"{gap.severity}/5 | {escape_table_cell(gap.detail)} |"
            )
        lines.append("")

    if report.reviews:
        lines.extend(
            [
                "## Weak Spot Reviews",
                "",
                "| Weak Spot ID | Result |",
                "| --- | --- |",
            ]
        )
        for rev in report.reviews:
            result = "Pass" if rev.passed else "Fail"
            lines.append(f"| {rev.weak_spot_id} | {result} |")
        lines.append("")
    return lines


def render_report_markdown(report: Report, today: date) -> str:
    """Render a full session report into readable GitHub-flavored Markdown."""
    lines: list[str] = [
        f"# {report.topic}",
        "",
        f"- **Date:** {today.isoformat()}",
        f"- **Track:** {report.track.value}",
        f"- **Level:** {report.level}/5",
        f"- **Verdict:** {report.verdict}",
        f"- **Overall Score:** {report.overall_score}/5",
        "",
        "## Summary",
        "",
        report.summary,
        "",
        "## Dimension Scores",
        "",
        "| Dimension | Score | Evidence |",
        "| --- | --- | --- |",
    ]
    for dim in report.dimensions:
        lines.append(
            f"| {escape_table_cell(dim.name)} | {dim.score}/5 | {escape_table_cell(dim.evidence)} |"
        )

    lines.extend(_render_questions(report))

    if report.phrasing:
        lines.extend(
            [
                "## Stronger Phrasing",
                "",
                "| What you said | Stronger phrasing |",
                "| --- | --- |",
            ]
        )
        for item in report.phrasing:
            lines.append(f"| {escape_table_cell(item.said)} | {escape_table_cell(item.stronger)} |")
        lines.append("")

    if report.study_notes:
        lines.extend(["## Study Notes", ""])
        lines.extend(f"- {note}" for note in report.study_notes)
        lines.append("")

    lines.extend(["## Next Drills", ""])
    lines.extend(f"{idx}. {drill}" for idx, drill in enumerate(report.next_drills, start=1))
    lines.append("")
    lines.extend(_render_gaps_and_reviews(report))
    return "\n".join(lines)


def render_weak_spots_markdown(spots: Sequence[WeakSpot]) -> str:
    """Render the open weak spots table for human review."""
    lines: list[str] = [
        "# Open Weak Spots",
        "",
        "_Generated from `data/coach.db`. Do not edit by hand._",
        "",
    ]
    if not spots:
        lines.append("No open weak spots.")
        lines.append("")
        return "\n".join(lines)

    lines.extend(
        [
            "| ID | Track | Topic | Subtopic | Type | Severity | Occurrences | Streak "
            "| Next Review | Detail |",
            "| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |",
        ]
    )
    for spot in spots:
        next_due = spot.next_review.isoformat() if spot.next_review is not None else "-"
        lines.append(
            f"| {spot.id} | {spot.track.value} | {escape_table_cell(spot.topic)} | "
            f"{escape_table_cell(spot.subtopic)} | {spot.error_type.value} | "
            f"{spot.severity}/5 | {spot.occurrences} | {spot.streak} | {next_due} | "
            f"{escape_table_cell(spot.detail)} |"
        )
    lines.append("")
    return "\n".join(lines)


class MarkdownReportWriter:
    """Writes session reports atomically under a fixed reports directory."""

    def __init__(self, reports_dir: Path) -> None:
        """Configure the directory where report Markdown files are written."""
        self._reports_dir = Path(reports_dir)

    def write(self, report: Report, today: date, digest: str) -> Path:
        """Render and atomically write a report, preventing path traversal."""
        slug = slugify(report.topic)
        short_digest = digest[:DIGEST_PREFIX_LENGTH]
        filename = f"{today.isoformat()}_{report.track.value}_{slug}_{short_digest}.md"
        base_dir = self._reports_dir.resolve()
        target = (base_dir / filename).resolve()
        if target.parent != base_dir:
            raise StorageError(f"Refusing to write report outside {base_dir}")

        _atomic_write(target, render_report_markdown(report, today))
        return target

    def discard(self, path: Path) -> None:
        """Remove a report file when a transaction rolls back."""
        try:
            Path(path).unlink(missing_ok=True)
        except OSError:
            return


class MarkdownWeakSpotWriter:
    """Atomically rewrites the human-readable open weak-spots Markdown file."""

    def __init__(self, output_path: Path) -> None:
        """Configure the target path for `data/weak_spots.md`."""
        self._output_path = Path(output_path)

    def write(self, spots: Sequence[WeakSpot]) -> None:
        """Overwrite the weak-spots Markdown summary atomically."""
        _atomic_write(self._output_path, render_weak_spots_markdown(spots))
