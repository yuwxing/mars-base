"""Event manager — crisis events, player decision events, and event scheduling."""

from __future__ import annotations

import uuid
import random
import math
from datetime import datetime

from models import (
    GameEvent, DecisionOption, EventType, AlertLevel,
    ModuleStatus, SystemStatus, Goal,
)
from core import BaseModule


# ──────────────────────────────────────────────
#  Event template catalog
# ──────────────────────────────────────────────

class EventTemplate:
    """Static definition of a possible game event."""

    def __init__(
        self,
        event_type: EventType,
        title: str,
        description: str,
        severity: AlertLevel,
        conditions: list[dict] | None = None,  # trigger conditions
        options: list[dict] | None = None,
        cooldown_ticks: int = 48,
        min_crew: int = 1,
        probability_per_tick: float = 0.0,    # random trigger chance
    ) -> None:
        self.event_type = event_type
        self.title = title
        self.description = description
        self.severity = severity
        self.conditions = conditions or []
        self.options = options or []
        self.cooldown_ticks = cooldown_ticks
        self.min_crew = min_crew
        self.probability_per_tick = probability_per_tick

    def instantiate(self, tick: int) -> GameEvent:
        opts = []
        for o in self.options:
            opt = DecisionOption(
                id=str(uuid.uuid4())[:8],
                label=o.get("label", ""),
                description=o.get("description", ""),
                effects=o.get("effects", {}),
                inventory_effects=o.get("inventory_effects", {}),
                equipment_effects=o.get("equipment_effects", {}),
                crew_morale_delta=o.get("crew_morale_delta", 0),
                success_probability=o.get("success_probability", 1.0),
                failure_effects=o.get("failure_effects", {}),
                is_risky=o.get("is_risky", False),
            )
            opts.append(opt)
        return GameEvent(
            id=str(uuid.uuid4())[:12],
            event_type=self.event_type,
            title=self.title,
            description=self.description,
            severity=self.severity,
            options=opts,
            tick_created=tick,
            tick_expires=tick + 12 if self.event_type == EventType.CRISIS else tick + 24,
        )


# ──────────────────────────────────────────────
#  Crisis event definitions
# ──────────────────────────────────────────────

