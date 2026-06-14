from __future__ import annotations

from datetime import datetime
from abc import ABC, abstractmethod
from models import SystemStatus, Alert, AlertLevel, ModuleStatus


class BaseModule(ABC):
    """Abstract base for all life-support modules."""

    def __init__(self) -> None:
        self.alerts: list[Alert] = []

    @abstractmethod
    def update(self, hours: float, system: SystemStatus) -> None:
        """Advance module simulation by *hours*."""

    @abstractmethod
    def get_status(self) -> dict:
        """Return a snapshot of internal state."""

    def reset_alerts(self) -> None:
        self.alerts.clear()

    def _warn(self, module: str, message: str, level: AlertLevel = AlertLevel.WARNING) -> None:
        alert = Alert(module=module, level=level, message=message)
        self.alerts.append(alert)
