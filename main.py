"""Mars Base Resource Management System — Entry Point.

Usage:
    uvicorn main:app --reload --port 8000
    python main.py                  # runs a CLI simulation
"""

from __future__ import annotations

import sys
import json
import io

# Force UTF-8 for stdout
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")

from data.seed import (
    create_power_sources, create_water_tanks,
    create_inventory, create_equipment,
)
from core.energy import EnergyModule
from core.water import WaterModule
from core.air import AirModule
from core.inventory import InventoryModule
from core.equipment import EquipmentModule
from core.engine import SimulationEngine


def build_engine(crew: int = 10) -> SimulationEngine:
    return SimulationEngine(
        crew_count=crew,
        energy=EnergyModule(create_power_sources()),
        water=WaterModule(create_water_tanks()),
        air=AirModule(),
        inventory=InventoryModule(create_inventory()),
        equipment=EquipmentModule(create_equipment()),
    )


def cli_simulate(crew: int = 10, days: int = 7) -> None:
    """Run a headless CLI simulation and print summary."""
    sep = "=" * 60
    print(sep)
    print(f"  MARS BASE SIMULATION — {days} day(s), {crew} crew")
    print(sep)

    engine = build_engine(crew)
    hours = days * 24
    engine.tick_n(hours // 1, 1.0)

    status = engine.snapshot()
    s = status

    print(f"\n  Tick: {s.tick_count} | Crew: {s.crew_count} | Overall: {s.overall_status.value}")
    critical = sum(1 for a in engine.alerts if a.level.value == "critical")
    warnings = sum(1 for a in engine.alerts if a.level.value == "warning")
    print(f"  Alerts: total={len(engine.alerts)} critical={critical} warnings={warnings}")
    print()

    # Energy
    e = s.energy
    print(f"  [Energy]     prod={e.total_production_kw:.1f} kW  "
          f"cons={e.total_consumption_kw:.1f} kW  "
          f"stor={e.current_storage_kwh:.0f}/{e.storage_capacity_kwh:.0f} kWh  "
          f"grid={e.grid_frequency_hz:.1f} Hz  [{e.module_status.value}]")

    # Water
    w = s.water
    print(f"  [Water]      prod={w.production_rate_l_per_h:.1f} L/h  "
          f"cons={w.consumption_rate_l_per_h:.1f} L/h  "
          f"stor={w.total_stored_l:.0f}/{w.total_storage_l:.0f} L  "
          f"recycl={w.recycling_efficiency_pct:.0f}%  [{w.module_status.value}]")

    # Air
    a = s.air
    print(f"  [Air]        O2={a.oxygen_pct:.1f}%  CO2={a.co2_pct:.2f}%  "
          f"press={a.pressure_kpa:.1f} kPa  temp={a.temperature_c:.1f}C  "
          f"AQI={a.air_quality_index:.0f}  [{a.module_status.value}]")

    # Inventory
    inv = s.inventory
    print(f"  [Inventory]  {inv.total_item_count} items  "
          f"low={len(inv.low_stock_items)}  [{inv.module_status.value}]")

    # Equipment
    eq = s.equipment
    print(f"  [Equipment]  {len(eq.equipment_list)} units  "
          f"overdue={eq.overdue_count}  offline={eq.offline_count}  [{eq.module_status.value}]")

    # Events & Goals
    gs = s.game_state
    print(f"  [Events]     {len(gs.pending_events)} pending, {len(gs.resolved_events)} resolved  "
          f"morale={gs.crew_morale}/100")
    act = sum(1 for g in gs.goals if g.status.value == "active")
    comp = sum(1 for g in gs.goals if g.status.value == "completed")
    fail = sum(1 for g in gs.goals if g.status.value == "failed")
    print(f"  [Goals]      {act} active, {comp} completed, {fail} failed  "
          f"crises_resolved={gs.total_crises_resolved}")
    rf = gs.robot_fleet
    idle = sum(1 for r in rf.robots if r.task.value == "idle")
    working = sum(1 for r in rf.robots if r.task.value not in ("idle", "charging"))
    charging = sum(1 for r in rf.robots if r.task.value == "charging")
    print(f"  [Robots]     {len(rf.robots)} units  {working} working, {idle} idle, {charging} charging  "
          f"tasks_completed={rf.total_tasks_completed}")
    if gs.landing_ships:
        for s in gs.landing_ships:
            print(f"  [Landing]    {s.name} -- phase={s.phase}, payload={s.payload}, ETA={s.eta_ticks}t")

    print(f"\n{'~' * 60}")
    if engine.alerts:
        print("  RECENT ALERTS (last 10):")
        for a in engine.alerts[-10:]:
            print(f"    [{a.level.value.upper():>8}] {a.module:>10}: {a.message}")
    print(sep)
    print()


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="Mars Base Simulation")
    parser.add_argument("--crew", type=int, default=10, help="Crew size")
    parser.add_argument("--days", type=int, default=7, help="Simulation days")
    args = parser.parse_args()
    cli_simulate(args.crew, args.days)
