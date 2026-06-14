"""Tests for the Goal system."""

import pytest
from core.goals import GoalManager, GOAL_TEMPLATES
from core.engine import SimulationEngine
from models import Goal, GoalCondition, GoalCategory, GoalStatus, SystemStatus


class TestGoalManager:
    def test_initial_goals_loaded(self):
        gm = GoalManager()
        assert len(gm.goals) == len(GOAL_TEMPLATES)
        assert all(g.status == GoalStatus.ACTIVE for g in gm.goals)

    def test_add_custom_goal(self):
        gm = GoalManager()
        goal = Goal(
            id="custom-1", title="Test Goal", description="A test",
            category=GoalCategory.CUSTOM,
            conditions=[GoalCondition(metric="tick_count", operator=">=", value=10)],
        )
        gm.add_goal(goal)
        assert len(gm.goals) == len(GOAL_TEMPLATES) + 1

    def test_goal_progress_tracking(self):
        gm = GoalManager()
        goal = Goal(
            id="prog-1", title="Progress Test",
            category=GoalCategory.CUSTOM,
            conditions=[GoalCondition(metric="tick_count", operator=">=", value=100)],
        )
        gm.add_goal(goal)

        from models import SystemStatus
        ss = SystemStatus(tick_count=50)
        gm.update(1.0, ss)
        assert goal.progress_pct == 50.0
        assert goal.status == GoalStatus.ACTIVE

    def test_goal_completion(self):
        gm = GoalManager()
        goal = Goal(
            id="comp-1", title="Complete Test",
            category=GoalCategory.CUSTOM,
            conditions=[GoalCondition(metric="tick_count", operator=">=", value=5)],
            reward_effects={"morale": 10},
        )
        gm.add_goal(goal)

        ss = SystemStatus(tick_count=10)
        gm.update(1.0, ss)
        assert goal.status == GoalStatus.COMPLETED
        assert goal.completed_tick == 10
        assert goal.progress_pct >= 100.0

    def test_goal_deadline(self):
        gm = GoalManager()
        goal = Goal(
            id="dead-1", title="Deadline Test",
            category=GoalCategory.CUSTOM,
            conditions=[GoalCondition(metric="tick_count", operator=">=", value=100)],
            deadline_ticks=50,
        )
        gm.add_goal(goal)

        ss = SystemStatus(tick_count=100)
        gm.update(1.0, ss)
        assert goal.status == GoalStatus.FAILED
        assert "Deadline" in goal.failure_reason

    def test_get_metric_values(self):
        gm = GoalManager()
        ss = SystemStatus(tick_count=42, crew_count=10)
        assert gm._get_metric_value(ss, "tick_count") == 42
        assert gm._get_metric_value(ss, "crew_count") == 10

    def test_energy_storage_pct(self):
        gm = GoalManager()
        ss = SystemStatus()
        ss.energy.storage_capacity_kwh = 300.0
        ss.energy.current_storage_kwh = 150.0
        assert abs(gm._get_metric_value(ss, "energy_storage_pct") - 50.0) < 0.01

    def test_water_storage_pct(self):
        gm = GoalManager()
        ss = SystemStatus()
        ss.water.total_storage_l = 10000.0
        ss.water.total_stored_l = 7500.0
        assert abs(gm._get_metric_value(ss, "water_storage_pct") - 75.0) < 0.01

    def test_goal_status_counts(self):
        gm = GoalManager()
        status = gm.get_status()
        assert status["active_count"] == len(GOAL_TEMPLATES)
        assert status["completed_count"] == 0
        assert status["failed_count"] == 0

    def test_condition_evaluation(self):
        gm = GoalManager()
        c = GoalCondition(metric="test", operator=">=", value=50)
        assert gm._evaluate_condition(c, 75)
        assert not gm._evaluate_condition(c, 25)
        assert gm._evaluate_condition(c, 50)
