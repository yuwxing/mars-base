"""Integration tests for the full simulation engine."""

import pytest
from core.engine import SimulationEngine
from core.energy import EnergyModule
from core.water import WaterModule
from core.air import AirModule
from core.inventory import InventoryModule
from core.equipment import EquipmentModule
from models import ModuleStatus
from data.seed import (
    create_power_sources, create_water_tanks,
    create_inventory, create_equipment,
)


def _build_engine(crew: int = 10) -> SimulationEngine:
    return SimulationEngine(
        crew_count=crew,
        energy=EnergyModule(create_power_sources()),
        water=WaterModule(create_water_tanks()),
        air=AirModule(),
        inventory=InventoryModule(create_inventory()),
        equipment=EquipmentModule(create_equipment()),
    )


class TestSimulationEngine:

    def test_initialization(self):
        eng = _build_engine(10)
        assert eng.crew_count == 10
        assert eng.tick_count == 0
        assert len(eng.modules) == 8

    def test_single_tick(self):
        eng = _build_engine(10)
        status = eng.tick(1.0)
        assert eng.tick_count == 1
        assert status.tick_count == 1
        assert status.overall_status in ModuleStatus
        assert status.crew_count == 10

    def test_multiple_ticks(self):
        eng = _build_engine(10)
        snapshots = eng.tick_n(24, 1.0)
        assert len(snapshots) == 24
        assert eng.tick_count == 24

    def test_one_day_simulation(self):
        eng = _build_engine(10)
        status = eng.tick(24.0)
        # All modules should be in some valid state
        assert status.energy.module_status in ModuleStatus
        assert status.water.module_status in ModuleStatus
        assert status.air.module_status in ModuleStatus
        assert status.inventory.module_status in ModuleStatus
        assert status.equipment.module_status in ModuleStatus

    def test_crew_scaling(self):
        eng_small = _build_engine(10)
        eng_large = _build_engine(80)

        s_small = eng_small.tick(24.0)
        s_large = eng_large.tick(24.0)

        # Larger crew should consume more water
        assert s_large.water.consumption_rate_l_per_h >= s_small.water.consumption_rate_l_per_h

    def test_alerts_generated(self):
        eng = _build_engine(80)  # large crew strains system
        eng.tick_n(48, 1.0)
        assert len(eng.alerts) > 0

    def test_system_status_serializable(self):
        eng = _build_engine(10)
        status = eng.tick(1.0)
        dumped = status.model_dump(mode="json")
        assert "energy" in dumped
        assert "water" in dumped
        assert "air" in dumped
        assert "inventory" in dumped
        assert "equipment" in dumped
        # overall_status is a @property, check it via model_dump extra fields
        assert status.overall_status is not None

    def test_long_run_stability(self):
        """7-day simulation should not crash and maintain livable conditions."""
        eng = _build_engine(10)
        # Run a week
        for _ in range(7 * 24):
            eng.tick(1.0)
        status = eng.snapshot()
        # O2 should still be breathable
        assert status.air.oxygen_pct >= 18.0
        # Should have water
        assert status.water.total_stored_l > 0
        # Should have inventory left
        assert status.inventory.total_item_count > 0

    def test_set_crew_during_simulation(self):
        eng = _build_engine(10)
        eng.tick(24.0)
        eng.crew_count = 50
        status = eng.tick(24.0)
        assert status.crew_count == 50
