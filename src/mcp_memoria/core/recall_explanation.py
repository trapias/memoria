"""Ranking evidence from authorized recall candidates only."""

from datetime import datetime
from hashlib import sha256
from typing import Any

from mcp_memoria.core.memory_types import MemoryItem, MemoryType


def verified_at(memory: MemoryItem, reviews: dict[str, datetime] | None) -> datetime | None:
    """Bind the optional tie-breaker to a server-reviewed revision, not client metadata."""
    if not reviews or memory.memory_type != MemoryType.PROCEDURAL:
        return None
    digest = sha256(f"{memory.id}\n{memory.content}".encode()).hexdigest()
    return reviews.get(digest)


def explain_hit(
    memory: MemoryItem,
    rank: int,
    similarity: float | None,
    *,
    contributions: dict[str, float] | None = None,
    terms: str = "",
    reviewed: datetime | None = None,
) -> dict[str, Any]:
    """Explain one logical memory after deduplication and final sorting."""
    info: dict[str, Any] = {
        "rank": rank,
        "source_type": "verified_procedure" if reviewed else memory.memory_type.value,
        "found_by": list(contributions) if contributions else ["semantic"],
    }
    if similarity is not None:
        info["similarity"] = similarity
    if contributions:
        info["contributions"] = contributions
        info["rrf_score"] = sum(contributions.values())
    if terms:
        info["matched_terms"] = list(dict.fromkeys(terms.lower().split()))
    if reviewed:
        info["last_verified"] = reviewed.isoformat()
    elif isinstance(memory.metadata.get("last_verified"), str):
        try:
            date = datetime.fromisoformat(memory.metadata["last_verified"])
            info["last_verified"] = date.isoformat()
        except ValueError:
            pass  # Legacy metadata can contain arbitrary strings.
    if memory.matched_passage:
        info["passage"] = memory.matched_passage[:240]
    return info
