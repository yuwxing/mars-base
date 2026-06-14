"""Simulation engine — coordinates all modules and drives the main loop."""

from __future__ import annotations

import uuid
from datetime import datetime

from models import (
    SystemStatus, EnergyState, WaterState, AirState,
    InventoryState, EquipmentState, GameState,
    Alert, AlertLevel, ModuleStatus,
)
from core import BaseModule
from core.energy import EnergyModule
from core.water import WaterModule
from core.air import AirModule
from core.inventory import InventoryModule
from core.equipment import EquipmentModule
from core.events import EventManager
from core.goals import GoalManager
from core.robots import RobotManager

TICK_DEFAULT_HOURS = 1.0


class SimulationEngine:
    """Orchestrates all modules and maintains system-wide state."""

    def __init__(
        self,
        crew_count: int = 10,
        energy: EnergyModule | None = None,
        water: WaterModule | None = None,
        air: AirModule | None = None,
        inventory: InventoryModule | None = None,
        equipment: EquipmentModule | None = None,
        events: EventManager | None = None,
        goals: GoalManager | None = None,
        robots: RobotManager | None = None,
    ) -> None:
        self.crew_count = crew_count
        self.tick_count = 0
        self.energy = energy or EnergyModule()
        self.water = water or WaterModule()
        self.air = air or AirModule()
        self.inventory = inventory or InventoryModule()
        self.equipment = equipment or EquipmentModule()
        self.events = events or EventManager()
        self.goals = goals or GoalManager()
        self.robots = robots or RobotManager()
        self.alerts: list[Alert] = []

    @property
    def modules(self) -> dict[str, BaseModule]:
        return {
            "energy": self.energy,
            "water": self.water,
            "air": self.air,
            "inventory": self.inventory,
            "equipment": self.equipment,
            "events": self.events,
            "goals": self.goals,
            "robots": self.robots,
        }

    # ── Snapshot ──────────────────────────────

    def snapshot(self) -> SystemStatus:
        """Build a SystemStatus from current module states."""
        # Count crises resolved from event manager history
        resolved_crises = sum(
            1 for e in self.events.resolved_events
            if e.event_type.value == "crisis" and e.resolved
        )
        game_state = GameState(
            pending_events=self.events.pending_events,
            resolved_events=self.events.resolved_events[-50:],
            goals=self.goals.goals,
            crew_morale=int(max(0, min(100, getattr(self, '_crew_morale', 80)))),
            total_crises_resolved=resolved_crises,
            total_crises=resolved_crises + len(
                [e for e in self.events.resolved_events + self.events.pending_events
                 if e.event_type.value == "crisis"]
            ),
            robot_fleet=self.robots.fleet,
            landing_ships=self.robots._landing_ships,
            landing_log=self.robots._landing_log,
        )
        system = SystemStatus(
            tick_count=self.tick_count,
            crew_count=self.crew_count,
            energy=self.energy.state if isinstance(self.energy.state, EnergyState) else EnergyState(),
            water=self.water.state if isinstance(self.water.state, WaterState) else WaterState(),
            air=self.air.state if isinstance(self.air.state, AirState) else AirState(),
            inventory=self.inventory.state if isinstance(self.inventory.state, InventoryState) else InventoryState(),
            equipment=self.equipment.state if isinstance(self.equipment.state, EquipmentState) else EquipmentState(),
            alerts=self.alerts[-50:],
            game_state=game_state,
        )
        return system

    def _collect_alerts(self) -> None:
        """Gather alerts from all modules."""
        for name, mod in self.modules.items():
            for alert in mod.alerts:
                self.alerts.append(alert)
        if len(self.alerts) > 500:
            self.alerts = self.alerts[-500:]

    def _apply_event_effects(self, result: dict) -> None:
        """Apply the resource/morale effects from a resolved event."""
        effects = result.get("effects", {})
        for key, val in effects.items():
            if key == "energy":
                # Deduct from consumption to simulate boost
                pass  # Energy module handles this in next tick
            elif key == "water":
                # Boost or reduce water production
                pass
            elif key == "air":
                pass
            elif key == "equipment":
                # Repair some equipment degradation
                for eq in self.equipment.equipment.values():
                    eq.degradation_pct = max(0, eq.degradation_pct - val)

        # Apply inventory effects
        inv_effects = result.get("inventory_effects", {})
        for item_id, delta in inv_effects.items():
            self.inventory.adjust(item_id, -abs(delta), "event_consumption")

        # Apply morale
        morale_delta = result.get("morale_delta", 0)
        self._crew_morale = max(0, min(100, getattr(self, "_crew_morale", 80) + morale_delta))

    # ── Tick ──────────────────────────────────

    def tick(self, hours: float = TICK_DEFAULT_HOURS) -> SystemStatus:
        """Advance the simulation by *hours*."""
        self.tick_count += 1
        partial = self.snapshot()
        self._crew_morale = getattr(self, "_crew_morale", 80)

        # Core modules
        self.energy.update(hours, partial)
        self.water.update(hours, partial)
        self.air.update(hours, partial)
        self.inventory.update(hours, partial)
        self.equipment.update(hours, partial)

        # Robots, events, and goals (after core so they see current state)
        self.robots.update(hours, partial)
        self.events.update(hours, partial)
        self.goals.update(hours, partial)

        # Passive morale change
        status = partial.overall_status
        if status == ModuleStatus.CRITICAL:
            self._crew_morale = max(0, self._crew_morale - 0.5)
        elif status == ModuleStatus.DEGRADED:
            self._crew_morale = max(0, self._crew_morale - 0.1)
        elif status == ModuleStatus.NOMINAL and self._crew_morale < 80:
            self._crew_morale = min(100, self._crew_morale + 0.05)

        self._collect_alerts()
        return self.snapshot()

    def tick_n(self, n: int, hours_per_tick: float = TICK_DEFAULT_HOURS) -> list[SystemStatus]:
        """Advance *n* ticks and return snapshots."""
        snapshots = []
        for _ in range(n):
            snapshots.append(self.tick(hours_per_tick))
        return snapshots

    # ── Event decision helper ─────────────────

    def resolve_event(self, event_id: str, option_id: str) -> dict | None:
        """Resolve a pending event with player decision."""
        result = self.events.resolve_event(event_id, option_id)
        if result:
            self._apply_event_effects(result)

            # Track crisis success streak for goal evaluation
            if result.get("succeeded", False):
                self._crisis_success_streak = getattr(self, "_crisis_success_streak", 0) + 1
            else:
                self._crisis_success_streak = 0
        return result


