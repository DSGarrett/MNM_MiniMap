"""Probe game memory to find the player position pointer chain.

This script attaches to mnm.exe, reads the Client.mine static field,
and attempts to read localInterpolatedServerPosition from it.
"""
import struct
import pymem
import pymem.process

PROCESS_NAME = "mnm.exe"
DLL_NAME = "GameAssembly.dll"

# From Il2CppDumper output:
# Client.Client_TypeInfo RVA = 0x546D3F8 (pointer to Il2CppClass*)
# Client.mine is a static field at offset 0x0 in Client's static fields
# localInterpolatedServerPosition is at offset 0x280 in Entity

CLIENT_TYPEINFO_RVA = 0x546D3F8

# IL2CPP Il2CppClass structure - static_fields offset
# This varies by IL2CPP version. Common values: 0xB8, 0xC0, 0xC8
# For metadata version 31, try several
STATIC_FIELDS_OFFSETS_TO_TRY = [0xB8, 0xC0, 0xC8, 0xD0, 0xD8]

# Client.mine offset within static fields
CLIENT_MINE_OFFSET = 0x0

# localInterpolatedServerPosition offset within Entity
POSITION_OFFSET = 0x280


def read_ptr(pm, addr):
    try:
        return pm.read_longlong(addr)
    except:
        return 0


def read_vector3(pm, addr):
    try:
        data = pm.read_bytes(addr, 12)
        return struct.unpack("<fff", data)
    except:
        return None


def main():
    print(f"Attaching to {PROCESS_NAME}...")
    pm = pymem.Pymem(PROCESS_NAME)
    module = pymem.process.module_from_name(pm.process_handle, DLL_NAME)
    if not module:
        print("ERROR: Could not find GameAssembly.dll")
        return

    base = module.lpBaseOfDll
    print(f"GameAssembly.dll base: 0x{base:X}")

    # Read the Il2CppClass* pointer for Client
    typeinfo_addr = base + CLIENT_TYPEINFO_RVA
    print(f"\nClient_TypeInfo at: 0x{typeinfo_addr:X}")

    il2cpp_class_ptr = read_ptr(pm, typeinfo_addr)
    print(f"Il2CppClass*: 0x{il2cpp_class_ptr:X}")

    if il2cpp_class_ptr == 0:
        print("ERROR: Il2CppClass pointer is null")
        return

    # Try different offsets for static_fields
    print(f"\nTrying static_fields offsets...")
    for sf_offset in STATIC_FIELDS_OFFSETS_TO_TRY:
        static_fields_ptr = read_ptr(pm, il2cpp_class_ptr + sf_offset)
        if static_fields_ptr == 0:
            print(f"  +0x{sf_offset:X}: null")
            continue

        # Read Client.mine from static_fields + 0x0
        client_mine = read_ptr(pm, static_fields_ptr + CLIENT_MINE_OFFSET)
        if client_mine == 0:
            print(f"  +0x{sf_offset:X}: static_fields=0x{static_fields_ptr:X}, Client.mine=null")
            continue

        # Try to read position
        pos = read_vector3(pm, client_mine + POSITION_OFFSET)
        if pos is None:
            print(f"  +0x{sf_offset:X}: static_fields=0x{static_fields_ptr:X}, Client.mine=0x{client_mine:X}, pos=read_error")
            continue

        x, y, z = pos
        # Sanity check - position should be reasonable game coordinates
        # (not extreme values, not all zeros unless standing at origin)
        reasonable = all(abs(v) < 100000 for v in pos)

        print(f"  +0x{sf_offset:X}: static_fields=0x{static_fields_ptr:X}, Client.mine=0x{client_mine:X}")
        print(f"    Position: X={x:.2f}, Y={y:.2f}, Z={z:.2f} {'<-- LOOKS GOOD!' if reasonable else '(unreasonable?)'}")

        if reasonable and not (x == 0 and y == 0 and z == 0):
            print(f"\n*** FOUND WORKING CHAIN ***")
            print(f"  static_fields_offset = 0x{sf_offset:X}")
            print(f"  Pointer chain from GameAssembly.dll base:")
            print(f"    1. base + 0x{CLIENT_TYPEINFO_RVA:X} -> Il2CppClass*")
            print(f"    2. Il2CppClass* + 0x{sf_offset:X} -> static_fields*")
            print(f"    3. static_fields* + 0x{CLIENT_MINE_OFFSET:X} -> Client.mine*")
            print(f"    4. Client.mine* + 0x{POSITION_OFFSET:X} -> Vector3(X, Y, Z)")
            return sf_offset

    # If the TypeInfo approach didn't work, try EntityList._entities approach
    print("\n\nTrying EntityList approach...")
    ENTITYLIST_TYPEINFO_RVA = 0x53F6470
    typeinfo_addr2 = base + ENTITYLIST_TYPEINFO_RVA
    il2cpp_class2 = read_ptr(pm, typeinfo_addr2)
    print(f"EntityList Il2CppClass*: 0x{il2cpp_class2:X}")

    for sf_offset in STATIC_FIELDS_OFFSETS_TO_TRY:
        static_fields_ptr = read_ptr(pm, il2cpp_class2 + sf_offset)
        if static_fields_ptr == 0:
            continue

        # _entities is at offset 0x0 in EntityList static fields
        entities_list = read_ptr(pm, static_fields_ptr + 0x0)
        # _entityDictionary is at offset 0x18
        entity_dict = read_ptr(pm, static_fields_ptr + 0x18)

        print(f"  +0x{sf_offset:X}: static_fields=0x{static_fields_ptr:X}")
        print(f"    _entities=0x{entities_list:X}, _entityDictionary=0x{entity_dict:X}")

    pm.close_process()


if __name__ == "__main__":
    main()