CRISIS_TEMPLATES: list[EventTemplate] = [
    EventTemplate(
        EventType.CRISIS, "Dust Storm Warning",
        "A massive dust storm is approaching the base. Solar panel efficiency will drop 80% and external operations are hazardous.",
        AlertLevel.CRITICAL,
        probability_per_tick=0.002,
        options=[
            {"label": "Batten down & use batteries",
             "description": "Close all external hatches, rely on battery reserves. Minimal risk.",
             "effects": {"energy": -5.0, "water": 0},
             "crew_morale_delta": -2},
            {"label": "Deploy dust covers & keep running",
             "description": "Deploy protective covers on solar arrays. Risk of cover failure.",
             "effects": {"energy": -15.0},
             "success_probability": 0.7,
             "failure_effects": {"energy": -30.0},
             "is_risky": True,
             "crew_morale_delta": -5},
            {"label": "Ride it out — full production",
             "description": "Leave panels exposed; accept damage for max power.",
             "effects": {"energy": 0},
             "success_probability": 0.4,
             "failure_effects": {"energy": -40.0, "equipment": -15.0},
             "is_risky": True,
             "crew_morale_delta": -8},
        ],
    ),
    EventTemplate(
        EventType.CRISIS, "Meteorite Impact — Hull Breach",
        "A small meteorite has punctured the habitat module! Cabin pressure is dropping rapidly.",
        AlertLevel.CRITICAL,
        probability_per_tick=0.001,
        options=[
            {"label": "Emergency patch team",
             "description": "Send EVA crew to patch the breach immediately. Fast but risky.",
             "effects": {"air": -5.0},
             "equipment_effects": {"eq-hab-door": "degraded"},
             "success_probability": 0.75,
             "failure_effects": {"air": -20.0},
             "is_risky": True,
             "crew_morale_delta": -10},
            {"label": "Seal affected section",
             "description": "Isolate the damaged compartment. Safe but reduces habitable volume.",
             "effects": {"air": -3.0},
             "crew_morale_delta": -5},
            {"label": "Automated sealant system",
             "description": "Deploy robotic sealant. Low risk, slower but effective.",
             "effects": {"air": -2.0},
             "success_probability": 0.9,
             "failure_effects": {"air": -10.0},
             "crew_morale_delta": -2},
        ],
    ),
    EventTemplate(
        EventType.CRISIS, "Water Recycling Failure",
        "The main water recycling unit has malfunctioned. Grey water is backing up and fresh water reserves are depleting.",
        AlertLevel.CRITICAL,
        probability_per_tick=0.002,
        options=[
            {"label": "Emergency repair",
             "description": "Divert crew to fix the recycling unit immediately.",
             "effects": {"water": -3.0},
             "success_probability": 0.8,
             "failure_effects": {"water": -10.0},
             "crew_morale_delta": -3},
            {"label": "Ration water & reduce hygiene",
             "description": "Cut water rations by 40% until repairs can be scheduled. Unpopular but safe.",
             "effects": {"water": 5.0},
             "crew_morale_delta": -15},
            {"label": "Activate backup recycling",
             "description": "Switch to backup recycling unit. Conserves water at reduced efficiency.",
             "effects": {"water": 2.0},
             "crew_morale_delta": -1},
        ],
    ),
    EventTemplate(
        EventType.CRISIS, "CO₂ Scrubber Overload",
        "The amine CO₂ scrubber has reached capacity and is venting CO₂ back into the cabin!",
        AlertLevel.CRITICAL,
        probability_per_tick=0.0015,
        options=[
            {"label": "Replace canisters immediately",
             "description": "Swap out CO₂ absorbent canisters. Standard procedure.",
             "effects": {"air": 3.0},
             "inventory_effects": {"sp-005": -2},
             "crew_morale_delta": -1},
            {"label": "Divert to secondary scrubber",
             "description": "Route air through backup scrubber while main unit is serviced.",
             "effects": {"air": 1.0},
             "success_probability": 0.85,
             "failure_effects": {"air": -8.0},
             "crew_morale_delta": -3},
            {"label": "Vent cabin & repressurize",
             "description": "Emergency vent of contaminated air and repressurize from reserves. Wastes resources.",
             "effects": {"air": -10.0},
             "inventory_effects": {"ls-001": -2, "ls-003": -1},
             "crew_morale_delta": -12},
        ],
    ),
    EventTemplate(
        EventType.CRISIS, "Solar Array Electrical Fire",
        "An electrical fault has ignited a fire in Solar Array Field A! Fire suppression needed.",
        AlertLevel.CRITICAL,
        probability_per_tick=0.001,
        options=[
            {"label": "Activate halon suppression",
             "description": "Automated fire suppression. Safe but may damage electronics.",
             "effects": {"energy": -10.0, "equipment": -5.0},
             "crew_morale_delta": -3},
            {"label": "EVA firefighting team",
             "description": "Send trained crew to manually extinguish. Higher success but crew risk.",
             "success_probability": 0.8,
             "failure_effects": {"energy": -25.0},
             "is_risky": True,
             "crew_morale_delta": -8},
            {"label": "Isolate & sacrifice panel",
             "description": "Cut power to the affected section, let it burn out. Loses the panel.",
             "effects": {"energy": -20.0},
             "crew_morale_delta": -5},
        ],
    ),
    EventTemplate(
        EventType.CRISIS, "Medical Emergency",
        "A crew member has developed acute appendicitis. Immediate medical intervention required.",
        AlertLevel.CRITICAL,
        probability_per_tick=0.001,
        options=[
            {"label": "Perform surgery in base clinic",
             "description": "Use onboard medical facilities. Requires medical supplies.",
             "inventory_effects": {"med-002": -1, "med-003": -1},
             "crew_morale_delta": -5},
            {"label": "Stabilize & request Earth guidance",
             "description": "Provide palliative care and wait for delayed Earth medical consult.",
             "success_probability": 0.6,
             "failure_effects": {"crew": -1},
             "is_risky": True,
             "crew_morale_delta": -15},
            {"label": "Automated medical pod",
             "description": "Use the autonomous surgical pod. Sterile but limited capability.",
             "success_probability": 0.7,
             "failure_effects": {"crew": -1},
             "crew_morale_delta": -8},
        ],
    ),
]


