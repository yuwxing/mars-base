from __future__ import annotations

import math
from datetime import datetime, timedelta
from enum import Enum
from typing import Optional
from pydantic import BaseModel, Field


class ModuleStatus(str, Enum):
    NOMINAL = "nominal"
    DEGRADED = "degraded"
    CRITICAL = "critical"
    OFFLINE = "offline"

    def __lt__(self, other: "ModuleStatus") -> bool:
        order = ["nominal", "degraded", "critical", "offline"]
        return order.index(self.value) < order.index(other.value)

    def __le__(self, other: "ModuleStatus") -> bool:
        return self == other or self < other


class AlertLevel(str, Enum):
    INFO = "info"
    WARNING = "warning"
    CRITICAL = "critical"


class PowerSourceType(str, Enum):
    SOLAR_PANEL = "solar_panel"
    NUCLEAR_RTG = "nuclear_rtg"
    BATTERY = "battery"
    FUEL_CELL = "fuel_cell"


class WaterType(str, Enum):
    FRESH = "fresh"
    GREY = "grey"
    RECYCLED = "recycled"
    BRINE = "brine"
    POTABLE = "potable"


class ResourceCategory(str, Enum):
    FOOD = "food"
    MEDICAL = "medical"
    SPARE_PART = "spare_part"
    TOOL = "tool"
    RAW_MATERIAL = "raw_material"
    LIFE_SUPPORT = "life_support"
    PERSONAL = "personal"
    SCIENCE = "science"
    HABITAT = "habitat"


class EquipmentCategory(str, Enum):
    POWER = "power"
    WATER = "water"
    AIR = "air"
    COMMUNICATION = "communication"
    SCIENCE = "science"
    HABITAT = "habitat"
    EVA = "eva"
    VEHICLE = "vehicle"
    STRUCTURE = "structure"


class MaintenancePriority(str, Enum):
    ROUTINE = "routine"
    IMPORTANT = "important"
    CRITICAL = "critical"


class Alert(BaseModel):
    id: str = ""
    timestamp: datetime = Field(default_factory=datetime.now)
    module: str
    level: AlertLevel
    message: str
    acknowledged: bool = False


class PowerSource(BaseModel):
    id: str
    name: str
    source_type: PowerSourceType
    rated_capacity_kw: float
    current_output_kw: float = 0.0
    status: ModuleStatus = ModuleStatus.NOMINAL
    battery_capacity_kwh: float = 0.0
    battery_current_kwh: float = 0.0
    degradation_pct: float = 0.0
    maintenance_due_hours: float = 0.0

    def available_output_kw(self) -> float:
        eff = 1.0 - self.degradation_pct / 100.0
        return self.rated_capacity_kw * max(0.0, eff)

    def charge_battery(self, kwh: float) -> float:
        if self.source_type != PowerSourceType.BATTERY:
            return kwh
        space = self.battery_capacity_kwh - self.battery_current_kwh
        delta = min(space, kwh)
        self.battery_current_kwh += delta
        return kwh - delta

    def discharge_battery(self, kwh: float) -> float:
        if self.source_type != PowerSourceType.BATTERY:
            return kwh
        delta = min(self.battery_current_kwh, kwh)
        self.battery_current_kwh -= delta
        return kwh - delta

    def status_text(self) -> str:
        if self.source_type == PowerSourceType.BATTERY:
            soc = (self.battery_current_kwh / self.battery_capacity_kwh * 100) if self.battery_capacity_kwh > 0 else 0
            return f"[{self.name}] SoC={soc:.1f}%  Status={self.status.value}"
        return f"[{self.name}] {self.current_output_kw:.2f}/{self.rated_capacity_kw} kW  Status={self.status.value}"


class EnergyState(BaseModel):
    total_production_kw: float = 0.0
    total_consumption_kw: float = 0.0
    storage_capacity_kwh: float = 0.0
    current_storage_kwh: float = 0.0
    grid_frequency_hz: float = 50.0
    sources: list[PowerSource] = []
    module_status: ModuleStatus = ModuleStatus.NOMINAL
    net_balance_kw: float = 0.0


class WaterTank(BaseModel):
    id: str
    name: str
    water_type: WaterType
    capacity_l: float
    current_volume_l: float
    purity_ppm: float = 0.0

    def fill_pct(self) -> float:
        return (self.current_volume_l / self.capacity_l * 100) if self.capacity_l > 0 else 0.0


class WaterState(BaseModel):
    production_rate_l_per_h: float = 0.0
    consumption_rate_l_per_h: float = 0.0
    recycling_efficiency_pct: float = 85.0
    total_storage_l: float = 0.0
    total_stored_l: float = 0.0
    tanks: list[WaterTank] = []
    isru_active: bool = True
    module_status: ModuleStatus = ModuleStatus.NOMINAL


