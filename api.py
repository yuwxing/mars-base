"""FastAPI REST API for the Mars Base management system."""

from __future__ import annotations

import uuid
from typing import Any

import pathlib
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from pydantic import BaseModel

from models import (
    SystemStatus, Alert, AlertLevel, ModuleStatus,
    PowerSource, WaterTank, InventoryItem, Equipment,
    MaintenanceRecord, MaintenancePriority, ResourceCategory, GoalStatus,
)
from core.engine import SimulationEngine
from data.seed import (
    create_power_sources, create_water_tanks,
    create_inventory, create_equipment,
)

# ── App & Engine ──────────────────────────────

engine: SimulationEngine | None = None


def get_engine() -> SimulationEngine:
    if engine is None:
        raise HTTPException(503, "Engine not initialized. POST /init first.")
    return engine


app = FastAPI(
    title="Mars Base Resource Management System",
    version="1.0.0",
    description="API for monitoring and controlling a self-sufficient Mars base (10-100 crew).",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


_HERE = pathlib.Path(__file__).parent


@app.get("/")
def _index():
    """Serve the dashboard UI."""
    return FileResponse(str(_HERE / "dashboard.html"))


# ── Request / Response schemas ───────────────

class InitRequest(BaseModel):
    crew_count: int = 10


class TickRequest(BaseModel):
    hours: float = 1.0
    ticks: int = 1


class AdjustStockRequest(BaseModel):
    item_id: str
    delta: float
    reason: str = "manual_adjustment"


class MaintenanceRequest(BaseModel):
    equipment_id: str
    description: str
    technician: str = "auto"
    parts_used: list[str] = []
    downtime_hours: float = 0.0
    priority: MaintenancePriority = MaintenancePriority.ROUTINE


# ── Endpoints ─────────────────────────────────

@app.post("/init")
def init_system(req: InitRequest):
    """Initialize the simulation with seed data."""
    global engine
    if req.crew_count < 1 or req.crew_count > 200:
        raise HTTPException(400, "crew_count must be 1-200")

    from core.energy import EnergyModule
    from core.water import WaterModule
    from core.air import AirModule
    from core.inventory import InventoryModule
    from core.equipment import EquipmentModule

    em = EnergyModule(create_power_sources())
    wm = WaterModule(create_water_tanks())
    am = AirModule()
    im = InventoryModule(create_inventory())
    eqm = EquipmentModule(create_equipment())

    engine = SimulationEngine(
        crew_count=req.crew_count,
        energy=em, water=wm, air=am, inventory=im, equipment=eqm,
    )
    return {"status": "initialized", "crew_count": req.crew_count, "modules": 5}


@app.get("/status", response_model=SystemStatus)
def get_status():
    """Get full system status snapshot."""
    return get_engine().snapshot()


@app.get("/status/{module}")
def get_module_status(module: str):
    """Get status of a specific module."""
    eng = get_engine()
    mod = eng.modules.get(module)
    if not mod:
        raise HTTPException(404, f"Unknown module: {module}")
    return mod.get_status()


@app.post("/tick")
def tick(req: TickRequest):
    """Advance simulation by a number of hours."""
    eng = get_engine()
    if req.ticks > 1:
        snapshots = eng.tick_n(req.ticks, req.hours)
        return {"ticks": req.ticks, "total_hours": req.ticks * req.hours,
                "status": eng.snapshot().model_dump(mode="json")}
    else:
        status = eng.tick(req.hours)
        return {"tick": eng.tick_count, "hours": req.hours,
                "status": status.model_dump(mode="json")}


@app.get("/alerts")
def get_alerts(limit: int = 50, level: str | None = None):
    """Retrieve recent alerts, optionally filtered by level."""
    eng = get_engine()
    alerts = eng.alerts
    if level:
        try:
            lvl = AlertLevel(level)
            alerts = [a for a in alerts if a.level == lvl]
        except ValueError:
            raise HTTPException(400, f"Invalid level: {level}")
    return {"alerts": [a.model_dump(mode="json") for a in alerts[-limit:]], "count": len(alerts)}


# ── Module-specific operations ───────────────

@app.post("/energy/source")
def add_power_source(source: PowerSource):
    """Add a new power source to the grid."""
    eng = get_engine()
    eng.energy.add_source(source)
    return {"status": "added", "source": source.name}


@app.get("/energy/sources")
def list_power_sources():
    """List all power sources with live status."""
    eng = get_engine()
    return {"sources": [s.model_dump(mode="json") for s in eng.energy.sources]}


@app.post("/water/tank")
def add_water_tank(tank: WaterTank):
    """Add a water tank."""
    eng = get_engine()
    eng.water.add_tank(tank)
    return {"status": "added", "tank": tank.name}


@app.get("/water/tanks")
def list_water_tanks():
    """List all water tanks."""
    eng = get_engine()
    return {"tanks": [t.model_dump(mode="json") for t in eng.water.tanks]}


@app.post("/inventory/restock")
def restock_item(req: AdjustStockRequest):
    """Add stock to an inventory item."""
    eng = get_engine()
    actual = eng.inventory.restock(req.item_id, req.delta, req.reason)
    return {"item_id": req.item_id, "requested": req.delta, "actual": actual}


@app.post("/inventory/consume")
def consume_item(req: AdjustStockRequest):
    """Consume stock from an inventory item."""
    eng = get_engine()
    actual = eng.inventory.consume(req.item_id, req.delta, req.reason)
    return {"item_id": req.item_id, "requested": -abs(req.delta), "actual": -abs(actual)}


@app.get("/inventory/items")
def list_inventory(category: str | None = None, low_stock: bool = False):
    """List inventory, optionally filtered."""
    eng = get_engine()
    items = list(eng.inventory.items.values())
    if category:
        try:
            cat = ResourceCategory(category)
            items = [it for it in items if it.category == cat]
        except ValueError:
            raise HTTPException(400, f"Invalid category: {category}")
    if low_stock:
        items = [it for it in items if it.is_low]
    return {"items": [it.model_dump(mode="json") for it in items], "count": len(items)}


@app.post("/maintenance/perform")
def perform_maintenance(req: MaintenanceRequest):
    """Record a maintenance action on equipment."""
    eng = get_engine()
    record = eng.equipment.record_maintenance(
        equipment_id=req.equipment_id,
        description=req.description,
        technician=req.technician,
        parts_used=req.parts_used,
        downtime_hours=req.downtime_hours,
        priority=req.priority,
    )
    if not record:
        raise HTTPException(404, f"Equipment not found: {req.equipment_id}")
    return {"status": "maintenance_recorded", "record": record.model_dump(mode="json")}


@app.get("/maintenance/history")
def get_maintenance_history(equipment_id: str | None = None, limit: int = 100):
    """View maintenance history."""
    eng = get_engine()
    records = eng.equipment.maintenance_history
    if equipment_id:
        records = [r for r in records if r.equipment_id == equipment_id]
    return {"records": [r.model_dump(mode="json") for r in records[-limit:]], "count": len(records)}


@app.get("/equipment")
def list_equipment(category: str | None = None, overdue: bool = False, status: str | None = None):
    """List equipment with filtering."""
    eng = get_engine()
    eqs = list(eng.equipment.equipment.values())
    if category:
        try:
            cat = EquipmentCategory(category) if category == "eva" else EquipmentCategory(category)
            eqs = [e for e in eqs if e.category == cat]
        except ValueError:
            raise HTTPException(400, f"Invalid category: {category}")
    if overdue:
        eqs = [e for e in eqs if e.maintenance_overdue]
    if status:
        try:
            st = ModuleStatus(status)
            eqs = [e for e in eqs if e.status == st]
        except ValueError:
            raise HTTPException(400, f"Invalid status: {status}")
    return {"equipment": [e.model_dump(mode="json") for e in eqs], "count": len(eqs)}


@app.post("/crew")
def set_crew_count(count: int):
    """Update crew count."""
    if count < 1 or count > 200:
        raise HTTPException(400, "crew_count must be 1-200")
    eng = get_engine()
    eng.crew_count = count
    return {"crew_count": count}


@app.on_event("startup")
def _auto_init():
    """Auto-init with default data on first load if not already initialized."""
    global engine
    if engine is None:
        from core.energy import EnergyModule
        from core.water import WaterModule
        from core.air import AirModule
        from core.inventory import InventoryModule
        from core.equipment import EquipmentModule

        em = EnergyModule(create_power_sources())
        wm = WaterModule(create_water_tanks())
        am = AirModule()
        im = InventoryModule(create_inventory())
        eqm = EquipmentModule(create_equipment())

        engine = SimulationEngine(
            crew_count=10,
            energy=em, water=wm, air=am, inventory=im, equipment=eqm,
        )

# ──────────────────────────────────────────────
#  Event / Decision / Goal endpoints
# ──────────────────────────────────────────────

class DecisionRequest(BaseModel):
    event_id: str
    option_id: str


class GoalAddRequest(BaseModel):
    title: str
    description: str = ""
    category: str = "custom"
    conditions: list[dict] = []
    deadline_ticks: int | None = None


@app.get("/events/pending")
def get_pending_events():
    """List pending events awaiting player decision."""
    eng = get_engine()
    return {
        "pending": [e.model_dump(mode="json") for e in eng.events.pending_events],
        "count": len(eng.events.pending_events),
    }


@app.get("/events/history")
def get_event_history(limit: int = 50):
    """List resolved events."""
    eng = get_engine()
    return {
        "events": [e.model_dump(mode="json") for e in eng.events.resolved_events[-limit:]],
        "count": len(eng.events.resolved_events),
    }


@app.post("/events/decide")
def decide_event(req: DecisionRequest):
    """Make a decision on a pending event."""
    eng = get_engine()
    result = eng.resolve_event(req.event_id, req.option_id)
    if not result:
        raise HTTPException(404, f"Event not found or already resolved: {req.event_id}")
    return result


@app.get("/goals")
def get_goals(status: str | None = None):
    """List all goals, optionally filtered by status."""
    eng = get_engine()
    goals = eng.goals.goals
    if status:
        try:
            gs = GoalStatus(status)
            goals = [g for g in goals if g.status == gs]
        except ValueError:
            raise HTTPException(400, f"Invalid status: {status}")
    return {
        "goals": [g.model_dump(mode="json") for g in goals],
        "active": sum(1 for g in goals if g.status == GoalStatus.ACTIVE),
        "completed": sum(1 for g in eng.goals.goals if g.status == GoalStatus.COMPLETED),
        "failed": sum(1 for g in eng.goals.goals if g.status == GoalStatus.FAILED),
    }


@app.post("/goals")
def add_custom_goal(req: GoalAddRequest):
    """Add a custom player-defined goal."""
    from models import GoalCondition, GoalCategory, Goal
    import uuid
    try:
        cat = GoalCategory(req.category)
    except ValueError:
        raise HTTPException(400, f"Invalid category: {req.category}")
    conditions = [GoalCondition(**c) for c in req.conditions]
    goal = Goal(
        id=str(uuid.uuid4())[:12],
        title=req.title,
        description=req.description,
        category=cat,
        conditions=conditions,
        deadline_ticks=req.deadline_ticks,
    )
    eng = get_engine()
    eng.goals.add_goal(goal)
    return {"status": "goal_created", "goal": goal.model_dump(mode="json")}


@app.get("/morale")
def get_crew_morale():
    """Get current crew morale level."""
    eng = get_engine()
    morale = getattr(eng, "_crew_morale", 80)
    return {
        "morale": morale,
        "status": "good" if morale >= 70 else ("fair" if morale >= 40 else "poor"),
        "pending_events": len(eng.events.pending_events),
    }


@app.post("/init")
def init_system(req: InitRequest):
    """Initialize the simulation with seed data (overridden to add events/goals)."""
    global engine
    if req.crew_count < 1 or req.crew_count > 200:
        raise HTTPException(400, "crew_count must be 1-200")

    from core.energy import EnergyModule
    from core.water import WaterModule
    from core.air import AirModule
    from core.inventory import InventoryModule
    from core.equipment import EquipmentModule
    from core.events import EventManager
    from core.robots import RobotManager, RobotTaskType
    from core.goals import GoalManager

    em = EnergyModule(create_power_sources())
    wm = WaterModule(create_water_tanks())
    am = AirModule()
    im = InventoryModule(create_inventory())
    eqm = EquipmentModule(create_equipment())
    evm = EventManager()
    gm = GoalManager()
    rm = RobotManager()

    engine = SimulationEngine(
        crew_count=req.crew_count,
        energy=em, water=wm, air=am, inventory=im, equipment=eqm,
        events=evm, goals=gm,
        robots=rm,
    )
    return {"status": "initialized", "crew_count": req.crew_count, "modules": 8}


# ──────────────────────────────────────────────
#  Robot endpoints
# ──────────────────────────────────────────────

class RobotTaskRequest(BaseModel):
    robot_id: str
    task: str  # RobotTaskType value


@app.get("/robots")
def get_robot_fleet(status: str | None = None, task: str | None = None):
    """List the Optimus robot fleet with optional filters."""
    eng = get_engine()
    robots = eng.robots.robots
    if status:
        try:
            st = ModuleStatus(status)
            robots = [r for r in robots if r.status == st]
        except ValueError:
            raise HTTPException(400, f"Invalid status: {status}")
    if task:
        try:
            tk = RobotTaskType(task)
            robots = [r for r in robots if r.task == tk]
        except ValueError:
            raise HTTPException(400, f"Invalid task: {task}")
    return {"robots": [r.model_dump(mode="json") for r in robots], "count": len(robots)}


@app.get("/robots/{robot_id}")
def get_robot(robot_id: str):
    """Get detailed info on a specific robot."""
    eng = get_engine()
    robot = eng.robots.get_robot(robot_id)
    if not robot:
        raise HTTPException(404, f"Robot not found: {robot_id}")
    return robot.model_dump(mode="json")


@app.post("/robots/{robot_id}/task")
def assign_robot_task(robot_id: str, req: RobotTaskRequest):
    """Assign a task to a robot."""
    eng = get_engine()
    try:
        task = RobotTaskType(req.task)
    except ValueError:
        raise HTTPException(400, f"Invalid task type: {req.task}")
    ok = eng.robots.assign_task(robot_id, task)
    if not ok:
        raise HTTPException(400, f"Cannot assign task to {robot_id} — check status/battery")
    robot = eng.robots.get_robot(robot_id)
    return {"status": "task_assigned", "robot_id": robot_id, "task": task.value,
            "battery_pct": robot.battery_pct}


@app.post("/robots/{robot_id}/charge")
def send_robot_to_charge(robot_id: str):
    """Send a robot to its charging station."""
    eng = get_engine()
    ok = eng.robots.send_to_charge(robot_id)
    if not ok:
        raise HTTPException(400, f"Cannot send {robot_id} to charge")
    return {"status": "charging", "robot_id": robot_id}


@app.post("/robots/add")
def add_robot(robot: Robot):
    """Add a new robot to the fleet."""
    eng = get_engine()
    eng.robots.robots.append(robot)
    eng.robots.fleet.robots = eng.robots.robots
    return {"status": "robot_added", "robot_id": robot.id, "name": robot.name}


@app.get("/landings")
def get_landing_status():
    """Get current and historical landing ship status."""
    eng = get_engine()
    return {
        "active_ships": [s.model_dump(mode="json") for s in eng.robots._landing_ships],
        "landing_log": [s.model_dump(mode="json") for s in eng.robots._landing_log[-10:]],
    }
