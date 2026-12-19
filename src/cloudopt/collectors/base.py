"""Base interface for cloud collectors."""

from abc import ABC, abstractmethod

from cloudopt.models import ResourceFinding


class BaseCollector(ABC):
    """Read-only source of resource findings."""

    @abstractmethod
    def collect(self) -> list[ResourceFinding]:
        """Collect findings from the configured provider."""