class AirState(BaseModel):
    oxygen_pct: float = 21.0
    co2_pct: float = 0.04
    nitrogen_pct: float = 78.96
    pressure_kpa: float = 101.3
    temperature_c: float = 21.0
    humidity_pct: float = 45.0
    o2_production_rate_g_per_h: float = 0.0
    co2_scrub_rate_g_per_h: float = 0.0
    air_quality_index: float = 100.0
    cabin_volume_m3: float = 500.0
    leakage_rate_pct_per_day: float = 0.5
    module_status: ModuleStatus = ModuleStatus.NOMINAL

    @property
    def o2_partial_pressure_kpa(self) -> float:
        return self.pressure_kpa * self.oxygen_pct / 100.0

    @property
    def co2_partial_pressure_kpa(self) -> float:
        return self.pressure_kpa * self.co2_pct / 100.0


class InventoryItem(BaseModel):
    id: str
    name: str
    category: ResourceCategory
    quantity: float
    unit: str
    min_threshold: float
    max_capacity: float
    consumption_rate_per_day: float = 0.0
    notes: str = ""

    @property
    def is_low(self) -> bool:
        return self.quantity <= self.min_threshold

    @property
    def fill_pct(self) -> float:
        return (self.quantity / self.max_capacity * 100) if self.max_capacity > 0 else 0.0


class InventoryTransaction(BaseModel):
    id: str = ""
    item_id: str
    timestamp: datetime = Field(default_factory=datetime.now)
    delta: float
    reason: str
    operator: str = "system"


class InventoryState(BaseModel):
    items: list[InventoryItem] = []
    transactions: list[InventoryTransaction] = []
    module_status: ModuleStatus = ModuleStatus.NOMINAL

    @property
    def total_item_count(self) -> int:
        return len(self.items)

    @property
    def low_stock_items(self) -> list[str]:
        return [it.name for it in self.items if it.is_low]


class Equipment(BaseModel):
    id: str
    name: str
    category: EquipmentCategory
    model: str = ""
    install_date: datetime = Field(default_factory=datetime.now)
    last_maintenance: datetime = Field(default_factory=datetime.now)
    runtime_hours: float = 0.0
    maintenance_interval_hours: float = 500.0
    estimated_lifetime_hours: float = 50000.0
    status: ModuleStatus = ModuleStatus.NOMINAL
    degradation_pct: float = 0.0
    critical_spare_parts: list[str] = []

    @property
    def hours_since_maintenance(self) -> float:
        return self.runtime_hours

    @property
    def maintenance_overdue(self) -> bool:
        return self.hours_since_maintenance >= self.maintenance_interval_hours

    @property
    def lifetime_remaining_hours(self) -> float:
        return max(0.0, self.estimated_lifetime_hours - self.runtime_hours)

    @property
    def health_pct(self) -> float:
        return max(0.0, 100.0 - self.degradation_pct)


class MaintenanceRecord(BaseModel):
    id: str = ""
    equipment_id: str
    timestamp: datetime = Field(default_factory=datetime.now)
    description: str
    technician: str = "auto"
    parts_used: list[str] = []
    downtime_hours: float = 0.0
    priority: MaintenancePriority = MaintenancePriority.ROUTINE
    cost_credits: float = 0.0
    restored_health_pct: float = 100.0


class EquipmentState(BaseModel):
    equipment_list: list[Equipment] = []
    maintenance_history: list[MaintenanceRecord] = []
    module_status: ModuleStatus = ModuleStatus.NOMINAL

    @property
    def overdue_count(self) -> int:
        return sum(1 for e in self.equipment_list if e.maintenance_overdue)

    @property
    def offline_count(self) -> int:
        return sum(1 for e in self.equipment_list if e.status == ModuleStatus.OFFLINE)

# ──────────────────────────────────────────────
#  Events / Decisions / Crises
# ──────────────────────────────────────────────

class EventType(str, Enum):
    RESOURCE = "resource"
    MAINTENANCE = "maintenance"
    ENVIRONMENTAL = "environmental"
    SOCIAL = "social"
    EXPLORATION = "exploration"
    SCIENCE = "science"
    CRISIS = "crisis"

class DecisionOption(BaseModel):
    id: str
    label: str
    description: str = ""
    effects: dict[str, float] = {}
    inventory_effects: dict[str, float] = {}
    equipment_effects: dict[str, str] = {}
    crew_morale_delta: int = 0
    success_probability: float = 1.0
    failure_effects: dict[str, float] = {}
    is_risky: bool = False

class GameEvent(BaseModel):
    id: str = ""
    timestamp: datetime = Field(default_factory=datetime.now)
    event_type: EventType
    title: str
    description: str
    severity: AlertLevel = AlertLevel.WARNING
    options: list[DecisionOption] = []
    resolved: bool = False
    chosen_option_id: str | None = None
    triggered_by: str = "system"
    tick_created: int = 0
    tick_expires: int | None = None

    def is_expired(self, current_tick: int) -> bool:
        if self.tick_expires is None:
            return False
        return current_tick >= self.tick_expires

class GoalCategory(str, Enum):
    SURVIVAL = "survival"
    STABILITY = "stability"
    EFFICIENCY = "efficiency"
    EXPANSION = "expansion"
    SELF_SUFFICIENCY = "self_sufficiency"
    RESILIENCE = "resilience"
    CUSTOM = "custom"

