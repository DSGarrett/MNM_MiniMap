import pygame
import win32gui


class InputHandler:
    """Handles mouse interactions: pan, move window, zoom, toggle follow."""

    def __init__(self, overlay, map_renderer):
        self.overlay = overlay
        self.map_renderer = map_renderer
        self.left_dragging = False
        self.right_dragging = False
        self.last_mouse_pos = (0, 0)
        self.right_drag_start_win = (0, 0)  # window position at drag start
        self.right_drag_start_mouse = (0, 0)  # screen mouse pos at drag start

    def handle_event(self, event):
        """Process a pygame event. Returns action string or None."""
        if event.type == pygame.MOUSEBUTTONDOWN:
            return self._on_mouse_down(event)
        elif event.type == pygame.MOUSEBUTTONUP:
            return self._on_mouse_up(event)
        elif event.type == pygame.MOUSEMOTION:
            return self._on_mouse_motion(event)
        elif event.type == pygame.MOUSEWHEEL:
            return self._on_scroll(event)
        return None

    def _on_mouse_down(self, event):
        if event.button == 1:  # Left click
            self.left_dragging = True
            self.last_mouse_pos = event.pos
            self.map_renderer.follow_player = False
        elif event.button == 3:  # Right click - move window
            self.right_dragging = True
            # Get absolute screen mouse position
            screen_mouse = win32gui.GetCursorPos()
            self.right_drag_start_mouse = screen_mouse
            self.right_drag_start_win = self.overlay.get_position()
        elif event.button == 2:  # Middle click - toggle follow
            self.map_renderer.follow_player = not self.map_renderer.follow_player
            return "toggle_follow"
        return None

    def _on_mouse_up(self, event):
        if event.button == 1:
            self.left_dragging = False
        elif event.button == 3:
            self.right_dragging = False
        return None

    def _on_mouse_motion(self, event):
        if self.left_dragging:
            dx = event.pos[0] - self.last_mouse_pos[0]
            dy = event.pos[1] - self.last_mouse_pos[1]
            self.last_mouse_pos = event.pos
            vw, vh = self.overlay.get_size()
            self.map_renderer.pan(dx, dy, vw, vh)
            return "pan"
        elif self.right_dragging:
            screen_mouse = win32gui.GetCursorPos()
            dx = screen_mouse[0] - self.right_drag_start_mouse[0]
            dy = screen_mouse[1] - self.right_drag_start_mouse[1]
            new_x = self.right_drag_start_win[0] + dx
            new_y = self.right_drag_start_win[1] + dy
            self.overlay.move_window(new_x, new_y)
            return "move_window"
        return None

    def _on_scroll(self, event):
        step = self.map_renderer.zoom * 0.15
        if event.y > 0:
            self.map_renderer.adjust_zoom(-step)  # scroll up = zoom in (less of map visible)
        elif event.y < 0:
            self.map_renderer.adjust_zoom(step)   # scroll down = zoom out
        return "zoom"