# ──────────────────────────────────────────────
#  Decision event definitions (non-crisis)
# ──────────────────────────────────────────────

DECISION_TEMPLATES: list[EventTemplate] = [
    EventTemplate(
        EventType.RESOURCE, "Supply Routing Decision",
        "You have a surplus of energy. Which system gets priority boost?",
        AlertLevel.INFO,
        probability_per_tick=0.003,
        options=[
            {"label": "Boost water production",
             "description": "Divert extra power to water ISRU extraction.",
             "effects": {"water": 8.0},
             "crew_morale_delta": 1},
            {"label": "Boost air processing",
             "description": "Increase O2 generation and CO2 scrubbing rate.",
             "effects": {"air": 5.0},
             "crew_morale_delta": 1},
            {"label": "Charge batteries to full",
             "description": "Top off all battery banks for reserve capacity.",
             "effects": {"energy": 5.0},
             "crew_morale_delta": 0},
        ],
    ),
    EventTemplate(
        EventType.SOCIAL, "Crew Recreational Time",
        "Crew morale is flagging. The recreation committee requests a special movie night.",
        AlertLevel.INFO,
        probability_per_tick=0.004,
        min_crew=5,
        options=[
            {"label": "Approve movie night",
             "description": "Power for entertainment. Small energy cost, big morale boost.",
             "effects": {"energy": -2.0},
             "crew_morale_delta": 10},
            {"label": "Organize a group EVA view",
             "description": "Watch the Martian sunset through the observation dome. Free but weather-dependent.",
             "success_probability": 0.8,
             "crew_morale_delta": 8},
            {"label": "Decline — conserve resources",
             "description": "Keep full focus on operations. Morale may suffer.",
             "crew_morale_delta": -5},
        ],
    ),
    EventTemplate(
        EventType.EXPLORATION, "Nearby Cave Discovery",
        "Long-range sensors detect a large lava tube cave 5 km from base. Perfect for future expansion.",
        AlertLevel.INFO,
        probability_per_tick=0.002,
        options=[
            {"label": "Send reconnaissance EVA",
             "description": "Deploy a 2-person EVA team to survey the cave. Slightly risky but valuable data.",
             "success_probability": 0.8,
             "failure_effects": {"equipment": -5.0},
             "is_risky": True,
             "crew_morale_delta": 5},
            {"label": "Deploy rover with cameras",
             "description": "Send the pressurized rover with remote survey equipment. Safer, less detailed.",
             "effects": {"energy": -2.0},
             "crew_morale_delta": 2},
            {"label": "Log for later exploration",
             "description": "Prioritize current operations. Mark cave for future survey.",
             "crew_morale_delta": -2},
        ],
    ),
    EventTemplate(
        EventType.SCIENCE, "Soil Sample Anomaly",
        "The lab analysis of a routine soil sample shows unexpected organic compounds! Further study needed.",
        AlertLevel.INFO,
        probability_per_tick=0.0015,
        options=[
            {"label": "Full research project",
             "description": "Dedicate lab time and crew to analyze the anomaly. Major science gain.",
             "inventory_effects": {"sci-002": -1},
             "crew_morale_delta": 8},
            {"label": "Quick analysis only",
             "description": "Run standard tests without disrupting other operations. Moderate results.",
             "crew_morale_delta": 3},
            {"label": "Log sample for Earth analysis",
             "description": "Preserve sample for later detailed analysis. Minimal disruption.",
             "crew_morale_delta": 1},
        ],
    ),
    EventTemplate(
        EventType.MAINTENANCE, "Preventive Maintenance Window",
        "Multiple equipment items are approaching their maintenance intervals. You can schedule a maintenance shift.",
        AlertLevel.WARNING,
        probability_per_tick=0.003,
        options=[
            {"label": "Full maintenance blitz",
             "description": "Service all overdue equipment. High resource cost but resets all timers.",
             "effects": {"equipment": 25.0},
             "inventory_effects": {"sp-001": -2, "sp-004": -1, "sp-006": -2},
             "crew_morale_delta": -5},
            {"label": "Priority maintenance only",
             "description": "Only service the most critical items. Resource-efficient.",
             "effects": {"equipment": 10.0},
             "inventory_effects": {"sp-001": -1, "sp-006": -1},
             "crew_morale_delta": -2},
            {"label": "Postpone — too busy",
             "description": "Focus on immediate operations. Risk of equipment failure increases.",
             "crew_morale_delta": -1},
        ],
    ),
]


