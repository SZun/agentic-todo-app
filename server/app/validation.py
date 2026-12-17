"""Exact-set sync validation shared by ``moveTodos`` and ``reorderSections``.

Both mutations sync the board in one all-or-nothing batch: the caller must
list every item it owns exactly once. This module pins that contract in one
place so the two mutations can't drift apart when the rule changes.
"""

import uuid
from collections.abc import Iterable


def check_exact_set(
    submitted: Iterable[uuid.UUID],
    owned_ids: set[uuid.UUID],
    *,
    mutation: str,
    noun: str,
) -> None:
    """Raise ``ValueError`` unless ``submitted`` lists every owned id once.

    Checks, in order: duplicate ids, unknown ids, missing ids. Callers invoke
    this before any writes, so a violation leaves the database untouched.
    """
    submitted_ids = list(submitted)
    seen: set[uuid.UUID] = set()
    for item_id in submitted_ids:
        if item_id in seen:
            raise ValueError(f"Duplicate {noun} id in {mutation}")
        seen.add(item_id)
    for item_id in submitted_ids:
        if item_id not in owned_ids:
            raise ValueError(f"{noun.capitalize()} {item_id} not found")
    missing = sorted(str(i) for i in owned_ids - seen)
    if missing:
        raise ValueError(
            f"{mutation} must list every {noun} exactly once (missing: {missing})"
        )