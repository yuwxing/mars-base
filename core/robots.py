"""Robot Manager — Optimus fleet management, task scheduling, charging."""

from __future__ import annotations

import uuid
import random
from models import (
    Robot, RobotClass, RobotTaskType, RobotFleet, LandingShip,
    ModuleStatus, AlertLevel, SystemStatus,
)
from core import BaseModule


def create_default_fleet() -> list[Robot]:
    """Create the initial robot fleet for the base."""
    return [
        Robot(id="opt-01", name="Optimus-Alpha", model=RobotClass.OPTIMUS_GEN2,
              specialization=["maintenance", "cargo", "inspection"]),
        Robot(id="opt-02", name="Optimus-Beta", model=RobotClass.OPTIMUS_GEN2,
              specialization=["maintenance", "construction"]),
        Robot(id="opt-03", name="Optimus-Gamma", model=RobotClass.OPTIMUS_CARGO,
              battery_capacity_kwh=80.0, battery_kwh=80.0,
              specialization=["cargo", "construction"]),
        Robot(id="opt-04", name="Optimus-Delta", model=RobotClass.OPTIMUS_EVA,
              battery_capacity_kwh=50.0, battery_kwh=45.0,
              specialization=["eva", "inspection"]),
    ]


class RobotManager(BaseModule):
    """Manages Optimus robot fleet — charging, tasking, degradation."""

    def __init__(self, robots: list[Robot] | None = None) -> None:
        super().__init__()
        self.fleet = RobotFleet(robots=robots or create_default_fleet())
        self._landing_ships: list[LandingShip] = []
        self._landing_log: list[LandingShip] = []

    @property
    def robots(self) -> list[Robot]:
        return self.fleet.robots

    def get_robot(self, robot_id: str) -> Robot | None:
        for r in self.robots:
            if r.id == robot_id:
                return r
        return None

    def assign_task(self, robot_id: str, task: RobotTaskType) -> bool:
        robot = self.get_robot(robot_id)
        if not robot:
            return False
        if robot.status in (ModuleStatus.CRITICAL, ModuleStatus.OFFLINE):
            return False
        if robot.needs_charge and task != RobotTaskType.CHARGING:
            return False
        robot.task = task
        robot.task_progress_pct = 0.0
        return True

    def send_to_charge(self, robot_id: str) -> bool:
        return self.assign_task(robot_id, RobotTaskType.CHARGING)

    # ── Tick logic ────────────────────────────

    def update(self, hours: float, system: SystemStatus) -> None:
        self.reset_alerts()
        total_charge_kw = 0.0

        for robot in self.robots:
            if robot.status == ModuleStatus.OFFLINE:
                continue

            # Accumulate runtime
            if robot.task not in (RobotTaskType.IDLE, RobotTaskType.CHARGING):
                robot.runtime_hours += hours

            # Degradation
            if robot.task not in (RobotTaskType.IDLE, RobotTaskType.CHARGING):
                robot.degradation_pct = min(100.0, robot.degradation_pct + hours * 0.005)

            # Task progress
            if robot.task not in (RobotTaskType.IDLE, RobotTaskType.CHARGING):
                robot.task_progress_pct = min(100.0, robot.task_progress_pct + hours * 5.0)
                robot.battery_kwh -= hours * 0.8  # discharge while working
                if robot.task_progress_pct >= 100.0:
                    self.fleet.total_tasks_completed += 1
                    robot.task = RobotTaskType.IDLE
                    robot.task_progress_pct = 0.0

            # Charging
            elif robot.task == RobotTaskType.CHARGING:
                charge_rate = 2.0 * hours  # 2 kW charging rate
                space = robot.battery_capacity_kwh - robot.battery_kwh
                delta = min(space, charge_rate)
                robot.battery_kwh += delta
                total_charge_kw += delta / max(1, hours)
                if robot.battery_pct >= 95.0:
                    robot.task = RobotTaskType.IDLE

            # Auto-charge if critically low
            if robot.battery_pct < 5.0 and robot.task not in (RobotTaskType.CHARGING, RobotTaskType.IDLE):
                robot.task = RobotTaskType.CHARGING
                self._warn("robots", f"{robot.name} auto-switched to charging (battery: {robot.battery_pct:.0f}%)")

            # Health check
            if robot.degradation_pct > 85:
                robot.status = ModuleStatus.DEGRADED
                self._warn("robots", f"{robot.name} health critical ({robot.health_pct:.0f}%)", AlertLevel.WARNING)
            if robot.needs_maintenance and robot.status == ModuleStatus.NOMINAL:
                self._warn("robots", f"{robot.name} maintenance due ({robot.runtime_hours:.0f}h)", AlertLevel.INFO)

        self.fleet.charging_demand_kw = total_charge_kw

        # Track landing ships
        self._landing_ships = list(system.game_state.landing_ships) if hasattr(system, "game_state") else []
        self._landing_log = list(system.game_state.landing_log) if hasattr(system, "game_state") else []

    def get_status(self) -> dict:
        return {
            "fleet": [r.model_dump(mode="json") for r in self.robots],
            "active": len(self.fleet.active_robots),
            "idle": len(self.fleet.idle_robots),
            "charging": sum(1 for r in self.robots if r.task == RobotTaskType.CHARGING),
            "charging_demand_kw": self.fleet.charging_demand_kw,
            "total_tasks_completed": self.fleet.total_tasks_completed,
        }
