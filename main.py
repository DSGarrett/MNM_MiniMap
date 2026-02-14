"""MnM Minimap Overlay - Main Entry Point

Transparent overlay that displays a minimap with the player's real-time position
for Monsters and Memories.

Usage: python D:/mnmlauncher/mnm_minimap/main.py
"""

import json
import os
import sys
import time
import pygame

# Ensure project root is on path
PROJECT_DIR = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, PROJECT_DIR)

from overlay.overlay_window import OverlayWindow, COLORKEY
from overlay.input_handler import InputHandler
from overlay.hotkey_manager import HotkeyManager
from map.map_renderer import MapRenderer
from map.coordinate_mapper import CoordinateMapper
from map.player_marker import PlayerMarker
from core.position_provider import MemoryPositionProvider, ManualPositionProvider

CONFIG_PATH = os.path.join(PROJECT_DIR, "config", "config.json")


def load_config():
    with open(CONFIG_PATH, "r") as f:
        return json.load(f)


def save_config(config):
    with open(CONFIG_PATH, "w") as f:
        json.dump(config, f, indent=4)


class MinimapApp:
    def __init__(self):
        self.config = load_config()
        self.running = True

        # Initialize components
        win_cfg = self.config.get("window", {})
        self.overlay = OverlayWindow(
            x=win_cfg.get("x", 100),
            y=win_cfg.get("y", 100),
            width=win_cfg.get("width", 400),
            height=win_cfg.get("height", 400),
        )

        # Load map
        map_dir = self.config.get("map_images_dir", ".")
        zone = self.config.get("default_zone", "Night Harbor")
        zone_maps = self.config.get("zone_maps", {})
        map_file = zone_maps.get(zone, "")
        image_path = os.path.join(map_dir, map_file)

        if not os.path.exists(image_path):
            print(f"ERROR: Map image not found: {image_path}")
            sys.exit(1)

        self.map_renderer = MapRenderer(image_path)
        zoom_cfg = self.config.get("zoom", {})
        self.map_renderer.set_zoom(zoom_cfg.get("default", 0.15))

        # Coordinate mapper
        self.coord_mapper = CoordinateMapper()
        self.coord_mapper.load_from_config(self.config)

        # Player marker
        marker_cfg = self.config.get("player_marker", {})
        self.player_marker = PlayerMarker(
            color=tuple(marker_cfg.get("color", [0, 255, 0])),
            size=marker_cfg.get("size", 10),
            outline_color=tuple(marker_cfg.get("outline_color", [0, 0, 0])),
            outline_width=marker_cfg.get("outline_width", 2),
        )

        # Input handler
        self.input_handler = InputHandler(self.overlay, self.map_renderer)

        # Position provider - try memory first, fall back to manual
        self.memory_provider = MemoryPositionProvider(self.config)
        self.manual_provider = ManualPositionProvider()
        self.use_memory = True
        self.position_provider = self.memory_provider

        # Hotkeys
        self.hotkey_manager = HotkeyManager()
        self._setup_hotkeys()

        # HUD font
        self.font = pygame.font.SysFont("consolas", 13)

        # FPS
        self.clock = pygame.time.Clock()
        self.target_fps = self.config.get("fps", 30)

        # For border rendering
        self.border_color = (60, 60, 60)
        self.border_width = 2

    def _setup_hotkeys(self):
        hk = self.config.get("hotkeys", {})
        self.hotkey_manager.register(
            hk.get("toggle_visible", "ctrl+m"),
            self.overlay.toggle_visible
        )
        self.hotkey_manager.register(
            hk.get("toggle_click_through", "ctrl+shift+m"),
            self._toggle_click_through
        )
        self.hotkey_manager.register(
            hk.get("zoom_in", "ctrl+="),
            lambda: self.map_renderer.adjust_zoom(-self.map_renderer.zoom * 0.15)
        )
        self.hotkey_manager.register(
            hk.get("zoom_out", "ctrl+-"),
            lambda: self.map_renderer.adjust_zoom(self.map_renderer.zoom * 0.15)
        )

    def _toggle_click_through(self):
        self.overlay.toggle_click_through()

    def run(self):
        print("MnM Minimap Overlay starting...")
        print(f"  Map: {self.config.get('default_zone', '?')}")
        print(f"  Window: {self.overlay.width}x{self.overlay.height}")
        print(f"  Hotkeys: Ctrl+M=toggle, Ctrl+Shift+M=click-through")
        print(f"  Mouse: Left-drag=pan, Right-drag=move, Scroll=zoom, Middle=follow")
        print()

        # Start memory reader in background
        self.memory_provider.start()

        try:
            self._main_loop()
        except KeyboardInterrupt:
            pass
        finally:
            self._shutdown()

    def _main_loop(self):
        while self.running:
            # Process events
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    self.running = False
                    break
                elif event.type == pygame.KEYDOWN:
                    if event.key == pygame.K_ESCAPE:
                        self.running = False
                        break
                    elif event.key == pygame.K_F5:
                        # Toggle between memory and manual provider
                        self.use_memory = not self.use_memory
                        if self.use_memory:
                            self.position_provider = self.memory_provider
                        else:
                            self.position_provider = self.manual_provider
                self.input_handler.handle_event(event)

            if not self.running:
                break

            # Get player position and facing
            pos = self.position_provider.get_position()
            facing = self.position_provider.get_facing()
            player_screen_pos = None
            map_heading = None

            if pos is not None:
                game_x, game_y, game_z = pos
                pixel_x, pixel_y = self.coord_mapper.game_to_pixel(game_x, game_z)

                # Auto-center on player if follow mode
                if self.map_renderer.follow_player:
                    self.map_renderer.center_on_pixel(pixel_x, pixel_y)

                # Compute screen position for marker
                vw, vh = self.overlay.get_size()
                sx, sy = self.map_renderer.map_pixel_to_screen(
                    pixel_x, pixel_y, vw, vh
                )
                player_screen_pos = (sx, sy)

                # Convert game heading to map heading
                if facing is not None:
                    map_heading = self.coord_mapper.game_heading_to_map_heading(facing)

            # Render
            self.overlay.clear()
            screen = self.overlay.screen
            vw, vh = self.overlay.get_size()

            # Draw map
            # Create a sub-surface for the map area (inside border)
            b = self.border_width
            map_rect = pygame.Rect(b, b, vw - 2 * b, vh - 2 * b)
            map_surface = screen.subsurface(map_rect)
            self.map_renderer.render(map_surface)

            # Draw player marker
            if player_screen_pos is not None:
                sx, sy = player_screen_pos
                self.player_marker.draw(screen, sx, sy, heading=map_heading)

            # Draw border
            pygame.draw.rect(screen, self.border_color,
                           (0, 0, vw, vh), self.border_width)

            # Draw HUD text
            self._draw_hud(screen, pos)

            self.overlay.flip()
            self.clock.tick(self.target_fps)

    def _draw_hud(self, surface, position):
        """Draw heads-up display info."""
        vw, vh = self.overlay.get_size()
        y = vh - 18
        parts = []

        # Position
        if position:
            x, _, z = position
            parts.append(f"X:{x:.1f} Z:{z:.1f}")
        else:
            parts.append("No position")

        # Zoom level
        parts.append(f"Z:{self.map_renderer.zoom:.2f}")

        # Follow mode
        if self.map_renderer.follow_player:
            parts.append("FOLLOW")

        # Click-through
        if self.overlay.click_through:
            parts.append("CLICK-THRU")

        # Memory status
        if self.use_memory:
            if self.memory_provider.connected:
                parts.append("MEM:OK")
            else:
                parts.append("MEM:--")
        else:
            parts.append("MANUAL")

        text = "  |  ".join(parts)
        # Draw with shadow for readability
        shadow = self.font.render(text, True, (0, 0, 0))
        surface.blit(shadow, (6, y + 1))
        rendered = self.font.render(text, True, (200, 200, 200))
        surface.blit(rendered, (5, y))

    def _shutdown(self):
        """Clean shutdown - save config and release resources."""
        print("Shutting down...")

        # Save window position/size
        self.config["window"]["x"] = self.overlay.x
        self.config["window"]["y"] = self.overlay.y
        self.config["window"]["width"] = self.overlay.width
        self.config["window"]["height"] = self.overlay.height
        save_config(self.config)

        self.hotkey_manager.cleanup()
        self.memory_provider.stop()
        self.overlay.cleanup()
        print("Goodbye!")


def main():
    app = MinimapApp()
    app.run()


if __name__ == "__main__":
    main()
