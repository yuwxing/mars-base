"""Seed / simulation data for a 10-100 crew Mars base."""

from datetime import datetime, timedelta
from models import (
    PowerSource, PowerSourceType, WaterTank, WaterType,
    InventoryItem, ResourceCategory,
    Equipment, EquipmentCategory,
)


def create_power_sources() -> list[PowerSource]:
    """Realistic power infrastructure for a Mars base."""
    return [
        PowerSource(
            id="pv-field-a", name="Solar Array Field A",
            source_type=PowerSourceType.SOLAR_PANEL,
            rated_capacity_kw=50.0, current_output_kw=0.0,
            battery_capacity_kwh=0, battery_current_kwh=0,
        ),
        PowerSource(
            id="pv-field-b", name="Solar Array Field B",
            source_type=PowerSourceType.SOLAR_PANEL,
            rated_capacity_kw=50.0, current_output_kw=0.0,
            battery_capacity_kwh=0, battery_current_kwh=0,
        ),
        PowerSource(
            id="rtg-1", name="RTG Generator #1",
            source_type=PowerSourceType.NUCLEAR_RTG,
            rated_capacity_kw=15.0, current_output_kw=0.0,
            battery_capacity_kwh=0, battery_current_kwh=0,
        ),
        PowerSource(
            id="rtg-2", name="RTG Generator #2",
            source_type=PowerSourceType.NUCLEAR_RTG,
            rated_capacity_kw=15.0, current_output_kw=0.0,
            battery_capacity_kwh=0, battery_current_kwh=0,
        ),
        PowerSource(
            id="battery-bank", name="Main Battery Bank",
            source_type=PowerSourceType.BATTERY,
            rated_capacity_kw=100.0, current_output_kw=0.0,
            battery_capacity_kwh=300.0, battery_current_kwh=240.0,
        ),
        PowerSource(
            id="fc-reserve", name="Reserve Fuel Cell",
            source_type=PowerSourceType.FUEL_CELL,
            rated_capacity_kw=20.0, current_output_kw=0.0,
            battery_capacity_kwh=0, battery_current_kwh=0,
        ),
    ]


def create_water_tanks() -> list[WaterTank]:
    return [
        WaterTank(id="tank-potable-1", name="Potable Water Tank A",
                  water_type=WaterType.POTABLE, capacity_l=10000, current_volume_l=8500, purity_ppm=5.0),
        WaterTank(id="tank-potable-2", name="Potable Water Tank B",
                  water_type=WaterType.POTABLE, capacity_l=10000, current_volume_l=9200, purity_ppm=3.0),
        WaterTank(id="tank-grey-1", name="Grey Water Holding",
                  water_type=WaterType.GREY, capacity_l=5000, current_volume_l=1200, purity_ppm=200.0),
        WaterTank(id="tank-brine-1", name="Brine Storage",
                  water_type=WaterType.BRINE, capacity_l=3000, current_volume_l=800, purity_ppm=5000.0),
        WaterTank(id="tank-fresh-1", name="ISRU Raw Water",
                  water_type=WaterType.FRESH, capacity_l=8000, current_volume_l=3000, purity_ppm=150.0),
    ]


