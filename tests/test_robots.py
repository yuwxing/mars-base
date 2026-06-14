"""Tests for Optimus Robot system."""

import pytest
from core.robots import RobotManager, RobotTaskType, create_default_fleet
from models import Robot, RobotClass, ModuleStatus, SystemStatus


class TestRobot:
    def test_battery_pct(self):
        r = Robot(id="t1", name="Test", battery_kwh=30.0, battery_capacity_kwh=60.0)
        assert r.battery_pct == 50.0

    def test_needs_charge(self):
        r = Robot(id="t1", name="Test", battery_kwh=5.0, battery_capacity_kwh=60.0)
        assert r.needs_charge

    def test_full_battery_no_charge_needed(self):
        r = Robot(id="t1", name="Test", battery_kwh=50.0, battery_capacity_kwh=60.0)
        assert not r.needs_charge

    def test_health_pct(self):
        r = Robot(id="t1", name="Test", degradation_pct=25.0)
        assert r.health_pct == 75.0

    def test_needs_maintenance(self):
        r = Robot(id="t1", name="Test", runtime_hours=1200, maintenance_interval_hours=1000)
        assert r.needs_maintenance

    def test_not_needs_maintenance(self):
        r = Robot(id="t1", name="Test", runtime_hours=500, maintenance_interval_hours=1000)
        assert not r.needs_maintenance


class TestRobotManager:
    def test_initial_fleet(self):
        rm = RobotManager()
        assert len(rm.robots) == 4

    def test_default_fleet_sizes(self):
        fleet = create_default_fleet()
        assert len(fleet) == 4

    def test_get_robot_found(self):
        rm = RobotManager()
        r = rm.get_robot("opt-01")
        assert r is not None
        assert r.name == "Optimus-Alpha"

    def test_get_robot_not_found(self):
        rm = RobotManager()
        assert rm.get_robot("no-such") is None

    def test_assign_task(self):
        rm = RobotManager()
        ok = rm.assign_task("opt-01", RobotTaskType.INSPECTION)
        assert ok
        robot = rm.get_robot("opt-01")
        assert robot.task == RobotTaskType.INSPECTION
        assert robot.task_progress_pct == 0.0

    def test_assign_task_to_offline(self):
        rm = RobotManager()
        rm.get_robot("opt-01").status = ModuleStatus.OFFLINE
        ok = rm.assign_task("opt-01", RobotTaskType.CARGO)
        assert not ok

    def test_send_to_charge(self):
        rm = RobotManager()
        ok = rm.send_to_charge("opt-02")
        assert ok
        assert rm.get_robot("opt-02").task == RobotTaskType.CHARGING

    def test_runtime_accumulation(self):
        rm = RobotManager()
        rm.assign_task("opt-01", RobotTaskType.INSPECTION)
        ss = SystemStatus(crew_count=10)
        rm.update(10.0, ss)
        assert rm.get_robot("opt-01").runtime_hours == 10.0

    def test_battery_discharge_while_working(self):
        rm = RobotManager()
        r = rm.get_robot("opt-01")
        initial = r.battery_kwh
        rm.assign_task("opt-01", RobotTaskType.MAINTENANCE)
        ss = SystemStatus(crew_count=10)
        rm.update(5.0, ss)
        assert r.battery_kwh < initial

    def test_charging_increases_battery(self):
        rm = RobotManager()
        r = rm.get_robot("opt-03")
        r.battery_kwh = 10.0
        rm.send_to_charge("opt-03")
        ss = SystemStatus(crew_count=10)
        rm.update(5.0, ss)
        assert r.battery_kwh > 10.0

    def test_task_completion(self):
        rm = RobotManager()
        rm.assign_task("opt-01", RobotTaskType.CARGO)
        assert rm.fleet.total_tasks_completed == 0
        ss = SystemStatus(crew_count=10)
        # Run enough ticks to complete the task (100/5 = 20 hours at 5%/h)
        for _ in range(25):
            rm.update(1.0, ss)
        assert rm.fleet.total_tasks_completed == 1
        assert rm.get_robot("opt-01").task == RobotTaskType.IDLE

    def test_idle_count(self):
        rm = RobotManager()
        ss = SystemStatus(crew_count=10)
        rm.update(1.0, ss)
        # All should be idle initially
        assert len(rm.fleet.idle_robots) == 4

    def test_robot_fleet_properties(self):
        f = create_default_fleet()
        from models import RobotFleet
        fleet = RobotFleet(robots=f)
        assert len(fleet.active_robots) == 4
        assert len(fleet.idle_robots) == 4
