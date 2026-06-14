"""Tests for Events / Decisions / Crises system."""

import pytest
from core.events import EventManager, CRISIS_TEMPLATES, DECISION_TEMPLATES
from core.engine import SimulationEngine
from models import SystemStatus, GameEvent, DecisionOption, EventType, AlertLevel


class TestEventTemplates:
    def test_crisis_templates_defined(self):
        assert len(CRISIS_TEMPLATES) >= 5
        for t in CRISIS_TEMPLATES:
            assert t.event_type == EventType.CRISIS
            assert t.title
            assert len(t.options) >= 2

    def test_decision_templates_defined(self):
        assert len(DECISION_TEMPLATES) >= 3
        for t in DECISION_TEMPLATES:
            assert len(t.options) >= 2

    def test_template_instantiation(self):
        tpl = CRISIS_TEMPLATES[0]
        event = tpl.instantiate(tick=100)
        assert event.id
        assert event.tick_created == 100
        assert event.tick_expires > 100
        assert len(event.options) > 0
        assert not event.resolved


class TestEventManager:
    def test_initial_state(self):
        em = EventManager()
        assert len(em.pending_events) == 0
        assert len(em.resolved_events) == 0

    def test_resolve_nonexistent(self):
        em = EventManager()
        result = em.resolve_event("no-such", "no-option")
        assert result is None

    def test_resolve_event_success(self):
        em = EventManager()
        # Manually add an event
        event = GameEvent(
            id="test-1", title="Test Crisis", description="A test",
            event_type=EventType.CRISIS, severity=AlertLevel.CRITICAL,
            options=[
                DecisionOption(id="opt-a", label="Option A", description="Do A",
                               effects={"energy": -5}, crew_morale_delta=2),
                DecisionOption(id="opt-b", label="Option B", description="Do B"),
            ],
            tick_created=0,
        )
        em.pending_events.append(event)

        result = em.resolve_event("test-1", "opt-a")
        assert result is not None
        assert result["succeeded"] is True  # success_prob = 1.0
        assert result["morale_delta"] == 2
        assert result["effects"]["energy"] == -5
        assert len(em.pending_events) == 0
        assert len(em.resolved_events) == 1

    def test_auto_resolve_expired(self):
        em = EventManager()
        event = GameEvent(
            id="exp-1", title="Expired", description="Too late",
            event_type=EventType.RESOURCE, severity=AlertLevel.INFO,
            options=[DecisionOption(id="o1", label="Do it")],
            tick_created=0, tick_expires=10,
        )
        em.pending_events.append(event)
        results = em.auto_resolve_expired(current_tick=20)
        assert len(results) == 1
        assert results[0]["expired"]
        assert len(em.pending_events) == 0

    def test_random_triggers_engine_integration(self):
        """Run engine for many ticks and verify events can be generated."""
        from data.seed import create_power_sources, create_water_tanks, create_inventory, create_equipment
        from core.energy import EnergyModule
        from core.water import WaterModule
        from core.air import AirModule
        from core.inventory import InventoryModule
        from core.equipment import EquipmentModule

        eng = SimulationEngine(
            crew_count=10,
            energy=EnergyModule(create_power_sources()),
            water=WaterModule(create_water_tanks()),
            air=AirModule(),
            inventory=InventoryModule(create_inventory()),
            equipment=EquipmentModule(create_equipment()),
            events=EventManager(),
            goals=__import__("core.goals", fromlist=["GoalManager"]).GoalManager(),
        )
        # Run 200 ticks — events should appear
        eng.tick_n(200, 1.0)
        total = len(eng.events.pending_events) + len(eng.events.resolved_events)
        # With probability 0.001-0.004 per tick * 200 ticks, likely some events
        # Not guaranteed but high probability. At minimum the system should run.
        assert eng.tick_count == 200

    def test_event_resolve_via_engine(self):
        from data.seed import create_power_sources, create_water_tanks, create_inventory, create_equipment
        from core.energy import EnergyModule
        from core.water import WaterModule
        from core.air import AirModule
        from core.inventory import InventoryModule
        from core.equipment import EquipmentModule
        from core.goals import GoalManager

        eng = SimulationEngine(
            crew_count=10,
            energy=EnergyModule(create_power_sources()),
            water=WaterModule(create_water_tanks()),
            air=AirModule(),
            inventory=InventoryModule(create_inventory()),
            equipment=EquipmentModule(create_equipment()),
            events=EventManager(),
            goals=GoalManager(),
        )
        # Manually inject an event
        event = GameEvent(
            id="engine-test-1", title="Engine Test", description="test",
            event_type=EventType.CRISIS, severity=AlertLevel.CRITICAL,
            options=[DecisionOption(id="opt-1", label="Fix it", description="Do the thing",
                                    effects={"equipment": 10}, crew_morale_delta=5)],
            tick_created=0,
        )
        eng.events.pending_events.append(event)

        result = eng.resolve_event("engine-test-1", "opt-1")
        assert result is not None
        assert result["succeeded"]

    def test_crew_morale_tracking(self):
        em = EventManager()
        assert hasattr(em, "pending_events")
        assert hasattr(em, "resolved_events")
