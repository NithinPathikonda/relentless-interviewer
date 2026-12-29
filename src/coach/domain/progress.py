"""Pure difficulty adaptation and recent-question selection helpers."""

from collections.abc import Sequence

from coach.domain.models import MAX_RATING, MIN_RATING, ReportSummary, normalize_key

DEFAULT_LEVEL = 2
LEVEL_WINDOW = 2
STEP_UP_SCORE = 4.0
STEP_DOWN_SCORE = 2.0
DEFAULT_RECENT_QUESTIONS_LIMIT = 20


def suggest_level(recent: Sequence[ReportSummary]) -> int:
    """Suggest the starting difficulty (1-5) from newest-first session summaries."""
    if not recent:
        return DEFAULT_LEVEL

    current_level = recent[0].level
    at_level = [summary.overall_score for summary in recent if summary.level == current_level]
    window = at_level[:LEVEL_WINDOW]
    average = sum(window) / len(window)

    if average >= STEP_UP_SCORE:
        return min(MAX_RATING, current_level + 1)
    if average <= STEP_DOWN_SCORE:
        return max(MIN_RATING, current_level - 1)
    return current_level


def collect_recent_questions(
    recent: Sequence[ReportSummary],
    *,
    limit: int = DEFAULT_RECENT_QUESTIONS_LIMIT,
) -> tuple[str, ...]:
    """Return up to `limit` distinct recent questions, preserving newest-first order."""
    seen: set[str] = set()
    selected: list[str] = []
    for summary in recent:
        for question in summary.questions:
            key = normalize_key(question)
            if key in seen:
                continue
            seen.add(key)
            selected.append(question)
            if len(selected) >= limit:
                return tuple(selected)
    return tuple(selected)
