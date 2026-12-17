"""Multi-strategy recall with Reciprocal Rank Fusion (RRF).

Combines semantic vector search with keyword full-text search for
improved retrieval quality. Optionally includes graph-based retrieval
when PostgreSQL is available.
"""

import asyncio
import logging
import math
from datetime import UTC, datetime
from typing import Any

from mcp_memoria.core.memory_types import MemoryItem, MemoryType, RecallResult
from mcp_memoria.core.recall_explanation import explain_hit, verified_at
from mcp_memoria.embeddings.ollama_client import OllamaEmbedder
from mcp_memoria.storage.qdrant_store import QdrantStore, SearchResult

logger = logging.getLogger(__name__)

# RRF constant — standard value from the original paper (Cormack et al.)
RRF_K = 60


def _rrf_score(rank: int, weight: float = 1.0) -> float:
    """Compute RRF score for a result at the given rank.

    Args:
        rank: 1-based rank position
        weight: Strategy weight multiplier

    Returns:
        RRF contribution score
    """
    return weight / (RRF_K + rank)


def _recency_factor(created_at: datetime) -> float:
    """Compute a recency factor (0-1) for ranking keyword results.

    More recent memories rank higher. Uses exponential decay with
    half-life of 30 days.

    Args:
        created_at: Memory creation timestamp

    Returns:
        Recency factor between 0 and 1
    """
    now = datetime.now(UTC)
    try:
        if created_at.tzinfo is None:
            created_at = created_at.replace(tzinfo=UTC)
        age_days = max((now - created_at).total_seconds() / 86400, 0)
    except Exception:
        age_days = 0
    half_life = 30.0
    return math.exp(-0.693 * age_days / half_life)


