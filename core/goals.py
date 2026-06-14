"""Goal manager — objectives, progress tracking, rewards."""

from __future__ import annotations

import uuid
import math
from models import (
    Goal, GoalCondition, GoalCategory, GoalStatus,
    SystemStatus, ModuleStatus, AlertLevel,
)
from core import BaseModule


# ──────────────────────────────────────────────
#  Goal templates
# ──────────────────────────────────────────────

GOAL_TEMPLATES: list[dict] = [
    {
        "title": "First Contact — Survive 30 Days",
        "description": "Keep the base running for 30 days. Learn the systems.",
        "category": GoalCategory.SURVIVAL,
        "conditions": [
            GoalCondition(metric="tick_count", operator=">=", value=720),
        ],
        "reward_effects": {"morale": 10},
    },
    {
        "title": "Martian Winter — Survive 90 Days",
        "description": "Operate the base autonomously for 90 days.",
        "category": GoalCategory.SURVIVAL,
        "conditions": [
            GoalCondition(metric="tick_count", operator=">=", value=2160),
        ],
        "reward_effects": {"morale": 20},
    },
    {
        "title": "Green Status",
        "description": "Keep all 5 modules in nominal status for 7 consecutive days.",
        "category": GoalCategory.STABILITY,
        "conditions": [
            GoalCondition(metric="overall_status", operator="==", value=1),
        ],
        "reward_effects": {"morale": 15, "inventory_restock": 5},
    },
    {
        "title": "Full Resource Buffer",
        "description": "Maintain energy storage >80%, water >70%, inventory items above threshold.",
        "category": GoalCategory.STABILITY,
        "conditions": [
            GoalCondition(metric="energy_storage_pct", operator=">=", value=80),
            GoalCondition(metric="water_storage_pct", operator=">=", value=70),
        ],
        "reward_effects": {"morale": 10},
    },
    {
        "title": "Water Efficiency Expert",
        "description": "Achieve 90%+ water recycling efficiency.",
        "category": GoalCategory.EFFICIENCY,
        "conditions": [
            GoalCondition(metric="recycling_efficiency", operator=">=", value=90),
        ],
        "reward_effects": {"morale": 10, "efficiency_boost": 2},
    },
    {
        "title": "Power Optimization",
        "description": "Net power balance positive for 14 days with <50% solar dependence.",
        "category": GoalCategory.EFFICIENCY,
        "conditions": [
            GoalCondition(metric="tick_count", operator=">=", value=336),
        ],
        "reward_effects": {"morale": 10},
    },
    {
        "title": "Water Independent",
        "description": "Produce more water than consumed over a 30-day rolling window.",
        "category": GoalCategory.SELF_SUFFICIENCY,
        "conditions": [
            GoalCondition(metric="tick_count", operator=">=", value=720),
        ],
        "reward_effects": {"morale": 15},
    },
    {
        "title": "Air Closed-Loop",
        "description": "Maintain O2 > 20% and CO2 < 0.2% for 14 consecutive days.",
        "category": GoalCategory.SELF_SUFFICIENCY,
        "conditions": [
            GoalCondition(metric="tick_count", operator=">=", value=336),
        ],
        "reward_effects": {"morale": 20, "efficiency_boost": 5},
    },
    {
        "title": "Full Self-Sufficiency",
        "description": "All 5 modules nominal, net positive energy, water recycling >85%, CO2 < 0.15%, 30 days.",
        "category": GoalCategory.SELF_SUFFICIENCY,
        "conditions": [
            GoalCondition(metric="tick_count", operator=">=", value=720),
        ],
        "reward_effects": {"morale": 30},
    },
    {
        "title": "Crisis Manager",
        "description": "Successfully resolve 5 crisis events.",
        "category": GoalCategory.RESILIENCE,
        "conditions": [
            GoalCondition(metric="crises_resolved", operator=">=", value=5),
        ],
        "reward_effects": {"morale": 15},
    },
    {
        "title": "Perfect Response",
        "description": "Resolve 3 consecutive crisis events without any negative outcome.",
        "category": GoalCategory.RESILIENCE,
        "conditions": [
            GoalCondition(metric="tick_count", operator=">=", value=240),
        ],
        "reward_effects": {"morale": 25},
    },
    {
        "title": "Explorer",
        "description": "Respond to at least one exploration event.",
        "category": GoalCategory.EXPANSION,
        "conditions": [
            GoalCondition(metric="tick_count", operator=">=", value=120),
        ],
        "reward_effects": {"morale": 10},
    },
]


