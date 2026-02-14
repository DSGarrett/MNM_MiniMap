import math


class CoordinateMapper:
    """Full 2D affine transform between game coordinates (X, Z) and map pixel coordinates.

    The map is rotated relative to game coordinates, so we need cross-terms:
        pixel_x = a * game_x + b * game_z + tx
        pixel_y = c * game_x + d * game_z + ty

    With 2 calibration points, we use a conformal (rotation + uniform scale) constraint:
        a = d, b = -c
    With 3+ points, we solve the full affine via least-squares.
    """

    def __init__(self):
        self.a = 1.0   # px = a*gx + b*gz + tx
        self.b = 0.0
        self.tx = 0.0
        self.c = 0.0   # py = c*gx + d*gz + ty
        self.d = -1.0
        self.ty = 0.0
        self.rotation_deg = 0.0  # map rotation in degrees (for heading adjustment)
        self.calibration_points = []

    def load_from_config(self, config):
        cal = config.get("calibration", {})
        t = cal.get("transform", {})
        self.a = t.get("a", 1.0)
        self.b = t.get("b", 0.0)
        self.tx = t.get("tx", 0.0)
        self.c = t.get("c", 0.0)
        self.d = t.get("d", -1.0)
        self.ty = t.get("ty", 0.0)
        self.rotation_deg = t.get("rotation_deg", 0.0)
        self.calibration_points = [
            tuple(p) for p in cal.get("points", [])
        ]

    def save_to_config(self, config):
        config.setdefault("calibration", {})
        config["calibration"]["transform"] = {
            "a": self.a,
            "b": self.b,
            "tx": self.tx,
            "c": self.c,
            "d": self.d,
            "ty": self.ty,
            "rotation_deg": self.rotation_deg,
        }
        config["calibration"]["points"] = [
            list(p) for p in self.calibration_points
        ]

    def add_calibration_point(self, game_x, game_z, pixel_x, pixel_y):
        self.calibration_points.append((game_x, game_z, pixel_x, pixel_y))

    def compute_transform(self):
        """Compute affine transform from calibration points.

        With exactly 2 points, uses conformal constraint (rotation + uniform scale).
        With 3+ points, solves full affine via least-squares.
        """
        if len(self.calibration_points) < 2:
            raise ValueError("Need at least 2 calibration points")

        if len(self.calibration_points) == 2:
            self._compute_conformal()
        else:
            self._compute_full_affine()

        # Compute the rotation angle for heading adjustment
        self.rotation_deg = math.degrees(math.atan2(-self.b, self.a))

    def _compute_conformal(self):
        """Solve with conformal constraint: a=d, b=-c (rotation + uniform scale)."""
        p1, p2 = self.calibration_points[:2]
        gx1, gz1, px1, py1 = p1
        gx2, gz2, px2, py2 = p2

        dgx = gx2 - gx1
        dgz = gz2 - gz1
        dpx = px2 - px1
        dpy = py2 - py1

        # px = a*gx + b*gz + tx
        # py = -b*gx + a*gz + ty   (conformal: c=-b, d=a)
        #
        # dpx = a*dgx + b*dgz
        # dpy = -b*dgx + a*dgz
        #
        # Solve 2x2 system for a, b:
        det = dgx * dgx + dgz * dgz
        if abs(det) < 1e-12:
            return

        self.a = (dpx * dgx + dpy * dgz) / det
        self.b = (dpx * dgz - dpy * dgx) / det
        self.c = -self.b
        self.d = self.a

        self.tx = px1 - self.a * gx1 - self.b * gz1
        self.ty = py1 - self.c * gx1 - self.d * gz1

    def _compute_full_affine(self):
        """Solve full affine with 3+ points via least-squares."""
        points = self.calibration_points

        # Solve px = a*gx + b*gz + tx  →  [gx, gz, 1] @ [a, b, tx]^T = px
        # Solve py = c*gx + d*gz + ty  →  [gx, gz, 1] @ [c, d, ty]^T = py
        A = [[gx, gz, 1.0] for gx, gz, px, py in points]
        bx = [px for gx, gz, px, py in points]
        by = [py for gx, gz, px, py in points]

        rx = _least_squares_3(A, bx)
        ry = _least_squares_3(A, by)

        self.a, self.b, self.tx = rx
        self.c, self.d, self.ty = ry

    def game_to_pixel(self, game_x, game_z):
        px = self.a * game_x + self.b * game_z + self.tx
        py = self.c * game_x + self.d * game_z + self.ty
        return px, py

    def pixel_to_game(self, pixel_x, pixel_y):
        # Inverse of:  px = a*gx + b*gz + tx,  py = c*gx + d*gz + ty
        det = self.a * self.d - self.b * self.c
        if abs(det) < 1e-12:
            return 0.0, 0.0
        dpx = pixel_x - self.tx
        dpy = pixel_y - self.ty
        gx = (self.d * dpx - self.b * dpy) / det
        gz = (-self.c * dpx + self.a * dpy) / det
        return gx, gz

    def game_heading_to_map_heading(self, game_heading_deg):
        """Convert a game heading (degrees) to map heading.

        Uses the affine transform to rotate the game direction vector into
        map pixel space, then converts to screen bearing (0=up, clockwise).

        Unity convention: facing 0° = +Z, 90° = +X.
        Screen bearing: 0° = up (-Y pixel), 90° = right (+X pixel).
        """
        theta = math.radians(game_heading_deg)
        # Game direction vector for this heading (X, Z components)
        gx_dir = math.sin(theta)
        gz_dir = math.cos(theta)
        # Apply the linear part of the affine to get pixel direction
        dx = self.a * gx_dir + self.b * gz_dir
        dy = self.c * gx_dir + self.d * gz_dir
        # Convert to screen bearing (0=up, clockwise)
        # Up on screen = -dy, right on screen = +dx
        return math.degrees(math.atan2(dx, -dy)) % 360

    def is_calibrated(self):
        return len(self.calibration_points) >= 2


def _least_squares_3(A, b):
    """Solve A @ x = b for x (3 unknowns) via normal equations."""
    n = len(A)
    m = 3

    AtA = [[0.0] * m for _ in range(m)]
    for i in range(m):
        for j in range(m):
            for k in range(n):
                AtA[i][j] += A[k][i] * A[k][j]

    Atb = [0.0] * m
    for i in range(m):
        for k in range(n):
            Atb[i] += A[k][i] * b[k]

    # Solve 3x3 via Cramer's rule
    def det3(M):
        return (M[0][0] * (M[1][1] * M[2][2] - M[1][2] * M[2][1])
              - M[0][1] * (M[1][0] * M[2][2] - M[1][2] * M[2][0])
              + M[0][2] * (M[1][0] * M[2][1] - M[1][1] * M[2][0]))

    D = det3(AtA)
    if abs(D) < 1e-12:
        return [1.0, 0.0, 0.0]

    result = []
    for col in range(m):
        M = [row[:] for row in AtA]
        for row in range(m):
            M[row][col] = Atb[row]
        result.append(det3(M) / D)

    return result