class MultiRecall:
    """Multi-strategy recall engine with RRF fusion.

    Strategies:
    1. Semantic: Vector similarity search (primary)
    2. Keyword: Full-text MatchText search ranked by quality
    3. Graph: Neighbor traversal (optional, requires GraphManager)
    """

    def __init__(
        self,
        vector_store: QdrantStore,
        embedder: OllamaEmbedder,
        graph_manager: Any | None = None,
        semantic_weight: float = 1.0,
        keyword_weight: float = 0.5,
        graph_weight: float = 0.3,
    ):
        self.vector_store = vector_store
        self.embedder = embedder
        self.graph_manager = graph_manager
        self.semantic_weight = semantic_weight
        self.keyword_weight = keyword_weight
        self.graph_weight = graph_weight

    async def hybrid_recall(
        self,
        query: str,
        memory_types: list[MemoryType | str],
        limit: int = 5,
        min_score: float = 0.5,
        filters: dict[str, Any] | None = None,
        explain: bool = False,
        verified_procedures: dict[str, datetime] | None = None,
    ) -> list[RecallResult]:
        """Run multi-strategy recall with RRF fusion.

        Args:
            query: Search query
            memory_types: Memory types to search (enum or string)
            limit: Maximum results to return
            min_score: Minimum similarity score for semantic search
            filters: Additional filter conditions

        Returns:
            Fused list of RecallResults
        """
        # Normalize memory_types to enums
        memory_types = [MemoryType(t) if isinstance(t, str) else t for t in memory_types]
        # Run semantic and keyword strategies in parallel
        semantic_task = self._semantic_strategy(
            query, memory_types, limit * 3, min_score, filters
        )
        keyword_task = self._keyword_strategy(
            query, memory_types, limit * 3, filters
        )

        tasks = [semantic_task, keyword_task]

        # Include graph strategy if available and we have semantic results to seed from
        # Graph runs after semantic since it needs a seed memory_id
        results = await asyncio.gather(*tasks, return_exceptions=True)

        semantic_results = results[0] if not isinstance(results[0], Exception) else []
        keyword_results = results[1] if not isinstance(results[1], Exception) else []

        if isinstance(results[0], Exception):
            logger.warning(f"Semantic strategy failed: {results[0]}")
        if isinstance(results[1], Exception):
            logger.warning(f"Keyword strategy failed: {results[1]}")

        if verified_procedures:
            for channel in (semantic_results, keyword_results):
                channel.sort(
                    key=lambda hit: (hit[2], verified_at(hit[1], verified_procedures) is not None),
                    reverse=True,
                )

        # Run graph strategy seeded from top semantic result
        graph_results: list[tuple[str, MemoryItem]] = []
        if self.graph_manager and semantic_results:
            try:
                top_id = semantic_results[0][0]  # parent_id
                graph_results = await self._graph_strategy(
                    top_id, memory_types, limit * 2, filters
                )
            except Exception as e:
                logger.warning(f"Graph strategy failed: {e}")

        # RRF fusion
        fused = self._rrf_fuse(
            semantic_results, keyword_results, graph_results,
            explain=explain, query=query, verified_procedures=verified_procedures,
            required_terms=(filters or {}).get("__text_match", ""),
        )

        # Return top results
        return fused[:limit]

    async def _semantic_strategy(
        self,
        query: str,
        memory_types: list[MemoryType],
        limit: int,
        min_score: float,
        filters: dict[str, Any] | None,
    ) -> list[tuple[str, MemoryItem, float]]:
        """Semantic vector search strategy.

        Returns:
            List of (parent_id, MemoryItem, score) tuples
        """
        result = await self.embedder.embed(query, text_type="query")

        all_results: list[tuple[SearchResult, MemoryType]] = []
        for memory_type in memory_types:
            search_results = await self.vector_store.search(
                collection=memory_type.value,
                vector=result.embedding,
                limit=limit,
                score_threshold=min_score,
                filter_conditions=filters,
            )
            for sr in search_results:
                all_results.append((sr, memory_type))

        # Deduplicate by parent_id
        best_by_parent: dict[str, tuple[SearchResult, MemoryType]] = {}
        for sr, mt in all_results:
            parent_id = sr.payload.get("parent_id", sr.id)
            if parent_id not in best_by_parent or sr.score > best_by_parent[parent_id][0].score:
                best_by_parent[parent_id] = (sr, mt)

        results = []
        for parent_id, (sr, _mt) in best_by_parent.items():
            memory = MemoryItem.from_payload(parent_id, sr.payload)
            results.append((parent_id, memory, sr.score))

        # Sort by score descending
        results.sort(key=lambda x: x[2], reverse=True)
        return results

    async def _keyword_strategy(
        self,
        query: str,
        memory_types: list[MemoryType],
        limit: int,
        filters: dict[str, Any] | None,
    ) -> list[tuple[str, MemoryItem, float]]:
        """Keyword full-text search strategy.

        Uses Qdrant MatchText for keyword matching, then ranks results
        by importance * recency as a quality proxy.

        Returns:
            List of (parent_id, MemoryItem, quality_score) tuples
        """
        # Build filter with text match
        keyword_filters = dict(filters) if filters else {}
        # MatchText terms are ANDed. Keep any explicit constraint from the caller.
        keyword_filters["__text_match"] = f"{keyword_filters.get('__text_match', '')} {query}".strip()

        all_results: list[SearchResult] = []
        for memory_type in memory_types:
            scroll_results, _ = await self.vector_store.scroll(
                collection=memory_type.value,
                limit=limit,
                filter_conditions=keyword_filters,
            )
            all_results.extend(scroll_results)

        # Deduplicate by parent_id
        best_by_parent: dict[str, SearchResult] = {}
        for sr in all_results:
            parent_id = sr.payload.get("parent_id", sr.id)
            if parent_id not in best_by_parent:
                best_by_parent[parent_id] = sr

        # Build results with quality ranking
        results = []
        for parent_id, sr in best_by_parent.items():
            memory = MemoryItem.from_payload(parent_id, sr.payload)
            # Quality score: importance * recency
            quality = memory.importance * _recency_factor(memory.created_at)
            results.append((parent_id, memory, quality))

        # Sort by quality descending
        results.sort(key=lambda x: x[2], reverse=True)
        return results

    async def _graph_strategy(
        self,
        seed_memory_id: str,
        memory_types: list[MemoryType],
        limit: int,
        filters: dict[str, Any] | None = None,
    ) -> list[tuple[str, MemoryItem]]:
        """Graph neighbor traversal strategy.

        Finds memories connected to the seed via knowledge graph relations.

        Returns:
            List of (parent_id, MemoryItem) tuples
        """
        if not self.graph_manager:
            return []

        neighbors = await self.graph_manager.get_neighbors(
            memory_id=seed_memory_id,
            depth=2,
            include_content=False,
            project_filters=filters,
        )

        # Fetch only eligible points. Preserve traversal order, not Qdrant point order.
        results: dict[str, MemoryItem] = {}
        batch_size = 64
        for start in range(0, len(neighbors), batch_size):
            batch = neighbors[start : start + batch_size]
            ids = {n["memory_id"] for n in batch}
            for neighbor in batch:
                ids.update(neighbor.get("path", []))
            ids.discard(seed_memory_id)
            if not ids:
                continue
            visible = await self._filtered_points(ids, memory_types, filters)
            for neighbor in batch:
                point = visible.get(neighbor["memory_id"])
                if point is None:
                    continue
                # A two-hop result must not reveal a connection through a hidden node.
                path = neighbor.get("path", [])
                if any(mid != seed_memory_id and mid not in visible for mid in path):
                    continue
                parent = point.payload.get("parent_id", point.id)
                if parent == seed_memory_id or parent in results:
                    continue
                results[parent] = MemoryItem.from_payload(parent, point.payload)
                if len(results) >= limit:
                    return list(results.items())
        return list(results.items())

    async def _filtered_points(
        self,
        ids: set[str],
        memory_types: list[MemoryType],
        filters: dict[str, Any] | None,
    ) -> dict[str, SearchResult]:
        """Resolve point and parent IDs under the same constraints as the seed."""
        conditions = {**(filters or {}), "__memory_ids": list(ids)}
        visible: dict[str, SearchResult] = {}
        for memory_type in memory_types:
            offset = None
            while True:
                # Many chunks can share a parent. One page need not cover every ID.
                points, offset = await self.vector_store.scroll(
                    collection=memory_type.value, filter_conditions=conditions, offset=offset
                )
                for point in points:
                    parent = point.payload.get("parent_id", point.id)
                    if point.id in ids:
                        visible[point.id] = point
                    if parent in ids:
                        visible.setdefault(parent, point)
                if ids.issubset(visible):
                    return visible
                if offset is None:
                    break
        return visible

    def _rrf_fuse(
        self,
        semantic_results: list[tuple[str, MemoryItem, float]],
        keyword_results: list[tuple[str, MemoryItem, float]],
        graph_results: list[tuple[str, MemoryItem]],
        *,
        explain: bool = False,
        query: str = "",
        required_terms: str = "",
        verified_procedures: dict[str, datetime] | None = None,
    ) -> list[RecallResult]:
        """Fuse results from multiple strategies using Reciprocal Rank Fusion.

        RRF score: score(d) = Σ weight_i / (k + rank_i)

        Args:
            semantic_results: (parent_id, memory, score) from vector search
            keyword_results: (parent_id, memory, quality) from keyword search
            graph_results: (parent_id, memory) from graph traversal

        Returns:
            Fused and sorted RecallResults
        """
        # Keep each vote once, keyed by logical memory and retrieval channel.
        votes: dict[str, dict[str, float]] = {}
        memories: dict[str, MemoryItem] = {}
        original_scores: dict[str, float] = {}

        # Semantic contributions
        for rank, (pid, memory, score) in enumerate(semantic_results, 1):
            votes[pid] = {"semantic": _rrf_score(rank, self.semantic_weight)}
            memories[pid] = memory
            original_scores[pid] = score

        # Keyword contributions
        for rank, (pid, memory, _quality) in enumerate(keyword_results, 1):
            votes.setdefault(pid, {})["keyword"] = _rrf_score(rank, self.keyword_weight)
            if pid not in memories:
                memories[pid] = memory

        # Graph contributions
        for rank, (pid, memory) in enumerate(graph_results, 1):
            votes.setdefault(pid, {})["graph"] = _rrf_score(rank, self.graph_weight)
            if pid not in memories:
                memories[pid] = memory

        reviews = {pid: verified_at(mem, verified_procedures) for pid, mem in memories.items()}
        sorted_pids = sorted(
            votes, key=lambda p: (sum(votes[p].values()), reviews[p] is not None), reverse=True
        )

        results = []
        for rank, pid in enumerate(sorted_pids, 1):
            # Keep the legacy score for callers that do not request diagnostics.
            score = original_scores.get(pid, sum(votes[pid].values()))
            info = None
            if explain:
                terms = required_terms
                if "keyword" in votes[pid]:
                    terms = f"{terms} {query}".strip()
                info = explain_hit(
                    memories[pid], rank, original_scores.get(pid),
                    contributions=votes[pid], terms=terms, reviewed=reviews[pid],
                )
            results.append(
                RecallResult(
                    memory=memories[pid],
                    score=score,
                    explanation=info,
                )
            )

        return results
