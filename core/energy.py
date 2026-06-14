"""Energy module — production, storage, and grid management."""

from __future__ import annotations

import math
import random
from models import (
    PowerSource, PowerSourceType, EnergyState,
    ModuleStatus, AlertLevel, SystemStatus,
)
from core import BaseModule


class EnergyModule(BaseModule):
    """Manages power generation, battery storage, and grid load."""

    def __init__(self, sources: list[PowerSource] | None = None) -> None:
        super().__init__()
        self.sources = sources or []
        self.state = EnergyState(sources=self.sources)
        self._recalc_storage()

    def _recalc_storage(self) -> None:
        cap, cur = 0.0, 0.0
        for s in self.sources:
            if s.source_type == PowerSourceType.BATTERY:
                cap += s.battery_capacity_kwh
                cur += s.battery_current_kwh
        self.state.storage_capacity_kwh = cap
        self.state.current_storage_kwh = cur

    def add_source(self, source: PowerSource) -> None:
        self.sources.append(source)
        self.state.sources = self.sources
        self._recalc_storage()

    # ── production ──────────────────────────────

    def _production_from_source(self, src: PowerSource) -> float:
        if src.status in (ModuleStatus.CRITICAL, ModuleStatus.OFFLINE):
            return 0.0
        if src.source_type == PowerSourceType.SOLAR_PANEL:
            # Simulate Martian day/night & dust
            base = src.available_output_kw()
            # random cloud/dust factor 0.7–1.0
            dust = random.uniform(0.70, 1.0)
            return base * dust
        elif src.source_type == PowerSourceType.NUCLEAR_RTG:
            return src.available_output_kw() * 0.98  # slight decay
        elif src.source_type == PowerSourceType.FUEL_CELL:
            return src.available_output_kw()
        return 0.0

    def _apply_production(self) -> float:
        total = 0.0
        for src in self.sources:
            if src.source_type == PowerSourceType.BATTERY:
                continue
            out = self._production_from_source(src)
            src.current_output_kw = out
            total += out
        self.state.total_production_kw = total
        return total

    # ── consumption / distribution ─────────────

    def _distribute(self, demand_kw: float) -> float:
        """Return actual kW delivered (may be less than demand)."""
        avail = self.state.total_production_kw

        if avail >= demand_kw:
            # surplus → charge batteries
            surplus = avail - demand_kw
            for src in self.sources:
                if src.source_type == PowerSourceType.BATTERY and surplus > 0:
                    surplus = src.charge_battery(surplus)
            self.state.current_storage_kwh = max(
                0.0, self.state.current_storage_kwh + (avail - demand_kw - surplus)
            )
            self.state.total_consumption_kw = demand_kw
            return demand_kw

        # deficit → discharge batteries
        deficit = demand_kw - avail
        for src in self.sources:
            if src.source_type == PowerSourceType.BATTERY and deficit > 0:
                deficit = src.discharge_battery(deficit)

        delivered = demand_kw - max(0.0, deficit)
        self.state.total_consumption_kw = delivered
        self._recalc_storage()
        return delivered

    # ── health / degradation ───────────────────

    def _tick_degradation(self, hours: float) -> None:
        for src in self.sources:
            if src.status == ModuleStatus.OFFLINE:
                continue
            degrade = hours * random.uniform(0.001, 0.005)  # slow wear
            src.degradation_pct = min(100.0, src.degradation_pct + degrade)

    # ── main loop ──────────────────────────────

    def update(self, hours: float, system: SystemStatus) -> None:
        self.reset_alerts()
        self._apply_production()
        self._tick_degradation(hours)

        # demand from other modules
        total_demand = (
            system.water.consumption_rate_l_per_h * 0.05  # pump energy
            + system.air.o2_production_rate_g_per_h * 0.02
            + system.air.co2_scrub_rate_g_per_h * 0.015
            + 5.0  # base habitat load
            + 0.5 * system.crew_count  # crew personal use
        )
        delivered = self._distribute(total_demand)
        self.state.net_balance_kw = self.state.total_production_kw - total_demand

        # alerts
        if delivered < total_demand * 0.8:
            self._warn("energy", f"Severe power deficit: {delivered:.1f}/{total_demand:.1f} kW", AlertLevel.CRITICAL)
            self.state.module_status = ModuleStatus.CRITICAL
        elif delivered < total_demand:
            self._warn("energy", f"Power deficit: {delivered:.1f}/{total_demand:.1f} kW", AlertLevel.WARNING)
            self.state.module_status = ModuleStatus.DEGRADED
        else:
            self.state.module_status = ModuleStatus.NOMINAL

        soc = (self.state.current_storage_kwh / self.state.storage_capacity_kwh * 100
               ) if self.state.storage_capacity_kwh > 0 else 0
        if soc < 15:
            self._warn("energy", f"Battery reserve critically low: {soc:.1f}%", AlertLevel.CRITICAL)
        elif soc < 30:
            self._warn("energy", f"Battery reserve low: {soc:.1f}%", AlertLevel.WARNING)

        # grid frequency simulation
        load_ratio = total_demand / max(0.1, self.state.total_production_kw)
        self.state.grid_frequency_hz = 50.0 - max(0, load_ratio - 1.0) * 2.0

    def get_status(self) -> dict:
        return self.state.model_dump()
