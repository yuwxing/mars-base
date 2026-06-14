"""Air / atmosphere module — O2 generation, CO2 scrubbing, pressure control."""

from __future__ import annotations

import math
import random
from models import (
    AirState, ModuleStatus, AlertLevel, SystemStatus,
)
from core import BaseModule


# Per-crew metabolic rates (ISS data)
CREW_O2_KG_PER_DAY = 0.84       # kg O₂ consumed / person / day
CREW_CO2_KG_PER_DAY = 1.0       # kg CO₂ produced / person / day
CREW_HEAT_W = 100               # sensible heat per person (W)
CREW_H2O_VAPOUR_KG_PER_DAY = 1.8  # water vapour from respiration


class AirModule(BaseModule):
    """Manages atmosphere composition, O₂ generation, CO₂ removal, pressure."""

    def __init__(self, cabin_volume_m3: float = 500.0) -> None:
        super().__init__()
        self.state = AirState(cabin_volume_m3=cabin_volume_m3)

    # ── O₂ generation (electrolysis / MOXIE) ───

    def _produce_o2(self, hours: float, power_available: bool) -> float:
        """Produce O₂ in grams. Returns g O₂."""
        if not power_available:
            return 0.0
        # MOXIE-like: ~10 g/h nominal; scale up for base
        base_rate_g_per_h = 300.0  # g/h for 10-100 crew
        efficiency = random.uniform(0.88, 1.0)
        produced_g = base_rate_g_per_h * hours * efficiency
        self.state.o2_production_rate_g_per_h = produced_g / max(1, hours)
        return produced_g

    # ── CO₂ scrubbing ─────────────────────────

    def _scrub_co2(self, hours: float, co2_level_g: float, power_available: bool) -> float:
        """Remove CO₂. Returns grams removed."""
        if not power_available:
            return 0.0
        # Zeolite / amine system: up to 400 g/h
        max_rate_g_per_h = 400.0
        removed = min(co2_level_g, max_rate_g_per_h * hours * random.uniform(0.90, 1.0))
        self.state.co2_scrub_rate_g_per_h = removed / max(1, hours)
        return removed

    # ── Gas mass calculations ─────────────────

    def _o2_mass_g(self) -> float:
        """Mass of O₂ in cabin air (g)."""
        # Ideal gas: PV = nRT
        # O2 density at 101.3 kPa, 21°C ≈ 1.33 kg/m³ for pure O2
        # At 21%: 0.21 * 1.33 = 0.279 kg/m³ = 279 g/m³
        o2_density_g_m3 = 279.0  # at STD
        return o2_density_g_m3 * self.state.cabin_volume_m3

    def _co2_mass_g(self) -> float:
        """Mass of CO₂ in cabin air (g)."""
        # CO2 density at 101.3 kPa, 21°C ≈ 1.84 kg/m³ for pure
        # At 0.04%: 0.0004 * 1.84 = 0.000736 kg/m³ = 0.736 g/m³
        # We'll track based on percentage
        co2_density_at_1pct = 18.4  # g/m³ at 1% CO2
        return co2_density_at_1pct * (self.state.co2_pct / 1.0) * self.state.cabin_volume_m3

    def _pct_to_mass_g(self, pct: float, molar_mass: float) -> float:
        """Convert volume % to mass in grams for a gas in the cabin."""
        # At STP: 1 m³ holds ~44.6 mol of ideal gas
        total_mol = self.state.cabin_volume_m3 * 44.6
        gas_mol = total_mol * pct / 100.0
        return gas_mol * molar_mass

    def _mass_g_to_pct(self, mass_g: float, molar_mass: float) -> float:
        """Convert mass in grams to volume % for a gas in the cabin."""
        total_mol = self.state.cabin_volume_m3 * 44.6
        gas_mol = mass_g / molar_mass
        return gas_mol / total_mol * 100.0 if total_mol > 0 else 0.0

    # ── Main update ───────────────────────────

    def update(self, hours: float, system: SystemStatus) -> None:
        self.reset_alerts()
        crew = system.crew_count

        # Check if power is adequate
        power_ok = system.energy.total_production_kw > 15.0

        # 1. Crew metabolism
        o2_consumed_g = CREW_O2_KG_PER_DAY * 1000 * crew * hours / 24.0
        co2_produced_g = CREW_CO2_KG_PER_DAY * 1000 * crew * hours / 24.0
        vapour_g = CREW_H2O_VAPOUR_KG_PER_DAY * 1000 * crew * hours / 24.0

        # Current gas masses
        curr_o2_g = self._pct_to_mass_g(self.state.oxygen_pct, 32.0)
        curr_co2_g = self._pct_to_mass_g(self.state.co2_pct, 44.0)

        # 2. O₂ production
        o2_produced_g = self._produce_o2(hours, power_ok)

        # 3. CO₂ scrubbing
        co2_removed_g = self._scrub_co2(hours, curr_co2_g + co2_produced_g, power_ok)

        # 4. Update O₂
        new_o2_g = curr_o2_g - o2_consumed_g + o2_produced_g
        new_o2_g = max(new_o2_g, self._pct_to_mass_g(12.0, 32.0))  # safety floor
        self.state.oxygen_pct = self._mass_g_to_pct(new_o2_g, 32.0)

        # 5. Update CO₂
        new_co2_g = curr_co2_g + co2_produced_g - co2_removed_g
        new_co2_g = max(new_co2_g, 0.0)
        self.state.co2_pct = self._mass_g_to_pct(new_co2_g, 44.0)

        # 6. Pressure — leakage
        leak = self.state.leakage_rate_pct_per_day / 100.0 * hours / 24.0
        self.state.pressure_kpa *= (1.0 - leak)
        # Re-pressurize if too low (use stored N2)
        if self.state.pressure_kpa < 99.0:
            self.state.pressure_kpa = min(101.3, self.state.pressure_kpa + 0.2 * hours)

        # 7. Humidity
        humidity_change = (vapour_g / 1000) * 0.5  # rough humidity delta
        self.state.humidity_pct = min(100.0, max(10.0, self.state.humidity_pct + humidity_change * hours / 24.0))

        # 8. Temperature (simplified)
        heat_load = CREW_HEAT_W * crew + 5000  # equipment heat (W)
        temp_delta = heat_load * hours / 10000  # rough thermal model
        # HVAC cooling
        if power_ok:
            temp_delta -= 1.5 * hours
        self.state.temperature_c += temp_delta
        self.state.temperature_c = max(15.0, min(30.0, self.state.temperature_c))

        # 9. Air quality index
        aqi = 100.0
        if self.state.co2_pct > 0.5:
            aqi -= (self.state.co2_pct - 0.5) * 20
        if self.state.oxygen_pct < 19.5:
            aqi -= (19.5 - self.state.oxygen_pct) * 10
        self.state.air_quality_index = max(0.0, aqi)

        # 10. Alerts
        if self.state.co2_pct > 0.8:
            self._warn("air", f"CO₂ level critical: {self.state.co2_pct:.2f}%", AlertLevel.CRITICAL)
            self.state.module_status = ModuleStatus.CRITICAL
        elif self.state.co2_pct > 0.3:
            self._warn("air", f"CO₂ level elevated: {self.state.co2_pct:.2f}%", AlertLevel.WARNING)
            self.state.module_status = ModuleStatus.DEGRADED
        elif self.state.oxygen_pct < 18.0:
            self._warn("air", f"O₂ level critical: {self.state.oxygen_pct:.1f}%", AlertLevel.CRITICAL)
            self.state.module_status = ModuleStatus.CRITICAL
        elif self.state.oxygen_pct < 19.5:
            self._warn("air", f"O₂ level low: {self.state.oxygen_pct:.1f}%", AlertLevel.WARNING)
            self.state.module_status = ModuleStatus.DEGRADED
        elif self.state.air_quality_index < 60:
            self._warn("air", f"Air quality degraded: AQI={self.state.air_quality_index:.0f}", AlertLevel.WARNING)
            self.state.module_status = ModuleStatus.DEGRADED
        else:
            self.state.module_status = ModuleStatus.NOMINAL

        if self.state.pressure_kpa < 95.0:
            self._warn("air", f"Cabin pressure low: {self.state.pressure_kpa:.1f} kPa", AlertLevel.CRITICAL)

    def get_status(self) -> dict:
        return self.state.model_dump()