# ──────────────────────────────────────────────
#  Event Manager
# ──────────────────────────────────────────────

class EventManager(BaseModule):
    """Generates crisis and decision events, tracks player responses."""

    def __init__(self) -> None:
        super().__init__()
        self.pending_events: list[GameEvent] = []
        self.resolved_events: list[GameEvent] = []
        self._last_crisis_tick: dict[str, int] = {}  # template title -> tick

        # Dynamic modifiers set by decisions
        self.modifiers: dict[str, float] = {}

    def resolve_event(self, event_id: str, option_id: str) -> dict | None:
        """Player makes a decision. Returns the effects dict of the chosen option."""
        event = next((e for e in self.pending_events if e.id == event_id), None)
        if not event:
            return None

        option = next((o for o in event.options if o.id == option_id), None)
        if not option:
            return None

        event.resolved = True
        event.chosen_option_id = option_id
        self.pending_events.remove(event)
        self.resolved_events.append(event)

        # Roll for success
        succeeded = random.random() < option.success_probability
        result = {
            "event_id": event_id,
            "option_id": option_id,
            "succeeded": succeeded,
        }

        if succeeded:
            result["effects"] = dict(option.effects)
            result["inventory_effects"] = dict(option.inventory_effects)
            result["equipment_effects"] = dict(option.equipment_effects)
            result["morale_delta"] = option.crew_morale_delta
        else:
            result["effects"] = dict(option.failure_effects)
            result["inventory_effects"] = {}
            result["equipment_effects"] = {}
            result["morale_delta"] = option.crew_morale_delta - 5
            result["failed"] = True

        return result

    def auto_resolve_expired(self, current_tick: int) -> list[dict]:
        """Auto-resolve any expired events with neutral outcome."""
        results = []
        expired = [e for e in self.pending_events if e.is_expired(current_tick)]
        for event in expired:
            event.resolved = True
            event.chosen_option_id = "__expired__"
            self.pending_events.remove(event)
            self.resolved_events.append(event)
            results.append({
                "event_id": event.id,
                "expired": True,
                "effects": {},
                "morale_delta": -3,
            })
        return results

    def _can_trigger(self, template: EventTemplate, system: SystemStatus) -> bool:
        if system.crew_count < template.min_crew:
            return False
        last = self._last_crisis_tick.get(template.title, -template.cooldown_ticks)
        if system.tick_count - last < template.cooldown_ticks:
            return False
        return True

    def _check_random_trigger(self, template: EventTemplate) -> bool:
        return random.random() < template.probability_per_tick

    def _check_resource_trigger(self, template: EventTemplate, system: SystemStatus) -> bool:
        """Check resource-based conditions for events."""
        if not template.conditions:
            return False
        for cond in template.conditions:
            target = cond.get("target", "")
            op = cond.get("op", "<")
            threshold = cond.get("value", 0)
            val = self._get_nested_attr(system, target)
            if val is None:
                return False
            if op == "<" and not (val < threshold):
                return False
            if op == ">" and not (val > threshold):
                return False
            if op == "<=" and not (val <= threshold):
                return False
            if op == ">=" and not (val >= threshold):
                return False
        return True

    def _get_nested_attr(self, obj, path: str) -> float | None:
        parts = path.split(".")
        val = obj
        for p in parts:
            try:
                val = getattr(val, p)
            except (AttributeError, TypeError):
                try:
                    val = val[p] if isinstance(val, dict) else None
                except (KeyError, TypeError):
                    return None
        return val if isinstance(val, (int, float)) else None

    def generate_events(self, system: SystemStatus) -> list[GameEvent]:
        """Check for new events to spawn. Returns newly created events."""
        new_events: list[GameEvent] = []

        # Check crisis templates
        for tpl in CRISIS_TEMPLATES:
            if not self._can_trigger(tpl, system):
                continue
            if self._check_random_trigger(tpl):
                event = tpl.instantiate(system.tick_count)
                self.pending_events.append(event)
                self._last_crisis_tick[tpl.title] = system.tick_count
                new_events.append(event)

        # Check decision templates
        for tpl in DECISION_TEMPLATES:
            if not self._can_trigger(tpl, system):
                continue
            if self._check_random_trigger(tpl):
                event = tpl.instantiate(system.tick_count)
                self.pending_events.append(event)
                self._last_crisis_tick[tpl.title] = system.tick_count
                new_events.append(event)

        return new_events

    # ── BaseModule interface ─────────────────

    def update(self, hours: float, system: SystemStatus) -> None:
        self.reset_alerts()
        new = self.generate_events(system)
        expired_results = self.auto_resolve_expired(system.tick_count)

        for e in new:
            self._warn("events", f"[{e.event_type.value.upper()}] {e.title} — {len(e.options)} option(s) available",
                       AlertLevel.WARNING if e.severity == AlertLevel.CRITICAL else AlertLevel.INFO)

        for r in expired_results:
            self._warn("events", "An event expired without response — opportunity lost",
                       AlertLevel.WARNING)

    def get_status(self) -> dict:
        return {
            "pending_events": len(self.pending_events),
            "resolved_events": len(self.resolved_events),
            "modifiers": self.modifiers,
        }

