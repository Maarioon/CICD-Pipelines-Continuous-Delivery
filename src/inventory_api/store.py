"""In-memory stock ledger with validation. Pure functions are easy to unit test."""
from __future__ import annotations

from dataclasses import dataclass, field


class StockError(ValueError):
    """Raised for invalid stock operations."""


@dataclass
class Ledger:
    items: dict[str, int] = field(default_factory=dict)

    def add(self, sku: str, qty: int) -> int:
        _check(sku, qty)
        self.items[sku] = self.items.get(sku, 0) + qty
        return self.items[sku]

    def remove(self, sku: str, qty: int) -> int:
        _check(sku, qty)
        have = self.items.get(sku, 0)
        if qty > have:
            raise StockError(f"insufficient stock for {sku}: have {have}, need {qty}")
        self.items[sku] = have - qty
        return self.items[sku]

    def level(self, sku: str) -> int:
        return self.items.get(sku, 0)


def _check(sku: str, qty: int) -> None:
    if not sku or not sku.strip():
        raise StockError("sku is required")
    if not isinstance(qty, int) or isinstance(qty, bool) or qty <= 0:
        raise StockError("qty must be a positive integer")
