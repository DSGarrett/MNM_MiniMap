import math
import pygame


class PlayerMarker:
    """Draws a colored arrow/dot at the player's position on the minimap."""

    def __init__(self, color=(0, 255, 0), size=10, outline_color=(0, 0, 0), outline_width=2):
        self.color = color
        self.size = size
        self.outline_color = outline_color
        self.outline_width = outline_width
        self.heading = 0.0  # degrees, 0=north, clockwise

    def draw(self, surface, screen_x, screen_y, heading=None):
        """Draw the player marker at the given screen position."""
        if heading is not None:
            self.heading = heading

        sx = int(screen_x)
        sy = int(screen_y)
        r = self.size

        # Draw as a directional arrow
        angle_rad = math.radians(self.heading - 90)  # -90 so 0=north (up)
        # Arrow tip
        tip_x = sx + int(r * 1.4 * math.cos(angle_rad))
        tip_y = sy + int(r * 1.4 * math.sin(angle_rad))
        # Two base corners
        base_angle1 = angle_rad + math.pi * 0.75
        base_angle2 = angle_rad - math.pi * 0.75
        b1x = sx + int(r * math.cos(base_angle1))
        b1y = sy + int(r * math.sin(base_angle1))
        b2x = sx + int(r * math.cos(base_angle2))
        b2y = sy + int(r * math.sin(base_angle2))

        points = [(tip_x, tip_y), (b1x, b1y), (sx, sy), (b2x, b2y)]

        # Outline
        if self.outline_width > 0:
            pygame.draw.polygon(surface, self.outline_color, points, self.outline_width)

        # Fill
        pygame.draw.polygon(surface, self.color, points, 0)

    def draw_dot(self, surface, screen_x, screen_y):
        """Draw a simple dot marker (fallback)."""
        sx = int(screen_x)
        sy = int(screen_y)
        if self.outline_width > 0:
            pygame.draw.circle(surface, self.outline_color, (sx, sy),
                             self.size + self.outline_width)
        pygame.draw.circle(surface, self.color, (sx, sy), self.size)
