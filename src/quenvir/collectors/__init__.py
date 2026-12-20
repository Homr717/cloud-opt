"""Cloud inventory collectors."""

from quenvir.collectors.aws import AWSCollector
from quenvir.collectors.base import BaseCollector

__all__ = ["BaseCollector", "AWSCollector"]
