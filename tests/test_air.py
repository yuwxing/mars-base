"""Tests for the Air module."""

import pytest
from core.air import AirModule
from models import ModuleStatus, SystemStatus, EnergyState


class TestAirModule:
    def test_initial_state(self):
        am = AirModule()
        assert am.state.oxygen_pct == 21.0
        assert am.state.co2_pct == 0.04
        assert am.state.pressure_kpa == 101.3
        assert am.state.module_status == ModuleStatus.NOMINAL

    def test_o2_production(self):
        am = AirModule()
        ss = SystemStatus(crew_count=10)
        # Ensure power is available
        ss.energy.total_production_kw = 50.0
        am.update(1.0, ss)
        assert am.state.o2_production_rate_g_per_h > 0

    def test_o2_level_maintained(self):
        am = AirModule()
        ss = SystemStatus(crew_count=10)
        ss.energy.total_production_kw = 50.0
        am.update(24.0, ss)
        # O2 should remain in habitable range
        assert 18.0 <= am.state.oxygen_pct <= 25.0

    def test_co2_scrubbing(self):
        am = AirModule()
        ss = SystemStatus(crew_count=10)
        ss.energy.total_production_kw = 50.0
        am.update(1.0, ss)
        assert am.state.co2_scrub_rate_g_per_h > 0

    def test_co2_accumulation_without_power(self):
        am = AirModule()
        ss = SystemStatus(crew_count=50)
        # No power for scrubbing
        ss.energy.total_production_kw = 0.0
        # Run for several hours to see CO2 build-up
        for _ in range(48):
            am.update(1.0, ss)
        # CO2 should have increased
        assert am.state.co2_pct > 0.04

    def test_high_co2_alert(self):
        am = AirModule()
        ss = SystemStatus(crew_count=50)
        ss.energy.total_production_kw = 0.0
        # Run long enough to trigger CO2 alarm
        for _ in range(200):
            am.update(1.0, ss)
        assert am.state.co2_pct > 0.3

    def test_pressure_maintained(self):
        am = AirModule()
        ss = SystemStatus(crew_count=10)
        ss.energy.total_production_kw = 50.0
        # Run for 30 days
        for _ in range(30 * 24):
            am.update(1.0, ss)
        # Pressure should stay above 95 kPa (repressurization active)
        assert am.state.pressure_kpa > 95.0

    def test_air_quality_index(self):
        am = AirModule()
        assert am.state.air_quality_index == 100.0

    def test_temperature_regulation(self):
        am = AirModule()
        ss = SystemStatus(crew_count=10)
        ss.energy.total_production_kw = 50.0
        for _ in range(72):
            am.update(1.0, ss)
        # Temperature should stay within range
        assert 15.0 <= am.state.temperature_c <= 30.0
