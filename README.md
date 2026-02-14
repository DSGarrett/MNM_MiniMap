# MnM Minimap Overlay

A transparent overlay minimap for **Monsters and Memories** that displays your real-time position and facing direction on the zone map.

![Python 3.13+](https://img.shields.io/badge/Python-3.13+-blue) ![Windows](https://img.shields.io/badge/Platform-Windows-lightgrey)

## Features

- Transparent, always-on-top overlay window
- Real-time player position read directly from game memory
- Directional arrow showing which way your character is facing
- Zoom and pan controls
- Follow-player mode (auto-centers on your position)
- Click-through mode (interact with the game through the overlay)
- Global hotkeys for toggling visibility and zoom
- Draggable/repositionable window
- Saves window position and size between sessions
- Supports calibration for accurate coordinate mapping

## Requirements

- **Windows 10/11**
- **Python 3.10+**
- **Monsters and Memories** running

## Installation

1. **Clone or download** this folder to your machine.

2. **Install dependencies:**

   ```
   pip install -r requirements.txt
   ```

   This installs: `pygame`, `Pillow`, `pymem`, `pywin32`, `keyboard`, `pystray`

3. **Place your map image** in the `Map_images` directory (or update `map_images_dir` in `config/config.json` to point to your map images folder). The Night Harbor map should be named `Night_harbor_V2.jpg`.

## Usage

### Running the Overlay

Make sure Monsters and Memories is running, then:

```
python main.py
```

The minimap overlay will appear as a transparent window on top of your game. Your position is read automatically from game memory.

### Controls

| Input | Action |
|---|---|
| **Left-drag** | Pan the map |
| **Right-drag** | Move the overlay window |
| **Scroll wheel** | Zoom in/out |
| **Middle-click** | Toggle follow-player mode |
| **Ctrl+M** | Toggle overlay visibility |
| **Ctrl+Shift+M** | Toggle click-through mode |
| **Ctrl+=** | Zoom in |
| **Ctrl+-** | Zoom out |
| **ESC** | Quit |

### Status Bar

The bottom of the overlay shows:
- **X/Z coordinates** - your current game position
- **Z:0.15** - current zoom level
- **FOLLOW** - follow-player mode is active
- **CLICK-THRU** - click-through mode is active (overlay ignores mouse input)
- **MEM:OK** - successfully reading game memory
- **MEM:--** - waiting to connect to game process

## Configuration

All settings are stored in `config/config.json` and saved automatically on exit.

### Window Settings

```json
"window": {
    "x": 100,
    "y": 100,
    "width": 400,
    "height": 400
}
```

Position and size of the overlay. Saved automatically when you close the app.

### Zone Maps

```json
"zone_maps": {
    "Night Harbor": "Night_harbor_V2.jpg",
    "Night Harbor 1-4": "Night_harbor_V2.jpg"
}
```

Maps zone names to image filenames inside `map_images_dir`. Add entries here as you obtain maps for other zones.

### Player Marker

```json
"player_marker": {
    "color": [0, 255, 0],
    "size": 10,
    "outline_color": [0, 0, 0],
    "outline_width": 2
}
```

Customize the arrow color (RGB), size, and outline.

### Hotkeys

```json
"hotkeys": {
    "toggle_visible": "ctrl+m",
    "toggle_click_through": "ctrl+shift+m",
    "zoom_in": "ctrl+=",
    "zoom_out": "ctrl+-"
}
```

Change key combinations as needed. Uses the [keyboard](https://github.com/boppreh/keyboard) library syntax.

## Calibration

The overlay needs to know how game coordinates map to pixel positions on the map image. A pre-configured calibration for Night Harbor is included, but if you need to recalibrate (e.g., after a game update or for a new zone):

### Interactive Calibration Tool

```
cd mnm_minimap
python -m tools.calibration_tool
```

1. The tool opens the map image in a window.
2. **Navigate**: scroll to zoom, right-drag to pan.
3. **Click a landmark** on the map that you can identify in-game.
4. **Enter your game coordinates** (X Z) in the console (use `/loc` in-game or read from the overlay HUD).
5. Repeat for at least **3 points** spread across the map for best accuracy.
6. Press **C** to compute the transform and save it.
7. Press **ESC** to quit.

**Tips:**
- Use 3+ points spread far apart for the most accurate mapping.
- The map is rotated ~90 degrees relative to game coordinates - this is normal and handled by the affine transform.
- Identifiable landmarks like gate markers, building corners, and dock tips work well.

## Memory Reading

The overlay reads your character's position directly from game memory using these pointer chains:

```
GameAssembly.dll
  + 0x546D3F8  -> Client TypeInfo (Il2CppClass*)
  + 0xB8       -> static_fields*
  + 0x0        -> Client.mine* (your character)
  + 0xC0       -> KinematicController*
  + 0x100      -> lastFramePosition (Vector3: X, Y, Z)

Client.mine + 0x384 -> facing (float, degrees)
```

### After a Game Update

If the game updates and the overlay stops tracking your position, the memory offsets may have changed. To find new offsets:

1. **Run Il2CppDumper** on the updated `GameAssembly.dll` and `global-metadata.dat`:
   ```
   Il2CppDumper.exe "path/to/GameAssembly.dll" "path/to/global-metadata.dat" output_dir
   ```

2. **Search `dump.cs`** for the key classes and their field offsets:
   - `Client.mine` (static field in the `Client` class)
   - `Entity.kinematicController` (field offset)
   - `KinematicController.lastFramePosition` (field offset)
   - `Client.facing` (field offset)

3. **Search `script.json`** for `Client.Client_TypeInfo` to find the new TypeInfo RVA.

4. **Update `config/config.json`** with the new offsets. The `pointer_chain_offsets` array follows this pattern:
   ```json
   ["TypeInfo_RVA", "0xB8", "0x0", "KC_offset", "position_offset"]
   ```
   The `0xB8` (static_fields offset in Il2CppClass) is unlikely to change between versions.

## Project Structure

```
mnm_minimap/
├── main.py                     # Entry point and main game loop
├── requirements.txt            # Python dependencies
├── config/
│   └── config.json             # All settings, calibration, and memory offsets
├── core/
│   ├── memory_reader.py        # Attaches to mnm.exe, reads position and facing
│   ├── position_provider.py    # Background thread for memory reading + manual fallback
│   └── il2cpp_helpers.py       # IL2CPP pointer chain and data reading utilities
├── map/
│   ├── map_renderer.py         # Map image loading, mipmap pyramid, viewport rendering
│   ├── coordinate_mapper.py    # 2D affine transform between game and pixel coordinates
│   └── player_marker.py        # Directional arrow marker rendering
├── overlay/
│   ├── overlay_window.py       # Transparent always-on-top window via Win32 APIs
│   ├── input_handler.py        # Mouse drag, scroll, and click handling
│   └── hotkey_manager.py       # Global hotkey registration
└── tools/
    ├── calibration_tool.py     # Interactive calibration GUI
    └── probe_memory.py         # Memory offset discovery utility
```

## Troubleshooting

**Overlay doesn't appear:**
- Make sure the game is running before starting the overlay.
- Run as administrator if the overlay fails to attach to the game process.

**Position not tracking (MEM:--):**
- The game must be fully loaded into a zone (past the login/character select screen).
- If the game was updated, memory offsets may need to be refreshed (see Memory Reading section).

**Arrow in wrong position:**
- Recalibrate using the calibration tool with 3+ well-spaced landmarks.

**Hotkeys not working:**
- The `keyboard` library requires the script to run with appropriate permissions.
- Try running as administrator.

**Performance:**
- The overlay runs at 30 FPS by default. Adjust `fps` in config if needed.
- The mipmap pyramid ensures smooth rendering even with the large map image.
