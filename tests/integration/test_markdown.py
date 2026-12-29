"""Integration tests for Markdown report and weak-spot writers."""

from datetime import date
from pathlib import Path

from coach.adapters.markdown import (
    MarkdownReportWriter,
    MarkdownWeakSpotWriter,
    escape_table_cell,
    slugify,
)
from coach.domain.models import (
    DimensionScore,
    ErrorType,
    Gap,
    Phrasing,
    QuestionResult,
    Report,
    Review,
    Track,
)
from coach.domain.scheduler import open_new


def _sample_report(topic: str = "Graphs & Trees") -> Report:
    return Report(
        track=Track.SDE,
        topic=topic,
        level=3,
        verdict="Hire",
        overall_score=4,
        dimensions=(
            DimensionScore(
                name="Correctness | Edge Cases",
                score=4,
                evidence="Handled empty input\nMissed cycle",
            ),
            DimensionScore(name="Complexity", score=4, evidence="Stated O(V + E)"),
            DimensionScore(name="Communication", score=4, evidence="Clear structure"),
        ),
        summary="Solid session overall.",
        questions=(
            QuestionResult(
                question="Detect cycle in directed graph",
                answer_summary="Used DFS with recursion stack.",
                worked=("Correct complexity",),
                missed=("Disconnected graph check",),
                model_answer="Iterate over all nodes.",
                score=4,
                confidence=4,
            ),
        ),
        phrasing=(
            Phrasing(
                said="It is kinda O(n) | maybe",
                stronger="It runs in O(V + E)\nacross all components",
            ),
        ),
        study_notes=("Review Tarjan's algorithm",),
        next_drills=("Course schedule", "Topological sort", "Alien dictionary"),
        gaps=(
            Gap(
                track=Track.SDE,
                topic="Graphs | Cycles",
                subtopic="Line 1\nLine 2",
                error_type=ErrorType.MISSED_EDGE_CASE,
                severity=4,
                detail="Forgot | pipe\nand newline",
            ),
        ),
        reviews=(Review(weak_spot_id=1, passed=True),),
    )


def test_slugify_handles_path_traversal_long_text_and_unicode() -> None:
    assert slugify("../../x") == "x"
    assert slugify("../../..") == "session"
    assert slugify("   ") == "session"
    assert slugify("Café & Crème") == "cafe-creme"
    long_slug = slugify("a" * 80)
    assert len(long_slug) == 50


def test_report_writer_blocks_traversal_escapes_tables_and_discards(tmp_path: Path) -> None:
    reports_dir = tmp_path / "reports"
    writer = MarkdownReportWriter(reports_dir)
    digest = "abcdef1234567890" * 4

    path = writer.write(_sample_report(topic="../../x"), date(2026, 6, 15), digest)
    assert path.parent == reports_dir.resolve()
    assert path.name == "2026-06-15_sde_x_abcdef12.md"
    assert path.is_file()

    # No leftover temporary files
    assert list(reports_dir.iterdir()) == [path]

    text = path.read_text(encoding="utf-8")
    assert r"Correctness \| Edge Cases" in text
    assert "Handled empty input<br>Missed cycle" in text
    assert r"It is kinda O(n) \| maybe" in text
    assert r"Forgot \| pipe<br>and newline" in text

    writer.discard(path)
    assert not path.exists()


def test_weak_spot_writer_renders_empty_and_escaped_table(tmp_path: Path) -> None:
    md_path = tmp_path / "data" / "weak_spots.md"
    writer = MarkdownWeakSpotWriter(md_path)

    writer.write(())
    assert "No open weak spots." in md_path.read_text(encoding="utf-8")

    spot = open_new(
        Gap(
            track=Track.AI_ML,
            topic="Attention | Softmax",
            subtopic="Scaling\nFactor",
            error_type=ErrorType.CONCEPT_GAP,
            severity=5,
            detail="Forgot sqrt(d_k) | variance\nexplanation",
        ),
        spot_id=1,
        today=date(2026, 6, 1),
    )
    writer.write((spot,))
    content = md_path.read_text(encoding="utf-8")
    assert r"Attention \| Softmax" in content
    assert "Scaling<br>Factor" in content
    assert r"Forgot sqrt(d_k) \| variance<br>explanation" in content
    assert escape_table_cell("a|b\r\nc") == r"a\|b<br>c"
