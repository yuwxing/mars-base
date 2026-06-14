"""Inventory module — resource tracking, consumption, reorder alerts."""

from __future__ import annotations

import uuid
import random
from models import (
    InventoryItem, InventoryTransaction, InventoryState,
    ResourceCategory, ModuleStatus, AlertLevel, SystemStatus,
)
from core import BaseModule


class InventoryModule(BaseModule):
    """Tracks all consumable resources, consumption, and stock levels."""

    def __init__(self, items: list[InventoryItem] | None = None) -> None:
        super().__init__()
        self.items: dict[str, InventoryItem] = {}
        self.transactions: list[InventoryTransaction] = []
        self.state = InventoryState(transactions=self.transactions)
        if items:
            for it in items:
                self.items[it.id] = it
        self._refresh_state()

    def _refresh_state(self) -> None:
        self.state.items = list(self.items.values())

    def add_item(self, item: InventoryItem) -> None:
        self.items[item.id] = item
        self._refresh_state()

    def adjust(self, item_id: str, delta: float, reason: str, operator: str = "system") -> float:
        """Adjust stock. Returns actual delta applied (may be constrained by limits)."""
        item = self.items.get(item_id)
        if not item:
            return 0.0

        old_qty = item.quantity
        new_qty = item.quantity + delta
        new_qty = max(0.0, min(new_qty, item.max_capacity))
        applied = new_qty - old_qty
        item.quantity = new_qty

        t = InventoryTransaction(
            id=str(uuid.uuid4()),
            item_id=item_id,
            delta=applied,
            reason=reason,
            operator=operator,
        )
        self.transactions.append(t)
        self.state.transactions = self.transactions
        self._refresh_state()
        return applied

    def consume(self, item_id: str, qty: float, reason: str) -> float:
        """Consume (withdraw) items. Returns actual amount consumed."""
        return self.adjust(item_id, -abs(qty), reason)

    def restock(self, item_id: str, qty: float, reason: str = "restock") -> float:
        """Add stock. Returns actual amount added."""
        return self.adjust(item_id, abs(qty), reason)

    def get_item(self, item_id: str) -> InventoryItem | None:
        return self.items.get(item_id)

    def find_by_category(self, cat: ResourceCategory) -> list[InventoryItem]:
        return [it for it in self.items.values() if it.category == cat]

    # ── Daily consumption simulation ──────────

    def _simulate_consumption(self, hours: float, crew: int) -> None:
        """Apply per-item consumption rates."""
        for item in self.items.values():
            if item.consumption_rate_per_day <= 0:
                continue
            delta = item.consumption_rate_per_day * crew * hours / 24.0
            self.consume(item.id, delta, "daily_consumption")

    # ── Main loop ─────────────────────────────

    def update(self, hours: float, system: SystemStatus) -> None:
        self.reset_alerts()
        self._simulate_consumption(hours, system.crew_count)

        # Check low-stock
        low_count = 0
        for item in self.items.values():
            if item.is_low:
                low_count += 1
                self._warn(
                    "inventory",
                    f"Low stock: {item.name} ({item.quantity:.1f} {item.unit}, threshold {item.min_threshold:.0f})",
                    AlertLevel.WARNING,
                )

        if low_count > 5:
            self._warn("inventory", f"{low_count} items below minimum threshold", AlertLevel.CRITICAL)
            self.state.module_status = ModuleStatus.CRITICAL
        elif low_count > 0:
            self.state.module_status = ModuleStatus.DEGRADED
        else:
            self.state.module_status = ModuleStatus.NOMINAL

    def get_status(self) -> dict:
        return {
            "items": [it.model_dump() for it in self.items.values()],
            "transactions": [t.model_dump() for t in self.transactions[-50:]],  # last 50
            "total_item_count": len(self.items),
            "low_stock_items": [it.name for it in self.items.values() if it.is_low],
            "module_status": self.state.module_status.value,
        }
