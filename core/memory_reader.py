import math
import pymem
import pymem.process
from core.il2cpp_helpers import read_vector3


# Offsets to reach Client.mine from GameAssembly.dll base:
#   base + 0x546D3F8  -> Il2CppClass* (Client TypeInfo)
#   Il2CppClass* + 0xB8 -> static_fields*
#   static_fields* + 0x0 -> Client.mine*
CLIENT_CHAIN = [0x546D3F8, 0xB8, 0x0]

# From Client.mine:
#   + 0xC0  -> KinematicController*
#   KC* + 0x100 -> lastFramePosition (Vector3)
KC_OFFSET = 0xC0
POSITION_OFFSET = 0x100

# Client.facing is at offset 0x384 from Client.mine
FACING_OFFSET = 0x384


class MemoryReader:
    """Attaches to mnm.exe and reads player position + facing from game memory."""

    def __init__(self, config):
        self.config = config
        self.pm = None
        self.dll_base = 0
        self.attached = False
        self.last_position = (0.0, 0.0, 0.0)
        self.last_facing = 0.0
        self.last_zone = ""
        self._client_mine = 0

        mem_cfg = config.get("memory", {})
        self.process_name = mem_cfg.get("process_name", "mnm.exe")
        self.dll_name = mem_cfg.get("dll_name", "GameAssembly.dll")

    def attach(self):
        try:
            self.pm = pymem.Pymem(self.process_name)
            module = pymem.process.module_from_name(
                self.pm.process_handle, self.dll_name
            )
            if module:
                self.dll_base = module.lpBaseOfDll
                self.attached = True
                return True
            else:
                self.attached = False
                return False
        except Exception:
            self.attached = False
            self.pm = None
            return False

    def detach(self):
        if self.pm:
            try:
                self.pm.close_process()
            except Exception:
                pass
        self.pm = None
        self.attached = False
        self._client_mine = 0

    def _resolve_client_mine(self):
        """Follow pointer chain to get Client.mine address."""
        addr = self.dll_base
        for offset in CLIENT_CHAIN:
            addr = addr + offset
            ptr = self.pm.read_longlong(addr)
            if ptr == 0:
                return 0
            addr = ptr
        return addr

    def read_position(self):
        """Read player position from KinematicController.lastFramePosition.

        Returns (x, y, z) tuple or None.
        """
        if not self.attached or not self.pm:
            return None

        try:
            client = self._resolve_client_mine()
            if client == 0:
                return None
            self._client_mine = client

            kc = self.pm.read_longlong(client + KC_OFFSET)
            if kc == 0:
                return None

            pos = read_vector3(self.pm, kc + POSITION_OFFSET)
            if pos is not None:
                self.last_position = pos
            return pos
        except Exception:
            return None

    def read_facing(self):
        """Read Client.facing (float, already in degrees).

        Returns heading in degrees or None.
        """
        if not self.attached or not self.pm:
            return None

        try:
            client = self._client_mine
            if client == 0:
                client = self._resolve_client_mine()
                if client == 0:
                    return None

            facing_deg = self.pm.read_float(client + FACING_OFFSET)
            # Normalize to 0-360
            facing_deg = facing_deg % 360.0
            self.last_facing = facing_deg
            return facing_deg
        except Exception:
            return None

    def read_zone_name(self):
        return self.last_zone

    def is_game_running(self):
        if not self.pm:
            return False
        try:
            self.pm.read_bytes(self.dll_base, 1)
            return True
        except Exception:
            self.attached = False
            return False