# ──────────────────────────────────────────────
#  SpaceX Landing / Arrival event templates
# ──────────────────────────────────────────────

LANDING_TEMPLATES: list[EventTemplate] = [
    EventTemplate(
        EventType.CRISIS, "Starship Cargo Arrival — Entry Interface",
        "A SpaceX Starship loaded with critical supplies has reached Mars and begun atmospheric entry. The landing sequence requires your decisions.",
        AlertLevel.CRITICAL,
        probability_per_tick=0.0008,
        options=[
            {"label": "Automated entry — trust the computers",
             "description": "Let Starship's autonomous guidance handle entry, banking, and landing burn. Standard profile.",
             "effects": {"energy": -3.0},  # tracking station power
             "crew_morale_delta": 5,
             "success_probability": 0.85,
             "failure_effects": {"energy": -10.0, "equipment": -15.0},
             "is_risky": False},
            {"label": "Manual override — aggressive braking",
             "description": "Command steeper entry angle and earlier landing burn. Saves fuel but stresses heat shield.",
             "effects": {"energy": -5.0},
             "crew_morale_delta": 2,
             "success_probability": 0.65,
             "failure_effects": {"energy": -15.0, "equipment": -30.0},
             "is_risky": True},
            {"label": "Wave off — delay landing 24h",
             "description": "Abort this landing window and have the ship loiter in orbit. Safer but delays supplies.",
             "effects": {"energy": -1.0},
             "crew_morale_delta": -5,
             "success_probability": 1.0,
             "failure_effects": {},
             "is_risky": False},
        ],
    ),
    EventTemplate(
        EventType.CRISIS, "Starship Crew Rotation — Landing Burn",
        "The crew transport Starship with 4 new crew members is performing its landing burn. Plume interaction with the regolith surface is critical.",
        AlertLevel.CRITICAL,
        probability_per_tick=0.0005,
        options=[
            {"label": "Prepared landing pad — dust suppression",
             "description": "Land on the prepared reinforced pad with active water dust suppression. Safest option.",
             "effects": {"water": -5.0, "energy": -3.0},
             "inventory_effects": {"sp-007": -1},
             "crew_morale_delta": 8,
             "success_probability": 0.92,
             "failure_effects": {"equipment": -10.0},
             "is_risky": False},
            {"label": "Divert to secondary site",
             "description": "Redirect to the backup landing zone 2 km away. Avoids pad debris but no dust suppression.",
             "effects": {"energy": -5.0},
             "crew_morale_delta": 3,
             "success_probability": 0.75,
             "failure_effects": {"equipment": -20.0},
             "is_risky": True},
            {"label": "Deploy Optimus landing support",
             "description": "Send Optimus robots to the pad to assist with post-landing umbilical connections and cargo unloading.",
             "effects": {"energy": -2.0},
             "crew_morale_delta": 10,
             "success_probability": 0.88,
             "failure_effects": {"energy": -8.0, "equipment": -5.0},
             "is_risky": False},
        ],
    ),
    EventTemplate(
        EventType.CRISIS, "Fuel Tanker — Propellant Transfer",
        "A Starship tanker has landed with methane and LOX for fuel production. Propellant transfer lines must be connected.",
        AlertLevel.CRITICAL,
        probability_per_tick=0.0006,
        options=[
            {"label": "Automated umbilical connection",
             "description": "Use the robotic arm to connect transfer lines. Standard procedure.",
             "effects": {"energy": -5.0},
             "inventory_effects": {"sp-004": -1},
             "crew_morale_delta": 3,
             "success_probability": 0.82,
             "failure_effects": {"energy": -12.0, "inventory": {"sp-004": -3}},
             "is_risky": False},
            {"label": "Optimus EVA connection team",
             "description": "Deploy Optimus EVA units to manually connect lines. Better visibility, robot risk.",
             "effects": {"energy": -2.0},
             "crew_morale_delta": 5,
             "success_probability": 0.90,
             "failure_effects": {"energy": -10.0, "equipment": -15.0},
             "is_risky": True},
            {"label": "Delay transfer — vent and safe",
             "description": "Vent residual propellant and secure the tanker for later unloading. Wastes fuel but zero risk.",
             "effects": {"energy": -1.0},
             "crew_morale_delta": -3,
             "success_probability": 1.0,
             "failure_effects": {},
             "is_risky": False},
        ],
    ),
]

# ── Landing outcome effects (applied by engine after decision) ──

LANDING_REWARDS: dict[str, dict] = {
    "perfect_landing": {
        "crew_delta": 4,
        "inventory": {"food-001": 500, "med-001": 5, "sp-001": 10, "sp-005": 8, "mat-003": 20},
        "morale": 15,
    },
    "nominal_landing": {
        "crew_delta": 2,
        "inventory": {"food-001": 300, "med-001": 3, "sp-001": 5},
        "morale": 10,
    },
    "damaged_landing": {
        "crew_delta": 0,
        "inventory": {"food-001": 100},
        "morale": -5,
    },
    "crash": {
        "crew_delta": 0,
        "inventory": {},
        "morale": -20,
    },
}
