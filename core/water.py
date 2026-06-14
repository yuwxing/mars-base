"""Water cycle module — ISRU extraction, recycling, treatment, storage."""

from __future__ import annotations

import random
from models import (
    WaterTank, WaterType, WaterState,
    ModuleStatus, AlertLevel, SystemStatus,
)
from core import BaseModule


# Per-crew water consumption (L/day) — ISS-derived
CREW_DRINKING_L_PER_DAY = 2.0
CREW_HYGIENE_L_PER_DAY = 4.0
CREW_FOOD_PREP_L_PER_DAY = 1.0
CREW_TOTAL_L_PER_DAY = CREW_DRINKING_L_PER_DAY + CREW_HYGIENE_L_PER_DAY + CREW_FOOD_PREP_L_PER_DAY


class WaterModule(BaseModule):
    """Manages water extraction, recycling, treatment, and storage."""

    def __init__(self, tanks: list[WaterTank] | None = None) -> None:
        super().__init__()
        self.tanks = tanks or []
        self.state = WaterState(tanks=self.tanks)
        self._refresh_storage()

    def _refresh_storage(self) -> None:
        self.state.total_stored_l = sum(t.current_volume_l for t in self.tanks)
        self.state.total_storage_l = sum(t.capacity_l for t in self.tanks)

    def add_tank(self, tank: WaterTank) -> None:
        self.tanks.append(tank)
        self.state.tanks = self.tanks
        self._refresh_storage()

    def _produce_isru(self, hours: float) -> float:
        """Extract water from regolith ice.  Returns litres produced."""
        if not self.state.isru_active:
            return 0.0
        # ISRU output: ~10-15 L/h for a base this size
        base_rate = 12.0 * hours
        efficiency = random.uniform(0.85, 1.0)
        return base_rate * efficiency

    def _collect_condensate(self, hours: float, crew: int) -> float:
        """Recover atmospheric condensate from HVAC."""
        # ~1.5 L/person/day from respiration & perspiration
        return 1.5 * crew * hours / 24.0

    def _recycle_water(self, used_l: float) -> float:
        """Reclaim grey/black water. Returns recycled litres."""
        eff = self.state.recycling_efficiency_pct / 100.0
        return used_l * eff * random.uniform(0.95, 1.0)

    def _store_water(self, volume_l: float, wtype: WaterType = WaterType.POTABLE, purity: float = 10.0) -> float:
        """Store water into first available tank. Returns un-stored overflow."""
        remaining = volume_l
        for t in self.tanks:
            if t.water_type != wtype:
                continue
            space = t.capacity_l - t.current_volume_l
            if space <= 0:
                continue
            delta = min(space, remaining)
            t.current_volume_l += delta
            t.purity_ppm = (t.purity_ppm * (t.current_volume_l - delta) + purity * delta) / max(0.001, t.current_volume_l)
            remaining -= delta
            if remaining <= 0:
                break
        return remaining

    def _withdraw_water(self, volume_l: float, wtype: WaterType = WaterType.POTABLE) -> float:
        """Withdraw water; returns shortfall."""
        remaining = volume_l
        # withdraw from matching tanks first, then any potable
        candidates = [t for t in self.tanks if t.water_type == wtype]
        if not candidates:
            candidates = [t for t in self.tanks if t.water_type == WaterType.POTABLE]
        for t in candidates:
            delta = min(t.current_volume_l, remaining)
            t.current_volume_l -= delta
            remaining -= delta
            if remaining <= 0:
                break
        return remaining  # shortfall

    def update(self, hours: float, system: SystemStatus) -> None:
        self.reset_alerts()
        crew = system.crew_count

        # 1. Production
        isru = self._produce_isru(hours)
        condensate = self._collect_condensate(hours, crew)
        total_produced = isru + condensate

        # 2. Consumption
        crew_consumption = CREW_TOTAL_L_PER_DAY * crew * hours / 24.0
        # equipment cooling, EVA prep, plant water
        other_consumption = 2.0 * crew * hours / 24.0
        total_used = crew_consumption + other_consumption

        # 3. Recycling — reclaim a portion of used water
        recycled = self._recycle_water(crew_consumption)

        # 4. Store produced + recycled water
        overflow = self._store_water(total_produced + recycled, WaterType.POTABLE, purity=5.0)

        # 5. Withdraw for consumption
        shortfall = self._withdraw_water(total_used)

        # 6. Update state
        self.state.production_rate_l_per_h = total_produced / max(1, hours)
        self.state.consumption_rate_l_per_h = total_used / max(1, hours)
        self._refresh_storage()

        # 7. Alerts
        if shortfall > 0:
            self._warn("water", f"Water shortfall: {shortfall:.1f} L", AlertLevel.CRITICAL)
            self.state.module_status = ModuleStatus.CRITICAL
        elif overflow > 0:
            self._warn("water", f"Water overflow — tanks at capacity ({overflow:.1f} L lost)", AlertLevel.WARNING)
            self.state.module_status = ModuleStatus.NOMINAL
        elif self.state.total_stored_l < 500:
            self._warn("water", f"Water reserve low: {self.state.total_stored_l:.0f} L", AlertLevel.WARNING)
            self.state.module_status = ModuleStatus.DEGRADED
        else:
            self.state.module_status = ModuleStatus.NOMINAL

        # purity check
        potable_tanks = [t for t in self.tanks if t.water_type == WaterType.POTABLE]
        for t in potable_tanks:
            if t.purity_ppm > 50:
                self._warn("water", f"Water quality degraded in {t.name}: {t.purity_ppm:.0f} ppm", AlertLevel.WARNING)

    def get_status(self) -> dict:
        return self.state.model_dump()