class GoalStatus(str, Enum):
    ACTIVE = "active"
    COMPLETED = "completed"
    FAILED = "failed"

class GoalCondition(BaseModel):
    metric: str
    operator: str = ">="
    value: float

class Goal(BaseModel):
    id: str = ""
    title: str
    description: str = ""
    category: GoalCategory = GoalCategory.CUSTOM
    conditions: list[GoalCondition] = []
    reward_effects: dict[str, float] = {}
    status: GoalStatus = GoalStatus.ACTIVE
    progress_pct: float = 0.0
    deadline_ticks: int | None = None
    created_tick: int = 0
    completed_tick: int | None = None
    failure_reason: str = ""

# ──────────────────────────────────────────────
#  Optimus Robots & SpaceX Landing
# ──────────────────────────────────────────────

class RobotClass(str, Enum):
    OPTIMUS_GEN2 = "optimus_gen2"
    OPTIMUS_CARGO = "optimus_cargo"
    OPTIMUS_EVA = "optimus_eva"
    OPTIMUS_LAB = "optimus_lab"

class RobotTaskType(str, Enum):
    MAINTENANCE = "maintenance"
    CONSTRUCTION = "construction"
    EVA = "eva"
    CARGO = "cargo"
    INSPECTION = "inspection"
    SCIENCE = "science"
    CHARGING = "charging"
    IDLE = "idle"

class Robot(BaseModel):
    id: str
    name: str
    model: RobotClass = RobotClass.OPTIMUS_GEN2
    status: ModuleStatus = ModuleStatus.NOMINAL
    battery_kwh: float = 50.0
    battery_capacity_kwh: float = 60.0
    task: RobotTaskType = RobotTaskType.IDLE
    task_progress_pct: float = 0.0
    runtime_hours: float = 0.0
    maintenance_interval_hours: float = 1000.0
    degradation_pct: float = 0.0
    location: str = "habitat"
    specialization: list[str] = []

    @property
    def battery_pct(self) -> float:
        return (self.battery_kwh / self.battery_capacity_kwh * 100) if self.battery_capacity_kwh > 0 else 0.0

    @property
    def health_pct(self) -> float:
        return max(0.0, 100.0 - self.degradation_pct)

    @property
    def needs_charge(self) -> bool:
        return self.battery_pct < 20.0

    @property
    def needs_maintenance(self) -> bool:
        return self.runtime_hours >= self.maintenance_interval_hours

class LandingShip(BaseModel):
    id: str = ""
    name: str
    ship_type: str = "starship"
    payload: str = ""
    payload_items: dict[str, float] = Field(default_factory=dict)
    crew_aboard: int = 0
    phase: str = "inbound"
    success_pct: float = 0.0
    fuel_remaining_pct: float = 100.0
    damage_pct: float = 0.0
    eta_ticks: int = 0
    event_id: str = ""

class RobotFleet(BaseModel):
    robots: list[Robot] = []
    total_tasks_completed: int = 0
    total_runtime_hours: float = 0.0
    charging_demand_kw: float = 0.0

    @property
    def active_robots(self) -> list[Robot]:
        return [r for r in self.robots if r.status not in (ModuleStatus.OFFLINE, ModuleStatus.CRITICAL)]

    @property
    def idle_robots(self) -> list[Robot]:
        return [r for r in self.robots if r.task == RobotTaskType.IDLE]

    @property
    def available_robots(self) -> list[Robot]:
        return [r for r in self.robots if r.task == RobotTaskType.IDLE and not r.needs_charge]

class GameState(BaseModel):
    pending_events: list[GameEvent] = []
    resolved_events: list[GameEvent] = []
    goals: list[Goal] = []
    crew_morale: float = 80.0
    total_crises: int = 0
    total_crises_resolved: int = 0
    robot_fleet: RobotFleet = Field(default_factory=RobotFleet)
    landing_ships: list[LandingShip] = []
    landing_log: list[LandingShip] = []

class SystemStatus(BaseModel):
    timestamp: datetime = Field(default_factory=datetime.now)
    tick_count: int = 0
    crew_count: int = 10
    energy: EnergyState = Field(default_factory=EnergyState)
    water: WaterState = Field(default_factory=WaterState)
    air: AirState = Field(default_factory=AirState)
    inventory: InventoryState = Field(default_factory=InventoryState)
    equipment: EquipmentState = Field(default_factory=EquipmentState)
    alerts: list[Alert] = []
    game_state: GameState = Field(default_factory=GameState)

    @property
    def overall_status(self) -> ModuleStatus:
        statuses = [
            self.energy.module_status,
            self.water.module_status,
            self.air.module_status,
            self.inventory.module_status,
            self.equipment.module_status,
        ]
        order = {"nominal": 0, "degraded": 1, "critical": 2, "offline": 3}
        worst = max(statuses, key=lambda s: order.get(s.value, 0))
        return worst
