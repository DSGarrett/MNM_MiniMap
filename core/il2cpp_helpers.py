import struct


def read_pointer(pm, address):
    """Read a 64-bit pointer from process memory."""
    try:
        return pm.read_longlong(address)
    except Exception:
        return 0


def read_float(pm, address):
    """Read a 32-bit float from process memory."""
    try:
        return pm.read_float(address)
    except Exception:
        return 0.0


def read_vector3(pm, address):
    """Read a Vector3 (3 consecutive floats: x, y, z) from memory."""
    try:
        data = pm.read_bytes(address, 12)
        x, y, z = struct.unpack("<fff", data)
        return x, y, z
    except Exception:
        return None


def follow_pointer_chain(pm, base, offsets):
    """Follow a chain of pointer offsets starting from base address.

    Example: follow_pointer_chain(pm, dll_base, [0x1234, 0x10, 0x48])
    reads: dll_base+0x1234 -> ptr1+0x10 -> ptr2+0x48
    """
    addr = base
    for i, offset in enumerate(offsets):
        addr = addr + offset
        # Don't dereference the last offset (that's where we read the value)
        if i < len(offsets) - 1:
            addr = read_pointer(pm, addr)
            if addr == 0:
                return None
    return addr


def read_il2cpp_string(pm, string_ptr):
    """Read an IL2CPP string object.

    IL2CPP string layout:
    +0x00: MethodTable pointer
    +0x08: sync block
    +0x10: length (int32)
    +0x14: chars (UTF-16LE)
    """
    if string_ptr == 0:
        return None
    try:
        length = pm.read_int(string_ptr + 0x10)
        if length <= 0 or length > 1024:
            return None
        raw = pm.read_bytes(string_ptr + 0x14, length * 2)
        return raw.decode("utf-16-le")
    except Exception:
        return None
