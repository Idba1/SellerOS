"""Research-only basket-completion evaluation for approved synthetic baskets."""
from __future__ import annotations

from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import datetime
from math import log2, sqrt


@dataclass(frozen=True)
class PurchaseLine:
    basket_id: str
    occurred_at: datetime
    item_id: str
    quantity: int
    cancelled: bool = False
    returned: bool = False


@dataclass(frozen=True)
class Basket:
    basket_id: str
    occurred_at: datetime
    items: tuple[str, ...]


@dataclass(frozen=True)
class RankingMetrics:
    precision_at_k: float
    recall_at_k: float
    ndcg_at_k: float
    catalog_coverage: float
    evaluated_context_count: int


@dataclass(frozen=True)
class RecommendationResearchReport:
    train_basket_count: int
    holdout_basket_count: int
    popularity: RankingMetrics
    cooccurrence: RankingMetrics
    limitations: tuple[str, ...]


def build_baskets(lines: tuple[PurchaseLine, ...]) -> tuple[Basket, ...]:
    """Preserve invoice boundaries and exclude cancellation/return evidence."""

    grouped: dict[str, list[PurchaseLine]] = defaultdict(list)
    for line in lines:
        if not line.basket_id or not line.item_id or line.quantity <= 0 or line.cancelled or line.returned:
            continue
        if line.occurred_at.tzinfo is None:
            raise ValueError("Basket timestamps must be timezone-aware.")
        grouped[line.basket_id].append(line)
    baskets = []
    for basket_id, rows in grouped.items():
        timestamps = {row.occurred_at for row in rows}
        if len(timestamps) != 1:
            raise ValueError("Invoice basket timestamps must agree.")
        items = tuple(sorted({row.item_id for row in rows}))
        if len(items) >= 2:
            baskets.append(Basket(basket_id, rows[0].occurred_at, items))
    return tuple(sorted(baskets, key=lambda basket: (basket.occurred_at, basket.basket_id)))


def evaluate_basket_completion(*, baskets: tuple[Basket, ...], catalog_items: frozenset[str], k: int = 3) -> RecommendationResearchReport:
    if k < 1 or len(baskets) < 3:
        raise ValueError("At least three chronological baskets and positive k are required.")
    if tuple(sorted(baskets, key=lambda basket: (basket.occurred_at, basket.basket_id))) != baskets:
        raise ValueError("Baskets must be in chronological order.")
    split = max(1, int(len(baskets) * 0.7))
    if split >= len(baskets):
        split = len(baskets) - 1
    train, holdout = baskets[:split], baskets[split:]
    popularity = _popular_ranker(train, catalog_items)
    cooccurrence = _cooccurrence_ranker(train, catalog_items)
    return RecommendationResearchReport(
        train_basket_count=len(train), holdout_basket_count=len(holdout),
        popularity=_score(rank=popularity, holdout=holdout, catalog_items=catalog_items, k=k),
        cooccurrence=_score(rank=cooccurrence, holdout=holdout, catalog_items=catalog_items, k=k),
        limitations=("synthetic_research_only", "basket_completion_not_future_purchase", "no_seller_sku_mapping", "no_clickstream_or_feedback_labels"),
    )


def _popular_ranker(baskets, catalog_items):
    counts = Counter(item for basket in baskets for item in basket.items if item in catalog_items)
    ranked = tuple(item for item, _ in sorted(counts.items(), key=lambda pair: (-pair[1], pair[0])))
    return lambda context: tuple(item for item in ranked if item not in context)


def _cooccurrence_ranker(baskets, catalog_items):
    counts = Counter(item for basket in baskets for item in basket.items)
    pairs = Counter()
    for basket in baskets:
        for source in basket.items:
            for candidate in basket.items:
                if source != candidate:
                    pairs[source, candidate] += 1
    def rank(context):
        scores = Counter()
        for source in context:
            for candidate in catalog_items - set(context):
                if counts[source] and counts[candidate]:
                    scores[candidate] += pairs[source, candidate] / sqrt(counts[source] * counts[candidate])
        return tuple(item for item, _ in sorted(scores.items(), key=lambda pair: (-pair[1], pair[0])) if item not in context)
    return rank


def _score(*, rank, holdout, catalog_items, k):
    precision = recall = ndcg = 0.0
    recommended: set[str] = set()
    contexts = 0
    for basket in holdout:
        for item in basket.items:
            context = frozenset({item})
            targets = set(basket.items) - set(context)
            ranking = rank(context)[:k]
            hits = [candidate for candidate in ranking if candidate in targets]
            precision += len(hits) / k
            recall += len(hits) / len(targets)
            dcg = sum(1 / log2(index + 2) for index, candidate in enumerate(ranking) if candidate in targets)
            ideal = sum(1 / log2(index + 2) for index in range(min(k, len(targets))))
            ndcg += dcg / ideal if ideal else 0.0
            recommended.update(ranking)
            contexts += 1
    return RankingMetrics(precision / contexts, recall / contexts, ndcg / contexts, len(recommended) / len(catalog_items) if catalog_items else 0.0, contexts)
