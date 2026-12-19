"""Cloud inventory collectors."""

from cloudopt.collectors.aws import AWSCollector
from cloudopt.collectors.base import BaseCollector

__all__ = ["BaseCollector", "AWSCollector"]
