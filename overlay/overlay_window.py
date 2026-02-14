import pygame
import win32api
import win32con
import win32gui
import ctypes


# Color key for transparency (magenta)
COLORKEY = (255, 0, 255)


class OverlayWindow:
    """Transparent, borderless, always-on-top pygame window using Win32 APIs."""

    def __init__(self, x=100, y=100, width=400, height=400):
        self.x = x
        self.y = y
        self.width = width
        self.height = height
        self.hwnd = None
        self.screen = None
        self.click_through = False
        self.visible = True
        self._init_pygame()
        self._init_win32()

    def _init_pygame(self):
        import os
        os.environ["SDL_VIDEO_WINDOW_POS"] = f"{self.x},{self.y}"
        pygame.init()
        self.screen = pygame.display.set_mode(
            (self.width, self.height), pygame.NOFRAME
        )
        pygame.display.set_caption("MnM Minimap")

    def _init_win32(self):
        self.hwnd = pygame.display.get_wm_info()["window"]

        # Get current extended style
        ex_style = win32gui.GetWindowLong(self.hwnd, win32con.GWL_EXSTYLE)

        # Set layered + toolwindow (hides from taskbar) + topmost
        ex_style |= win32con.WS_EX_LAYERED | win32con.WS_EX_TOOLWINDOW
        win32gui.SetWindowLong(self.hwnd, win32con.GWL_EXSTYLE, ex_style)

        # Set magenta as the transparent color key
        win32gui.SetLayeredWindowAttributes(
            self.hwnd, win32api.RGB(*COLORKEY), 0, win32con.LWA_COLORKEY
        )

        # Always on top
        win32gui.SetWindowPos(
            self.hwnd,
            win32con.HWND_TOPMOST,
            self.x, self.y,
            self.width, self.height,
            win32con.SWP_SHOWWINDOW,
        )

    def set_click_through(self, enabled):
        """Toggle click-through mode (WS_EX_TRANSPARENT)."""
        self.click_through = enabled
        ex_style = win32gui.GetWindowLong(self.hwnd, win32con.GWL_EXSTYLE)
        if enabled:
            ex_style |= win32con.WS_EX_TRANSPARENT
        else:
            ex_style &= ~win32con.WS_EX_TRANSPARENT
        win32gui.SetWindowLong(self.hwnd, win32con.GWL_EXSTYLE, ex_style)

    def set_visible(self, visible):
        """Show or hide the overlay."""
        self.visible = visible
        if visible:
            win32gui.ShowWindow(self.hwnd, win32con.SW_SHOW)
        else:
            win32gui.ShowWindow(self.hwnd, win32con.SW_HIDE)

    def toggle_visible(self):
        self.set_visible(not self.visible)

    def toggle_click_through(self):
        self.set_click_through(not self.click_through)

    def move_window(self, x, y):
        """Move window to absolute screen position."""
        self.x = x
        self.y = y
        win32gui.SetWindowPos(
            self.hwnd,
            win32con.HWND_TOPMOST,
            self.x, self.y,
            self.width, self.height,
            win32con.SWP_NOSIZE | win32con.SWP_SHOWWINDOW,
        )

    def resize(self, width, height):
        """Resize the overlay window."""
        self.width = max(200, width)
        self.height = max(200, height)
        self.screen = pygame.display.set_mode(
            (self.width, self.height), pygame.NOFRAME
        )
        # Re-apply win32 settings after mode change
        self._init_win32()

    def get_position(self):
        return self.x, self.y

    def get_size(self):
        return self.width, self.height

    def clear(self):
        """Fill with transparency color key."""
        self.screen.fill(COLORKEY)

    def flip(self):
        pygame.display.flip()

    def cleanup(self):
        pygame.quit()
