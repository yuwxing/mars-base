"""Tests for the Water module."""

import pytest
from core.water import WaterModule
from models import WaterTank, WaterType, ModuleStatus, SystemStatus
from data.seed import create_water_tanks


class TestWaterTank:
    def test_fill_pct(self):
        tank = WaterTank(id="t1", name="Test", water_type=WaterType.POTABLE,
                         capacity_l=1000, current_volume_l=500)
        assert tank.fill_pct() == 50.0

    def test_fill_pct_empty_tank(self):
        tank = WaterTank(id="t1", name="Empty", water_type=WaterType.POTABLE,
                         capacity_l=0, current_volume_l=0)
        assert tank.fill_pct() == 0.0


class TestWaterModule:
    def test_initial_state(self):
        wm = WaterModule(create_water_tanks())
        assert len(wm.tanks) == 5
        assert wm.state.module_status == ModuleStatus.NOMINAL
        assert wm.state.total_stored_l > 0

    def test_add_tank(self):
        wm = WaterModule()
        tank = WaterTank(id="nt", name="New Tank", water_type=WaterType.POTABLE,
                         capacity_l=5000, current_volume_l=2500)
        wm.add_tank(tank)
        assert len(wm.tanks) == 1

    def test_production_and_consumption(self):
        wm = WaterModule(create_water_tanks())
        ss = SystemStatus(crew_count=10)
        wm.update(24.0, ss)
        # Should have positive production
        assert wm.state.production_rate_l_per_h > 0
        # Consumption should be reasonable
        assert wm.state.consumption_rate_l_per_h > 0

    def test_water_balance(self):
        wm = WaterModule(create_water_tanks())
        ss = SystemStatus(crew_count=10)
        initial_store = wm.state.total_stored_l
        wm.update(24.0, ss)
        # System should maintain or increase water over time
        final_store = wm.state.total_stored_l
        # ISRU + recycling should keep system stable
        assert final_store > 0

    def test_low_water_alert(self):
        # Start with almost empty tanks
        tanks = [
            WaterTank(id="low", name="Low Tank", water_type=WaterType.POTABLE,
                      capacity_l=10000, current_volume_l=200)
        ]
        wm = WaterModule(tanks)
        ss = SystemStatus(crew_count=50)
        wm.update(24.0, ss)
        # Should be degraded or critical
        assert wm.state.module_status in (ModuleStatus.DEGRADED, ModuleStatus.CRITICAL)

    def test_recycling_efficiency_tracking(self):
        wm = WaterModule(create_water_tanks())
        assert wm.state.recycling_efficiency_pct == 85.0

    def test_isru_toggle(self):
        wm = WaterModule(create_water_tanks())
        ss = SystemStatus(crew_count=10)
        wm.state.isru_active = False
        wm.update(24.0, ss)
        # Without ISRU, production comes only from condensate
        assert wm.state.production_rate_l_per_h < 20