def create_inventory() -> list[InventoryItem]:
    """Comprehensive inventory for base operations."""
    now = datetime.now()
    return [
        # ── Food ──
        InventoryItem(id="food-001", name="Freeze-Dried Meals (1-person/day)",
                      category=ResourceCategory.FOOD, quantity=1200, unit="meals",
                      min_threshold=300, max_capacity=5000, consumption_rate_per_day=1.0,
                      notes="One unit = one person-day"),
        InventoryItem(id="food-002", name="Protein Supplement",
                      category=ResourceCategory.FOOD, quantity=80, unit="kg",
                      min_threshold=20, max_capacity=300, consumption_rate_per_day=0.03),
        InventoryItem(id="food-003", name="Hydroponic Vegetables",
                      category=ResourceCategory.FOOD, quantity=15, unit="kg",
                      min_threshold=5, max_capacity=50, consumption_rate_per_day=0.15),
        InventoryItem(id="food-004", name="Fortified Beverage Mix",
                      category=ResourceCategory.FOOD, quantity=60, unit="kg",
                      min_threshold=15, max_capacity=200, consumption_rate_per_day=0.02),
        # ── Medical ──
        InventoryItem(id="med-001", name="First Aid Kit (Standard)",
                      category=ResourceCategory.MEDICAL, quantity=25, unit="kits",
                      min_threshold=5, max_capacity=50, consumption_rate_per_day=0.01),
        InventoryItem(id="med-002", name="Pharmaceuticals (Broad)",
                      category=ResourceCategory.MEDICAL, quantity=30, unit="kg",
                      min_threshold=5, max_capacity=100, consumption_rate_per_day=0.005),
        InventoryItem(id="med-003", name="Surgical Supplies",
                      category=ResourceCategory.MEDICAL, quantity=10, unit="sets",
                      min_threshold=2, max_capacity=20, consumption_rate_per_day=0.001),
        InventoryItem(id="med-004", name="Water Purification Tablets",
                      category=ResourceCategory.MEDICAL, quantity=500, unit="tabs",
                      min_threshold=50, max_capacity=2000, consumption_rate_per_day=0.5),
        # ── Spare Parts ──
        InventoryItem(id="sp-001", name="Air Filter Element (HEPA)",
                      category=ResourceCategory.SPARE_PART, quantity=40, unit="units",
                      min_threshold=10, max_capacity=100, consumption_rate_per_day=0.02),
        InventoryItem(id="sp-002", name="Water Filter Membrane",
                      category=ResourceCategory.SPARE_PART, quantity=20, unit="units",
                      min_threshold=5, max_capacity=50, consumption_rate_per_day=0.008),
        InventoryItem(id="sp-003", name="Solar Panel Junction Box",
                      category=ResourceCategory.SPARE_PART, quantity=8, unit="units",
                      min_threshold=2, max_capacity=20, consumption_rate_per_day=0.002),
        InventoryItem(id="sp-004", name="Pump Impeller Kit",
                      category=ResourceCategory.SPARE_PART, quantity=12, unit="kits",
                      min_threshold=3, max_capacity=30, consumption_rate_per_day=0.005),
        InventoryItem(id="sp-005", name="CO₂ Scrubber Canister",
                      category=ResourceCategory.SPARE_PART, quantity=25, unit="units",
                      min_threshold=5, max_capacity=60, consumption_rate_per_day=0.015),
        InventoryItem(id="sp-006", name="Electrical Relay Module",
                      category=ResourceCategory.SPARE_PART, quantity=30, unit="units",
                      min_threshold=8, max_capacity=80, consumption_rate_per_day=0.01),
        InventoryItem(id="sp-007", name="Seal Kit (Habitat Door)",
                      category=ResourceCategory.SPARE_PART, quantity=15, unit="kits",
                      min_threshold=3, max_capacity=30, consumption_rate_per_day=0.003),
        # ── Life Support ──
        InventoryItem(id="ls-001", name="O₂ Canister (High Pressure)",
                      category=ResourceCategory.LIFE_SUPPORT, quantity=10, unit="units",
                      min_threshold=3, max_capacity=30, consumption_rate_per_day=0.01),
        InventoryItem(id="ls-002", name="CO₂ Absorbent (Lithium Hydroxide)",
                      category=ResourceCategory.LIFE_SUPPORT, quantity=50, unit="kg",
                      min_threshold=10, max_capacity=150, consumption_rate_per_day=0.05),
        InventoryItem(id="ls-003", name="Nitrogen Top-Off Tank",
                      category=ResourceCategory.LIFE_SUPPORT, quantity=6, unit="units",
                      min_threshold=1, max_capacity=12, consumption_rate_per_day=0.002),
        # ── Raw Materials ──
        InventoryItem(id="mat-001", name="Regolith Water-Ice",
                      category=ResourceCategory.RAW_MATERIAL, quantity=500, unit="kg",
                      min_threshold=50, max_capacity=2000, consumption_rate_per_day=0),
        InventoryItem(id="mat-002", name="Martian Regolith (Construction)",
                      category=ResourceCategory.RAW_MATERIAL, quantity=2000, unit="kg",
                      min_threshold=200, max_capacity=10000, consumption_rate_per_day=0),
        InventoryItem(id="mat-003", name="3D Printing Filament (PETG)",
                      category=ResourceCategory.RAW_MATERIAL, quantity=100, unit="kg",
                      min_threshold=15, max_capacity=300, consumption_rate_per_day=0.02),
        # ── Tools ──
        InventoryItem(id="tool-001", name="Multi-Tool Kit",
                      category=ResourceCategory.TOOL, quantity=20, unit="kits",
                      min_threshold=5, max_capacity=40, consumption_rate_per_day=0.002),
        InventoryItem(id="tool-002", name="Diagnostic Computer",
                      category=ResourceCategory.TOOL, quantity=8, unit="units",
                      min_threshold=2, max_capacity=15, consumption_rate_per_day=0.001),
        # ── Science ──
        InventoryItem(id="sci-001", name="Geology Sample Containers",
                      category=ResourceCategory.SCIENCE, quantity=100, unit="units",
                      min_threshold=20, max_capacity=300, consumption_rate_per_day=0.01),
        InventoryItem(id="sci-002", name="Lab Analysis Kit",
                      category=ResourceCategory.SCIENCE, quantity=15, unit="kits",
                      min_threshold=3, max_capacity=30, consumption_rate_per_day=0.003),
    ]


