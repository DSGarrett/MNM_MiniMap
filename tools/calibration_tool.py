"""Interactive calibration tool for mapping game coordinates to map pixel coordinates.

Usage: python -m tools.calibration_tool

Instructions:
1. Stand at a known landmark in-game, use /loc to get game coordinates
2. Click the same landmark on the map image
3. Enter the game coordinates when prompted
4. Repeat for 2+ points
5. Press Enter with empty input when done to compute and save the transform
"""

import json
import os
import sys
import pygame
from PIL import Image

# Add parent to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from map.coordinate_mapper import CoordinateMapper


CONFIG_PATH = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    "config", "config.json"
)


def load_config():
    with open(CONFIG_PATH, "r") as f:
        return json.load(f)


def save_config(config):
    with open(CONFIG_PATH, "w") as f:
        json.dump(config, f, indent=4)


def run_calibration():
    config = load_config()

    # Determine map image path
    map_dir = config.get("map_images_dir", ".")
    zone = config.get("default_zone", "Night Harbor")
    zone_maps = config.get("zone_maps", {})
    map_file = zone_maps.get(zone, "")
    if not map_file:
        print(f"No map file configured for zone '{zone}'")
        return

    image_path = os.path.join(map_dir, map_file)
    if not os.path.exists(image_path):
        print(f"Map image not found: {image_path}")
        return

    print(f"Loading map: {image_path}")
    print("=" * 60)
    print("CALIBRATION TOOL")
    print("=" * 60)
    print("1. Click a landmark on the map")
    print("2. Enter game coordinates (from /loc) in the console")
    print("3. Repeat for 2+ points")
    print("4. Press 'C' to compute transform and save")
    print("5. Press 'R' to reset all points")
    print("6. Press ESC to quit without saving")
    print()
    print("Navigation:")
    print("  Scroll wheel: zoom in/out")
    print("  Left-drag: pan")
    print()

    # Load image
    pil_img = Image.open(image_path).convert("RGB")
    full_w, full_h = pil_img.size

    # Create display
    pygame.init()
    screen_w, screen_h = 1200, 900
    screen = pygame.display.set_mode((screen_w, screen_h))
    pygame.display.set_caption(f"MnM Minimap Calibration - {zone}")
    clock = pygame.time.Clock()
    font = pygame.font.SysFont("consolas", 16)

    # Create a scaled pygame surface for display
    display_scale = min(screen_w / full_w, screen_h / full_h) * 0.9
    zoom = display_scale
    pan_x, pan_y = 0.0, 0.0

    # Pre-generate a medium resolution surface for display
    preview_scale = min(1.0, 2400 / full_w)
    pw = int(full_w * preview_scale)
    ph = int(full_h * preview_scale)
    preview_img = pil_img.resize((pw, ph), Image.LANCZOS)
    preview_surf = pygame.image.fromstring(preview_img.tobytes(), preview_img.size, "RGB")
    pil_img.close()

    mapper = CoordinateMapper()
    mapper.load_from_config(config)
    points = list(mapper.calibration_points)

    dragging = False
    last_mouse = (0, 0)
    waiting_for_coords = False
    last_click_pixel = (0, 0)

    running = True
    while running:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
            elif event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE:
                    running = False
                elif event.key == pygame.K_c:
                    if len(points) >= 2:
                        mapper.calibration_points = points
                        mapper.compute_transform()
                        mapper.save_to_config(config)
                        save_config(config)
                        print(f"\nTransform computed from {len(points)} points and saved!")
                        print(f"  scale_x={mapper.scale_x:.6f}, offset_x={mapper.offset_x:.2f}")
                        print(f"  scale_z={mapper.scale_z:.6f}, offset_z={mapper.offset_z:.2f}")
                    else:
                        print("Need at least 2 points to compute transform!")
                elif event.key == pygame.K_r:
                    points.clear()
                    print("All calibration points cleared.")
            elif event.type == pygame.MOUSEBUTTONDOWN:
                if event.button == 1 and not waiting_for_coords:
                    # Left click on map - get pixel coordinates
                    mx, my = event.pos
                    # Convert screen pos to full-res map pixel
                    map_px = (mx - pan_x) / zoom
                    map_py = (my - pan_y) / zoom
                    if 0 <= map_px <= full_w and 0 <= map_py <= full_h:
                        last_click_pixel = (map_px, map_py)
                        waiting_for_coords = True
                        print(f"\nClicked map pixel: ({map_px:.1f}, {map_py:.1f})")
                        print("Enter game coordinates (X Z) from /loc: ", end="", flush=True)
                elif event.button == 3:
                    dragging = True
                    last_mouse = event.pos
            elif event.type == pygame.MOUSEBUTTONUP:
                if event.button == 3:
                    dragging = False
            elif event.type == pygame.MOUSEMOTION:
                if dragging:
                    dx = event.pos[0] - last_mouse[0]
                    dy = event.pos[1] - last_mouse[1]
                    pan_x += dx
                    pan_y += dy
                    last_mouse = event.pos
            elif event.type == pygame.MOUSEWHEEL:
                # Zoom towards mouse position
                mx, my = pygame.mouse.get_pos()
                old_zoom = zoom
                factor = 1.15 if event.y > 0 else 1 / 1.15
                zoom *= factor
                zoom = max(0.01, min(5.0, zoom))
                # Adjust pan so the point under the mouse stays fixed
                pan_x = mx - (mx - pan_x) * (zoom / old_zoom)
                pan_y = my - (my - pan_y) * (zoom / old_zoom)

        # Check for console input (non-blocking)
        if waiting_for_coords:
            import msvcrt
            if msvcrt.kbhit():
                # Read a full line
                line = ""
                while True:
                    ch = msvcrt.getwch()
                    if ch in ('\r', '\n'):
                        print()
                        break
                    elif ch == '\x08':  # backspace
                        if line:
                            line = line[:-1]
                            sys.stdout.write('\b \b')
                            sys.stdout.flush()
                    else:
                        line += ch
                        sys.stdout.write(ch)
                        sys.stdout.flush()

                waiting_for_coords = False
                parts = line.strip().split()
                if len(parts) >= 2:
                    try:
                        gx = float(parts[0])
                        gz = float(parts[1])
                        px, py = last_click_pixel
                        points.append((gx, gz, px, py))
                        print(f"  Added point #{len(points)}: game({gx}, {gz}) -> pixel({px:.1f}, {py:.1f})")
                    except ValueError:
                        print("  Invalid coordinates, try again.")
                else:
                    print("  Cancelled (need two numbers: X Z)")

        # Render
        screen.fill((40, 40, 40))

        # Draw map
        disp_w = int(pw * zoom / preview_scale)
        disp_h = int(ph * zoom / preview_scale)
        if disp_w > 0 and disp_h > 0:
            scaled = pygame.transform.smoothscale(preview_surf, (disp_w, disp_h))
            screen.blit(scaled, (int(pan_x), int(pan_y)))

        # Draw calibration points
        for i, (gx, gz, px, py) in enumerate(points):
            sx = int(px * zoom + pan_x)
            sy = int(py * zoom + pan_y)
            pygame.draw.circle(screen, (255, 0, 0), (sx, sy), 8, 2)
            pygame.draw.circle(screen, (255, 255, 0), (sx, sy), 3)
            label = font.render(f"#{i+1} ({gx:.0f},{gz:.0f})", True, (255, 255, 0))
            screen.blit(label, (sx + 12, sy - 8))

        # Draw pending click
        if waiting_for_coords:
            px, py = last_click_pixel
            sx = int(px * zoom + pan_x)
            sy = int(py * zoom + pan_y)
            pygame.draw.circle(screen, (0, 255, 0), (sx, sy), 10, 2)

        # HUD
        hud_lines = [
            f"Points: {len(points)}  |  Zoom: {zoom:.3f}  |  C=Compute  R=Reset  ESC=Quit",
        ]
        if waiting_for_coords:
            hud_lines.append(">>> Enter game coords in console (X Z) <<<")
        for i, line in enumerate(hud_lines):
            text = font.render(line, True, (255, 255, 255))
            screen.blit(text, (10, 10 + i * 20))

        pygame.display.flip()
        clock.tick(30)

    pygame.quit()


if __name__ == "__main__":
    run_calibration()