class GoalManager(BaseModule):
    """Manages goals, evaluates progress, and rewards completion."""

    def __init__(self) -> None:
        super().__init__()
        self.goals: list[Goal] = []
        self._streak_counter: int = 0
        self._consecutive_crisis_success: int = 0
        self._init_default_goals()

    def _init_default_goals(self) -> None:
        for tpl in GOAL_TEMPLATES:
            goal = Goal(
                id=str(uuid.uuid4())[:12],
                title=tpl["title"],
                description=tpl.get("description", ""),
                category=tpl.get("category", GoalCategory.CUSTOM),
                conditions=tpl.get("conditions", []),
                reward_effects=tpl.get("reward_effects", {}),
                status=GoalStatus.ACTIVE,
            )
            self.goals.append(goal)

    def add_goal(self, goal: Goal) -> None:
        self.goals.append(goal)

    def _get_metric_value(self, system: SystemStatus, metric: str) -> float:
        if metric == "energy_storage_pct":
            e = system.energy
            return (e.current_storage_kwh / e.storage_capacity_kwh * 100) if e.storage_capacity_kwh > 0 else 0
        if metric == "water_storage_pct":
            w = system.water
            return (w.total_stored_l / w.total_storage_l * 100) if w.total_storage_l > 0 else 0
        if metric == "recycling_efficiency":
            return getattr(system.water, "recycling_efficiency_pct", 0)
        if metric == "overall_status":
            order = {"nominal": 0, "degraded": 1, "critical": 2, "offline": 3}
            return float(order.get(system.overall_status.value, 0))
        if metric == "crises_resolved":
            return float(system.game_state.total_crises_resolved)
        if metric == "crew_morale":
            return float(system.game_state.crew_morale)
        parts = metric.split(".")
        val = system
        for p in parts:
            try:
                val = getattr(val, p, None)
            except AttributeError:
                return 0.0
            if val is None:
                return 0.0
        return float(val) if isinstance(val, (int, float)) else 0.0

    def _evaluate_condition(self, condition: GoalCondition, value: float) -> bool:
        if condition.operator == ">=":
            return value >= condition.value
        elif condition.operator == "<=":
            return value <= condition.value
        elif condition.operator == "==":
            return abs(value - condition.value) < 0.001
        elif condition.operator == ">":
            return value > condition.value
        elif condition.operator == "<":
            return value < condition.value
        return False

    def update(self, hours: float, system: SystemStatus) -> None:
        self.reset_alerts()

        for goal in self.goals:
            if goal.status != GoalStatus.ACTIVE:
                continue

            if goal.deadline_ticks is not None and system.tick_count > goal.created_tick + goal.deadline_ticks:
                goal.status = GoalStatus.FAILED
                goal.failure_reason = "Deadline reached"
                self._warn("goals", f"Goal FAILED: {goal.title} — {goal.failure_reason}")
                continue

            all_met = True
            total_progress = 0.0
            for cond in goal.conditions:
                val = self._get_metric_value(system, cond.metric)
                met = self._evaluate_condition(cond, val)
                if not met:
                    all_met = False
                if cond.operator in (">=", ">"):
                    ratio = min(1.0, val / max(0.001, cond.value))
                elif cond.operator in ("<=", "<"):
                    ratio = min(1.0, max(0.0, cond.value - val) / max(0.001, cond.value))
                else:
                    ratio = 1.0 if met else 0.0
                total_progress += ratio

            goal.progress_pct = (total_progress / max(1, len(goal.conditions))) * 100.0

            if all_met:
                goal.status = GoalStatus.COMPLETED
                goal.completed_tick = system.tick_count
                self._warn("goals", f"Goal COMPLETED: {goal.title}", AlertLevel.INFO)
                for key, val in goal.reward_effects.items():
                    if key == "morale":
                        system.game_state.crew_morale = min(100, int(system.game_state.crew_morale) + int(val))

    def get_status(self) -> dict:
        return {
            "goals": [g.model_dump(mode="json") for g in self.goals],
            "active_count": sum(1 for g in self.goals if g.status == GoalStatus.ACTIVE),
            "completed_count": sum(1 for g in self.goals if g.status == GoalStatus.COMPLETED),
            "failed_count": sum(1 for g in self.goals if g.status == GoalStatus.FAILED),
        }
