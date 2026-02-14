import time
import threading
from core.memory_reader import MemoryReader


class PositionProvider:
    """Abstract base for position providers."""

    def get_position(self):
        """Returns (x, y, z) or None."""
        raise NotImplementedError

    def get_facing(self):
        """Returns facing in degrees or None."""
        return None

    def get_zone(self):
        """Returns zone name string or empty string."""
        return ""

    def start(self):
        pass

    def stop(self):
        pass


class MemoryPositionProvider(PositionProvider):
    """Reads player position from game memory in a background thread."""

    def __init__(self, config):
        self.config = config
        self.reader = MemoryReader(config)
        self.position = None
        self.facing = None
        self.zone = ""
        self.running = False
        self._thread = None
        self._lock = threading.Lock()
        self.update_interval = config.get("memory", {}).get(
            "update_interval_ms", 100
        ) / 1000.0
        self.connected = False
        self.error_msg = ""

    def start(self):
        """Start the background reader thread."""
        self.running = True
        self._thread = threading.Thread(target=self._read_loop, daemon=True)
        self._thread.start()

    def stop(self):
        """Stop the background reader thread."""
        self.running = False
        if self._thread:
            self._thread.join(timeout=2.0)
        self.reader.detach()

    def _read_loop(self):
        while self.running:
            if not self.reader.attached:
                success = self.reader.attach()
                with self._lock:
                    self.connected = success
                    if not success:
                        self.error_msg = "Cannot attach to game"
                if not success:
                    time.sleep(2.0)  # retry every 2s
                    continue

            if not self.reader.is_game_running():
                self.reader.detach()
                with self._lock:
                    self.connected = False
                    self.error_msg = "Game process lost"
                time.sleep(2.0)
                continue

            pos = self.reader.read_position()
            facing = self.reader.read_facing()
            zone = self.reader.read_zone_name()
            with self._lock:
                if pos is not None:
                    self.position = pos
                    self.error_msg = ""
                else:
                    self.error_msg = "Cannot read position (offsets may be wrong)"
                if facing is not None:
                    self.facing = facing
                self.zone = zone

            time.sleep(self.update_interval)

    def get_position(self):
        with self._lock:
            return self.position

    def get_facing(self):
        with self._lock:
            return self.facing

    def get_zone(self):
        with self._lock:
            return self.zone


class ManualPositionProvider(PositionProvider):
    """Manual position entry for testing/fallback."""

    def __init__(self):
        self.position = (0.0, 0.0, 0.0)
        self.zone = "Night Harbor"

    def set_position(self, x, y, z):
        self.position = (x, y, z)

    def set_zone(self, zone):
        self.zone = zone

    def get_position(self):
        return self.position

    def get_zone(self):
        return self.zone
