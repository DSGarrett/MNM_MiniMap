import pygame
from PIL import Image


class MapRenderer:
    """Loads a map image and renders a zoomed/panned viewport."""

    def __init__(self, image_path):
        self.image_path = image_path
        self.full_width = 0
        self.full_height = 0
        self.mipmaps = []  # list of (pygame.Surface, scale_factor)
        self.zoom = 0.15  # how much of the map fits in the viewport (lower = more zoomed in)
        self.center_x = 0.5  # center of viewport in normalized map coords [0..1]
        self.center_y = 0.5
        self.follow_player = True
        self._load_image(image_path)

    def _load_image(self, path):
        pil_img = Image.open(path).convert("RGB")
        self.full_width, self.full_height = pil_img.size

        # Generate mipmap pyramid: full, 1/2, 1/4, 1/8
        scales = [1.0, 0.5, 0.25, 0.125]
        self.mipmaps = []
        for s in scales:
            w = max(1, int(self.full_width * s))
            h = max(1, int(self.full_height * s))
            resized = pil_img.resize((w, h), Image.LANCZOS)
            # Convert PIL -> pygame Surface
            surf = pygame.image.fromstring(
                resized.tobytes(), resized.size, "RGB"
            )
            self.mipmaps.append((surf, s))

        pil_img.close()

    def _pick_mipmap(self, viewport_width, viewport_height):
        """Choose the best mipmap level for current zoom."""
        # The visible region in full-res pixels
        vis_w = self.full_width * self.zoom
        vis_h = self.full_height * self.zoom
        # We want a mipmap where the visible region is close to viewport size
        # i.e. mipmap_scale * full_width ~ viewport_width / zoom
        desired_scale = max(viewport_width / max(vis_w, 1),
                           viewport_height / max(vis_h, 1))

        best = self.mipmaps[0]
        for surf, s in self.mipmaps:
            if s >= desired_scale * 0.5:
                best = (surf, s)
        return best

    def set_zoom(self, zoom):
        self.zoom = max(0.02, min(2.0, zoom))

    def adjust_zoom(self, delta):
        self.set_zoom(self.zoom + delta)

    def set_center(self, nx, ny):
        """Set the viewport center in normalized [0..1] map coordinates."""
        self.center_x = max(0.0, min(1.0, nx))
        self.center_y = max(0.0, min(1.0, ny))

    def pan(self, dx_pixels, dy_pixels, viewport_width, viewport_height):
        """Pan by pixel delta (from mouse drag). Converts to normalized coords."""
        vis_w = self.full_width * self.zoom
        vis_h = self.full_height * self.zoom
        # How many full-res pixels per screen pixel
        scale_x = vis_w / viewport_width
        scale_y = vis_h / viewport_height
        self.center_x -= (dx_pixels * scale_x) / self.full_width
        self.center_y -= (dy_pixels * scale_y) / self.full_height
        self.center_x = max(0.0, min(1.0, self.center_x))
        self.center_y = max(0.0, min(1.0, self.center_y))

    def center_on_pixel(self, px, py):
        """Center viewport on a specific map pixel coordinate."""
        self.center_x = px / self.full_width
        self.center_y = py / self.full_height
        self.center_x = max(0.0, min(1.0, self.center_x))
        self.center_y = max(0.0, min(1.0, self.center_y))

    def render(self, target_surface):
        """Render the visible portion of the map onto target_surface."""
        vw = target_surface.get_width()
        vh = target_surface.get_height()

        mip_surf, mip_scale = self._pick_mipmap(vw, vh)
        mip_w = mip_surf.get_width()
        mip_h = mip_surf.get_height()

        # Visible region in full-res pixels
        vis_w = self.full_width * self.zoom
        vis_h = self.full_height * self.zoom

        # Top-left of visible region in full-res coords
        left = self.center_x * self.full_width - vis_w / 2
        top = self.center_y * self.full_height - vis_h / 2

        # Convert to mipmap coords
        mleft = int(left * mip_scale)
        mtop = int(top * mip_scale)
        mvis_w = int(vis_w * mip_scale)
        mvis_h = int(vis_h * mip_scale)

        # Clamp to mipmap bounds
        src_x = max(0, mleft)
        src_y = max(0, mtop)
        src_right = min(mip_w, mleft + mvis_w)
        src_bottom = min(mip_h, mtop + mvis_h)
        src_w = src_right - src_x
        src_h = src_bottom - src_y

        if src_w <= 0 or src_h <= 0:
            return

        # Where on the viewport this should be drawn (handle edges)
        dst_x = 0 if mleft >= 0 else int(-mleft * vw / mvis_w)
        dst_y = 0 if mtop >= 0 else int(-mtop * vh / mvis_h)
        dst_w = int(src_w * vw / max(mvis_w, 1))
        dst_h = int(src_h * vh / max(mvis_h, 1))

        if dst_w <= 0 or dst_h <= 0:
            return

        # Extract and scale the visible region
        sub = mip_surf.subsurface(pygame.Rect(src_x, src_y, src_w, src_h))
        scaled = pygame.transform.smoothscale(sub, (dst_w, dst_h))
        target_surface.blit(scaled, (dst_x, dst_y))

    def screen_to_map_pixel(self, screen_x, screen_y, viewport_width, viewport_height):
        """Convert a screen position to full-res map pixel coordinates."""
        vis_w = self.full_width * self.zoom
        vis_h = self.full_height * self.zoom
        left = self.center_x * self.full_width - vis_w / 2
        top = self.center_y * self.full_height - vis_h / 2
        map_px = left + (screen_x / viewport_width) * vis_w
        map_py = top + (screen_y / viewport_height) * vis_h
        return map_px, map_py

    def map_pixel_to_screen(self, map_px, map_py, viewport_width, viewport_height):
        """Convert full-res map pixel coords to screen position."""
        vis_w = self.full_width * self.zoom
        vis_h = self.full_height * self.zoom
        left = self.center_x * self.full_width - vis_w / 2
        top = self.center_y * self.full_height - vis_h / 2
        sx = ((map_px - left) / vis_w) * viewport_width
        sy = ((map_py - top) / vis_h) * viewport_height
        return sx, sy
