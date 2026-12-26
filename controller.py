"""Per-controller connection and entity identity."""

from _thread import LockType
from dataclasses import dataclass, field
from threading import Lock

from homeassistant.util import slugify

from .const import DOMAIN
from .heatpump_engine import heatpump_engine


def endpoint_id(host: str, port: int) -> str:
    """Identify a configured TCP endpoint consistently."""
    return f"{host.casefold().rstrip('.')}:{port}"


@dataclass
class HeatPumpController:
    """Share one connection among the sensors of a single controller."""

    host: str
    port: int
    name: str
    legacy_names: bool
    instance_id: str
    engine: heatpump_engine = field(default_factory=heatpump_engine, init=False)
    _poll_lock: LockType = field(default_factory=Lock, init=False, repr=False)

    def state_id(self, name: str) -> str:
        """Keep legacy state IDs or add the controller's name suffix."""
        suffix = "" if self.legacy_names else f"_{slugify(self.name)}"
        return f"{DOMAIN}.{name}{suffix}"

    def sensor_unique_id(self, index: str) -> str:
        """Preserve existing sensor IDs and isolate additional controllers."""
        prefix = "baba-cafe:4322" if self.legacy_names else f"{DOMAIN}:{self.instance_id}"
        return f"{prefix}:{index}"

    def poll_for_stats(self) -> None:
        """Serialize sensor polling over this controller's socket."""
        with self._poll_lock:
            self.engine.poll_for_stats(self.host, self.port)

    def close(self) -> None:
        """Close the connection after any active poll finishes."""
        with self._poll_lock:
            self.engine.sock.close()
