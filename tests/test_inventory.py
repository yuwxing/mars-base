"""Tests for the Inventory module."""

import pytest
from core.inventory import InventoryModule
from models import InventoryItem, ResourceCategory, ModuleStatus, SystemStatus
from data.seed import create_inventory


class TestInventoryModule:
    def test_initial_state(self):
        im = InventoryModule(create_inventory())
        assert im.state.total_item_count == len(create_inventory())
        assert im.state.module_status == ModuleStatus.NOMINAL

    def test_add_item(self):
        im = InventoryModule()
        item = InventoryItem(id="test-1", name="Test Item", category=ResourceCategory.TOOL,
                             quantity=10, unit="units", min_threshold=2, max_capacity=50)
        im.add_item(item)
        assert len(im.items) == 1
        assert im.items["test-1"].quantity == 10

    def test_consume(self):
        im = InventoryModule()
        item = InventoryItem(id="f1", name="Food", category=ResourceCategory.FOOD,
                             quantity=100, unit="kg", min_threshold=10, max_capacity=500,
                             consumption_rate_per_day=0)
        im.add_item(item)
        actual = im.consume("f1", 10, "test")
        assert actual == -10
        assert im.items["f1"].quantity == 90

    def test_consume_below_zero(self):
        im = InventoryModule()
        item = InventoryItem(id="f1", name="Food", category=ResourceCategory.FOOD,
                             quantity=5, unit="kg", min_threshold=10, max_capacity=500)
        im.add_item(item)
        actual = im.consume("f1", 20, "overdraw")
        assert im.items["f1"].quantity == 0  # clamped
        assert abs(actual) == 5

    def test_restock(self):
        im = InventoryModule()
        item = InventoryItem(id="r1", name="Resource", category=ResourceCategory.RAW_MATERIAL,
                             quantity=50, unit="kg", min_threshold=10, max_capacity=100)
        im.add_item(item)
        actual = im.restock("r1", 30, "supply_drop")
        assert actual == 30
        assert im.items["r1"].quantity == 80

    def test_restock_to_capacity(self):
        im = InventoryModule()
        item = InventoryItem(id="r1", name="Resource", category=ResourceCategory.RAW_MATERIAL,
                             quantity=90, unit="kg", min_threshold=10, max_capacity=100)
        im.add_item(item)
        actual = im.restock("r1", 30, "overflow_test")
        assert actual == 10  # only 10 fit
        assert im.items["r1"].quantity == 100

    def test_low_stock_detection(self):
        im = InventoryModule()
        item = InventoryItem(id="l1", name="LowItem", category=ResourceCategory.MEDICAL,
                             quantity=3, unit="units", min_threshold=10, max_capacity=50)
        im.add_item(item)
        assert item.is_low
        assert "LowItem" in im.state.low_stock_items

    def test_find_by_category(self):
        im = InventoryModule()
        im.add_item(InventoryItem(id="a1", name="ToolA", category=ResourceCategory.TOOL,
                                  quantity=5, unit="u", min_threshold=1, max_capacity=20))
        im.add_item(InventoryItem(id="a2", name="MedA", category=ResourceCategory.MEDICAL,
                                  quantity=5, unit="u", min_threshold=1, max_capacity=20))
        tools = im.find_by_category(ResourceCategory.TOOL)
        assert len(tools) == 1
        assert tools[0].name == "ToolA"

    def test_transaction_tracking(self):
        im = InventoryModule()
        item = InventoryItem(id="tr1", name="Tracked", category=ResourceCategory.TOOL,
                             quantity=100, unit="u", min_threshold=10, max_capacity=500)
        im.add_item(item)
        im.consume("tr1", 15, "usage")
        im.restock("tr1", 5, "replenish")
        assert len(im.transactions) == 2
        assert im.transactions[0].delta == -15
        assert im.transactions[1].delta == 5

    def test_daily_consumption_simulation(self):
        items = [InventoryItem(id="dc1", name="Consumable", category=ResourceCategory.FOOD,
                               quantity=1000, unit="u", min_threshold=100, max_capacity=5000,
                               consumption_rate_per_day=0.5)]
        im = InventoryModule(items)
        ss = SystemStatus(crew_count=10)
        im.update(24.0, ss)
        # 0.5/crew/day * 10 crew * 1 day = 5 consumed
        assert im.items["dc1"].quantity == 995
