"""Equipment maintenance module — tracking, scheduling, work orders."""

from __future__ import annotations

import uuid
import random
from datetime import datetime, timedelta
from models import (
    Equipment, MaintenanceRecord, EquipmentState,
    EquipmentCategory, ModuleStatus, AlertLevel,
    MaintenancePriority, SystemStatus,
)
from core import BaseModule


class EquipmentModule(BaseModule):
    """Tracks equipment health, schedules maintenance, records work orders."""

    def __init__(self, equipment_list: list[Equipment] | None = None) -> None:
        super().__init__()
        self.equipment: dict[str, Equipment] = {}
        self.maintenance_history: list[MaintenanceRecord] = []
        self.state = EquipmentState(maintenance_history=self.maintenance_history)
        if equipment_list:
            for eq in equipment_list:
                self.equipment[eq.id] = eq
        self._refresh_state()

    def _refresh_state(self) -> None:
        self.state.equipment_list = list(self.equipment.values())

    def add_equipment(self, eq: Equipment) -> None:
        self.equipment[eq.id] = eq
        self._refresh_state()

    def record_maintenance(
        self,
        equipment_id: str,
        description: str,
        technician: str = "auto",
        parts_used: list[str] | None = None,
        downtime_hours: float = 0.0,
        priority: MaintenancePriority = MaintenancePriority.ROUTINE,
    ) -> MaintenanceRecord | None:
        eq = self.equipment.get(equipment_id)
        if not eq:
            return None

        record = MaintenanceRecord(
            id=str(uuid.uuid4()),
            equipment_id=equipment_id,
            description=description,
            technician=technician,
            parts_used=parts_used or [],
            downtime_hours=downtime_hours,
            priority=priority,
        )

        # Reset maintenance state
        eq.last_maintenance = datetime.now()
        eq.degradation_pct = max(0.0, eq.degradation_pct - 30.0)  # restore some health
        eq.status = ModuleStatus.NOMINAL

        self.maintenance_history.append(record)
        self.state.maintenance_history = self.maintenance_history
        self._refresh_state()
        return record

    def set_status(self, equipment_id: str, status: ModuleStatus) -> bool:
        eq = self.equipment.get(equipment_id)
        if not eq:
            return False
        eq.status = status
        self._refresh_state()
        return True

    # ── Degradation & failure simulation ──────

    def _tick_degradation(self, hours: float) -> None:
        for eq in self.equipment.values():
            if eq.status == ModuleStatus.OFFLINE:
                continue

            # Accumulate runtime
            eq.runtime_hours += hours

            # Degradation: faster post-maintenance-interval
            base_degrade = hours * random.uniform(0.002, 0.008)
            if eq.runtime_hours > eq.maintenance_interval_hours:
                base_degrade *= 3.0  # accelerates when overdue

            eq.degradation_pct = min(100.0, eq.degradation_pct + base_degrade)

            # Random failure chance (low)
            if eq.degradation_pct > 85 and random.random() < 0.01 * hours:
                eq.status = ModuleStatus.CRITICAL
            elif eq.degradation_pct > 95 and random.random() < 0.02 * hours:
                eq.status = ModuleStatus.OFFLINE

            # Automatic critical alert if over threshold
            if eq.degradation_pct > 80 and eq.status == ModuleStatus.NOMINAL:
                eq.status = ModuleStatus.DEGRADED

    def _auto_schedule_maintenance(self) -> None:
        """Auto-perform routine maintenance on overdue equipment."""
        for eq in self.equipment.values():
            if eq.maintenance_overdue and eq.status != ModuleStatus.OFFLINE:
                # Simple auto-maintenance
                self.record_maintenance(
                    equipment_id=eq.id,
                    description=f"Auto-scheduled maintenance (interval: {eq.maintenance_interval_hours:.0f}h)",
                    technician="auto",
                    downtime_hours=1.0,
                    priority=MaintenancePriority.ROUTINE,
                )

    # ── Main loop ─────────────────────────────

    def update(self, hours: float, system: SystemStatus) -> None:
        self.reset_alerts()
        self._tick_degradation(hours)

        # Auto-maintenance for overdue equipment (probabilistic)
        if random.random() < 0.1:  # 10% chance per tick to trigger auto-maint
            self._auto_schedule_maintenance()

        # Alerts
        for eq in self.equipment.values():
            if eq.status == ModuleStatus.CRITICAL:
                self._warn(
                    "equipment",
                    f"Equipment critical: {eq.name} (health {eq.health_pct:.0f}%)",
                    AlertLevel.CRITICAL,
                )
            elif eq.status == ModuleStatus.OFFLINE:
                self._warn(
                    "equipment",
                    f"Equipment offline: {eq.name}",
                    AlertLevel.CRITICAL,
                )
            elif eq.maintenance_overdue and eq.status == ModuleStatus.NOMINAL:
                self._warn(
                    "equipment",
                    f"Maintenance overdue: {eq.name} ({eq.runtime_hours:.0f}h since last)",
                    AlertLevel.WARNING,
                )

        overdue = self.state.overdue_count
        if overdue > 3:
            self.state.module_status = ModuleStatus.CRITICAL
        elif overdue > 0:
            self.state.module_status = ModuleStatus.DEGRADED
        else:
            self.state.module_status = ModuleStatus.NOMINAL

    def get_status(self) -> dict:
        return {
            "equipment_list": [e.model_dump() for e in self.equipment.values()],
            "maintenance_history": [r.model_dump() for r in self.maintenance_history[-100:]],
            "overdue_count": self.state.overdue_count,
            "offline_count": self.state.offline_count,
            "module_status": self.state.module_status.value,
        }
