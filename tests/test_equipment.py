"""Tests for the Equipment / Maintenance module."""

import pytest
from core.equipment import EquipmentModule
from models import Equipment, EquipmentCategory, ModuleStatus, MaintenancePriority, SystemStatus
from datetime import datetime, timedelta


class TestEquipmentModule:
    def test_initial_state(self):
        eqm = EquipmentModule()
        assert eqm.state.overdue_count == 0
        assert eqm.state.offline_count == 0
        assert eqm.state.module_status == ModuleStatus.NOMINAL

    def test_add_equipment(self):
        eqm = EquipmentModule()
        eq = Equipment(id="eq1", name="Test Pump", category=EquipmentCategory.WATER,
                       model="P-100", maintenance_interval_hours=500)
        eqm.add_equipment(eq)
        assert len(eqm.equipment) == 1

    def test_runtime_accumulation(self):
        eqm = EquipmentModule()
        eq = Equipment(id="eq1", name="Test", category=EquipmentCategory.POWER,
                       runtime_hours=0, maintenance_interval_hours=500)
        eqm.add_equipment(eq)
        ss = SystemStatus(crew_count=10)
        eqm.update(100.0, ss)
        assert eq.runtime_hours == 100.0

    def test_maintenance_overdue_detection(self):
        eq = Equipment(id="eq1", name="Overdue Pump", category=EquipmentCategory.WATER,
                       runtime_hours=600, maintenance_interval_hours=500)
        assert eq.maintenance_overdue

    def test_not_overdue(self):
        eq = Equipment(id="eq1", name="Fine Pump", category=EquipmentCategory.WATER,
                       runtime_hours=400, maintenance_interval_hours=500)
        assert not eq.maintenance_overdue

    def test_record_maintenance(self):
        eqm = EquipmentModule()
        eq = Equipment(id="eq1", name="Gen", category=EquipmentCategory.POWER,
                       runtime_hours=1000, maintenance_interval_hours=500,
                       degradation_pct=45.0)
        eqm.add_equipment(eq)

        record = eqm.record_maintenance("eq1", "Routine check", "Alice",
                                        parts_used=["sp-001"], downtime_hours=2.0)
        assert record is not None
        assert record.equipment_id == "eq1"
        assert eq.degradation_pct < 45.0  # health restored
        assert eq.status == ModuleStatus.NOMINAL

    def test_record_maintenance_nonexistent(self):
        eqm = EquipmentModule()
        record = eqm.record_maintenance("no-such-id", "test")
        assert record is None

    def test_degradation_increases(self):
        eqm = EquipmentModule()
        eq = Equipment(id="eq1", name="Degrader", category=EquipmentCategory.POWER,
                       degradation_pct=0, runtime_hours=0, maintenance_interval_hours=500)
        eqm.add_equipment(eq)
        ss = SystemStatus(crew_count=10)
        eqm.update(200.0, ss)
        assert eq.degradation_pct > 0

    def test_health_pct(self):
        eq = Equipment(id="eq1", name="Test", category=EquipmentCategory.AIR,
                       degradation_pct=25.0)
        assert eq.health_pct == 75.0

    def test_lifetime_remaining(self):
        eq = Equipment(id="eq1", name="Test", category=EquipmentCategory.AIR,
                       estimated_lifetime_hours=50000, runtime_hours=12000)
        assert eq.lifetime_remaining_hours == 38000

    def test_set_status(self):
        eqm = EquipmentModule()
        eq = Equipment(id="eq1", name="Test", category=EquipmentCategory.COMMUNICATION)
        eqm.add_equipment(eq)
        ok = eqm.set_status("eq1", ModuleStatus.OFFLINE)
        assert ok
        assert eq.status == ModuleStatus.OFFLINE

    def test_set_status_nonexistent(self):
        eqm = EquipmentModule()
        ok = eqm.set_status("no-such", ModuleStatus.OFFLINE)
        assert not ok
