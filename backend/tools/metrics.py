"""Metrics for the search. A rank is the place of a passage in the result, counted from 1."""

from collections.abc import Collection, Hashable, Sequence


def first_rank(wanted: Collection[Hashable], result: Sequence[Hashable]) -> int | None:
    """The place of the first wanted passage, or None if the result contains none of them."""
    return next((rank for rank, item in enumerate(result, 1) if item in wanted), None)


def recall_at(k: int, ranks: Sequence[int | None]) -> float:
    """Recall@K: the share of needed passages that are among the first K results."""
    return sum(rank is not None and rank <= k for rank in ranks) / len(ranks)


def mean_reciprocal_rank(ranks: Sequence[int | None]) -> float:
    """MRR: 1 for a question whose first correct passage is on place 1, 1/2 for place 2, 1/3 for
    place 3 and 0 if it is missing, averaged over all questions."""
    return sum(1 / rank if rank else 0 for rank in ranks) / len(ranks)
