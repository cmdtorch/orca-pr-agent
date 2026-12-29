"""What the team leads can set, with its checks. The lists are the ones of the reviewer (`TEAM_KEYS`, `REPO_KEYS` and
`LIMITS` of prbot.py). The reviewer moves a number to its limit and ignores a wrong type; here both are refused."""
import re
from collections.abc import Callable
from typing import Any

from ..worker.records import plain

type Check = Callable[[Any], str | None]  # what is wrong with a value, or None

APPROVAL = ("approve_others", "approve_max_changed_lines", "approve_needs_ci", "approve_block_sensitive")  # read-only
EFFORTS = ("low", "medium", "high", "xhigh", "max")
MODEL = re.compile(r"[A-Za-z][A-Za-z0-9.-]{0,99}")


def _number(low: int, high: int) -> Check:
    def check(value):
        return None if type(value) is int and low <= value <= high else f"must be a whole number from {low} to {high}"
    return check


def _is_text(value: Any) -> bool:
    """Text that the database can hold."""
    return isinstance(value, str) and plain(value) == value


def _switch(value: Any) -> str | None:
    return None if isinstance(value, bool) else "must be true or false"


def _language(value: Any) -> str | None:
    return None if _is_text(value) and 1 <= len(value) <= 50 else "must be a text of 1 to 50 characters"


def _model(value: Any) -> str | None:
    if isinstance(value, str) and MODEL.fullmatch(value):
        return None
    return "must have 1 to 100 letters, digits, dots and hyphens, and start with a letter"


def _effort(value: Any) -> str | None:
    return None if isinstance(value, str) and value in EFFORTS else f"must be one of {', '.join(EFFORTS)}"


def _texts(value: Any) -> str | None:
    return None if isinstance(value, list) and all(map(_is_text, value)) else "must be a list of texts"


def _expressions(value: Any) -> str | None:
    if problem := _texts(value):
        return problem
    for expression in value:
        try:
            re.compile(expression, re.IGNORECASE)  # as the reviewer does
        except (re.error, OverflowError, RecursionError) as error:
            return f"holds a wrong regular expression: {expression}: {error}"
    return None


COMMON: dict[str, Check] = {
    "max_parallel": _number(1, 10), "quiet_minutes": _number(0, 120), "max_findings": _number(1, 20),
    "min_confidence": _number(0, 10), "language": _language, "model": _model, "effort": _effort,
    "skip_titles": _expressions}
OF_REPOSITORY: dict[str, Check] = {
    "language": _language, "skip_drafts": _switch, "skip_titles": _expressions, "skip_base_branches": _expressions,
    "skip_head_branches": _expressions, "skip_authors": _texts, "skip_labels": _texts, "diff_ignore": _texts,
    "context_files": _texts, "max_findings": _number(1, 20), "min_confidence": _number(0, 10),
    "quiet_minutes": _number(0, 120)}