def create_equipment() -> list[Equipment]:
    """Equipment manifest for the base."""
    install = datetime.now() - timedelta(days=60)
    maint = datetime.now() - timedelta(days=30)
    return [
        # Power
        Equipment(id="eq-pv-01", name="Solar Array Controller A", category=EquipmentCategory.POWER,
                  model="PV-MPPT-3000", install_date=install, last_maintenance=maint,
                  runtime_hours=1440, maintenance_interval_hours=2000, estimated_lifetime_hours=50000,
                  critical_spare_parts=["sp-003", "sp-006"]),
        Equipment(id="eq-pv-02", name="Solar Array Controller B", category=EquipmentCategory.POWER,
                  model="PV-MPPT-3000", install_date=install, last_maintenance=maint,
                  runtime_hours=1440, maintenance_interval_hours=2000, estimated_lifetime_hours=50000,
                  critical_spare_parts=["sp-003", "sp-006"]),
        Equipment(id="eq-rtg-01", name="RTG Power Converter", category=EquipmentCategory.POWER,
                  model="RTG-PSU-500", install_date=install, last_maintenance=maint,
                  runtime_hours=1440, maintenance_interval_hours=3000, estimated_lifetime_hours=100000,
                  critical_spare_parts=["sp-006"]),
        # Water
        Equipment(id="eq-wp-01", name="Main Water Pump", category=EquipmentCategory.WATER,
                  model="WP-CENT-10K", install_date=install, last_maintenance=maint,
                  runtime_hours=720, maintenance_interval_hours=500, estimated_lifetime_hours=15000,
                  critical_spare_parts=["sp-004"]),
        Equipment(id="eq-wp-02", name="Grey Water Pump", category=EquipmentCategory.WATER,
                  model="WP-GR-5K", install_date=install, last_maintenance=maint,
                  runtime_hours=720, maintenance_interval_hours=500, estimated_lifetime_hours=15000,
                  critical_spare_parts=["sp-004"]),
        Equipment(id="eq-wwtp", name="Water Recycling Unit", category=EquipmentCategory.WATER,
                  model="WR-ISS-V2", install_date=install, last_maintenance=datetime.now() - timedelta(days=10),
                  runtime_hours=480, maintenance_interval_hours=1000, estimated_lifetime_hours=30000,
                  critical_spare_parts=["sp-002", "sp-004"]),
        Equipment(id="eq-isru", name="ISRU Water Extractor", category=EquipmentCategory.WATER,
                  model="ISRU-WEX-200", install_date=install, last_maintenance=maint,
                  runtime_hours=960, maintenance_interval_hours=1000, estimated_lifetime_hours=20000,
                  critical_spare_parts=["sp-004"]),
        # Air
        Equipment(id="eq-o2gen", name="O₂ Generator (Electrolysis)", category=EquipmentCategory.AIR,
                  model="OG-ELEC-500", install_date=install, last_maintenance=maint,
                  runtime_hours=1440, maintenance_interval_hours=1000, estimated_lifetime_hours=25000,
                  critical_spare_parts=["sp-006"]),
        Equipment(id="eq-scrub", name="CO₂ Scrubber (Amine)", category=EquipmentCategory.AIR,
                  model="CS-AM-400", install_date=install, last_maintenance=datetime.now() - timedelta(days=5),
                  runtime_hours=120, maintenance_interval_hours=500, estimated_lifetime_hours=15000,
                  critical_spare_parts=["sp-005"]),
        Equipment(id="eq-hvac", name="HVAC Circulation System", category=EquipmentCategory.AIR,
                  model="HVAC-MARS-MK2", install_date=install, last_maintenance=maint,
                  runtime_hours=1440, maintenance_interval_hours=1000, estimated_lifetime_hours=40000,
                  critical_spare_parts=["sp-001", "sp-006"]),
        Equipment(id="eq-pressure", name="Pressure Regulation System", category=EquipmentCategory.AIR,
                  model="PRS-101", install_date=install, last_maintenance=maint,
                  runtime_hours=1440, maintenance_interval_hours=2000, estimated_lifetime_hours=50000,
                  critical_spare_parts=["sp-006", "sp-007"]),
        # Habitat
        Equipment(id="eq-hab-door", name="Habitat Airlock #1", category=EquipmentCategory.HABITAT,
                  model="AL-DUAL-1", install_date=install, last_maintenance=maint,
                  runtime_hours=200, maintenance_interval_hours=500, estimated_lifetime_hours=20000,
                  critical_spare_parts=["sp-007"]),
        Equipment(id="eq-hab-door2", name="Habitat Airlock #2", category=EquipmentCategory.HABITAT,
                  model="AL-DUAL-1", install_date=install, last_maintenance=maint,
                  runtime_hours=150, maintenance_interval_hours=500, estimated_lifetime_hours=20000,
                  critical_spare_parts=["sp-007"]),
        Equipment(id="eq-lights", name="Habitat Lighting System", category=EquipmentCategory.HABITAT,
                  model="LED-MARS-24V", install_date=install, last_maintenance=maint,
                  runtime_hours=1440, maintenance_interval_hours=3000, estimated_lifetime_hours=80000,
                  critical_spare_parts=[]),
        # Communication
        Equipment(id="eq-comm", name="Deep Space Comm Array", category=EquipmentCategory.COMMUNICATION,
                  model="DSA-X4", install_date=install, last_maintenance=datetime.now() - timedelta(days=15),
                  runtime_hours=360, maintenance_interval_hours=500, estimated_lifetime_hours=50000,
                  critical_spare_parts=["sp-006"]),
        # Vehicle
        Equipment(id="eq-rover", name="Pressurized Rover #1", category=EquipmentCategory.VEHICLE,
                  model="MPRV-6", install_date=install, last_maintenance=datetime.now() - timedelta(days=45),
                  runtime_hours=80, maintenance_interval_hours=200, estimated_lifetime_hours=5000,
                  critical_spare_parts=["sp-006", "sp-007"]),
        # Science
        Equipment(id="eq-lab", name="Habitat Science Lab", category=EquipmentCategory.SCIENCE,
                  model="HSL-MK3", install_date=install, last_maintenance=maint,
                  runtime_hours=600, maintenance_interval_hours=1000, estimated_lifetime_hours=30000,
                  critical_spare_parts=[]),
    ]
