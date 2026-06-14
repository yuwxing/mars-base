"""Tests for the Energy module."""

import pytest
from core.energy import EnergyModule
from core.engine import SimulationEngine
from models import PowerSource, PowerSourceType, ModuleStatus
from data.seed import create_power_sources


class TestPowerSource:
    def test_available_output_no_degradation(self):
        ps = PowerSource(id="t1", name="Test", source_type=PowerSourceType.SOLAR_PANEL,
                         rated_capacity_kw=100.0)
        assert ps.available_output_kw() == 100.0

    def test_available_output_with_degradation(self):
        ps = PowerSource(id="t1", name="Test", source_type=PowerSourceType.NUCLEAR_RTG,
                         rated_capacity_kw=100.0, degradation_pct=20.0)
        assert abs(ps.available_output_kw() - 80.0) < 0.01

    def test_battery_charge_and_discharge(self):
        bat = PowerSource(id="bat", name="Battery", source_type=PowerSourceType.BATTERY,
                          rated_capacity_kw=10, battery_capacity_kwh=100, battery_current_kwh=0)
        excess = bat.charge_battery(60)
        assert excess == 0
        assert bat.battery_current_kwh == 60

        short = bat.discharge_battery(30)
        assert short == 0
        assert bat.battery_current_kwh == 30

    def test_battery_overflow(self):
        bat = PowerSource(id="bat", name="Battery", source_type=PowerSourceType.BATTERY,
                          rated_capacity_kw=10, battery_capacity_kwh=100, battery_current_kwh=90)
        excess = bat.charge_battery(20)
        assert excess == 10  # 10 couldn't be stored
        assert bat.battery_current_kwh == 100

    def test_battery_underflow(self):
        bat = PowerSource(id="bat", name="Battery", source_type=PowerSourceType.BATTERY,
                          rated_capacity_kw=10, battery_capacity_kwh=100, battery_current_kwh=20)
        short = bat.discharge_battery(50)
        assert short == 30  # 30 shortfall
        assert bat.battery_current_kwh == 0


class TestEnergyModule:
    def test_initial_state(self):
        em = EnergyModule(create_power_sources())
        assert len(em.sources) == 6
        assert em.state.module_status == ModuleStatus.NOMINAL

    def test_production_varied(self):
        em = EnergyModule()
        em.add_source(PowerSource(id="s1", name="Solar", source_type=PowerSourceType.SOLAR_PANEL,
                                  rated_capacity_kw=50.0))
        em.add_source(PowerSource(id="n1", name="RTG", source_type=PowerSourceType.NUCLEAR_RTG,
                                  rated_capacity_kw=15.0))
        from models import SystemStatus
        sys_st = SystemStatus(crew_count=10)
        em.update(1.0, sys_st)
        assert em.state.total_production_kw > 0
        # RTG should be nearly constant
        rtg = [s for s in em.sources if s.source_type == PowerSourceType.NUCLEAR_RTG][0]
        assert rtg.current_output_kw > 10.0

    def test_battery_cycling(self):
        em = EnergyModule()
        em.add_source(PowerSource(id="bat", name="Battery Bank", source_type=PowerSourceType.BATTERY,
                                  rated_capacity_kw=100, battery_capacity_kwh=500, battery_current_kwh=250))
        # With no production, battery must supply demand
        from models import SystemStatus
        sys_st = SystemStatus(crew_count=10)
        em.update(1.0, sys_st)
        assert em.state.current_storage_kwh < 250  # battery discharged

    def test_add_source(self):
        em = EnergyModule()
        src = PowerSource(id="new", name="New RTG", source_type=PowerSourceType.NUCLEAR_RTG,
                          rated_capacity_kw=25.0)
        em.add_source(src)
        assert len(em.sources) == 1
        assert em.sources[0].name == "New RTG"

    def test_offline_source_no_output(self):
        em = EnergyModule()
        em.add_source(PowerSource(id="off", name="Offline", source_type=PowerSourceType.FUEL_CELL,
                                  rated_capacity_kw=50.0, status=ModuleStatus.OFFLINE))
        from models import SystemStatus
        em.update(1.0, SystemStatus(crew_count=10))
        assert em.state.total_production_kw == 0
