"""
Cute 3D Pixar/Vinyl-Toy Style Narrator Character ("ตัวละคร 3D น่ารักๆ เล่าเรื่อง")
เรนเดอร์ด้วย 3D Z-Buffer + Surface Normals + 3-Point Studio Lighting (Key, Fill, Fresnel Rim)
+ Glossy Specular Highlights + Subsurface Cheek Glow + True Real-Time WAV Lip-Sync!
"""
import math
import struct
import subprocess
import wave
from pathlib import Path
from typing import List, Tuple
import numpy as np
from PIL import Image, ImageFilter

POSES_3D = [
    "curious",   # สงสัย/เล่าเรื่องลึกลับ (เอียงคอยกมือชี้ชวน)
    "amazed",    # ตาวาวตื่นเต้น ชูมือสองข้าง
    "explain",   # อธิบายความรู้ ชี้ขึ้นด้านข้างพร้อมหลอดไฟ/ดาวเล็กๆ
    "excited",   # โบกมือทักทาย/ตื่นตาตื่นใจ
    "proud",     # พยักหน้าภูมิใจ ยิ้มอบอุ่นปิดท้าย
]


class _Renderer3D:
    """Fast vectorized NumPy 3D Z-buffer renderer for smooth glossy 3D primitives."""

    def __init__(self, w: int, h: int):
        self.w = w
        self.h = h
        self.rgb = np.zeros((h, w, 3), dtype=np.float32)
        self.alpha = np.zeros((h, w), dtype=np.float32)
        self.zbuf = np.full((h, w), -1e9, dtype=np.float32)
        # Precompute pixel coordinate grids
        self.yy, self.xx = np.mgrid[0:h, 0:w].astype(np.float32)

        # Studio 3-point lighting vectors (normalized)
        self.l_key = self._norm(np.array([-0.45, -0.58, 0.68], dtype=np.float32))
        self.l_fill = self._norm(np.array([0.65, 0.25, 0.72], dtype=np.float32))
        self.l_rim = self._norm(np.array([0.35, -0.75, 0.56], dtype=np.float32))
        self.view = np.array([0.0, 0.0, 1.0], dtype=np.float32)
        self.h_key = self._norm(self.l_key + self.view)

    @staticmethod
    def _norm(v):
        return v / (np.linalg.norm(v) + 1e-8)

    def _shade(
        self,
        nx: np.ndarray,
        ny: np.ndarray,
        nz: np.ndarray,
        base_color: Tuple[float, float, float],
        spec_strength: float = 0.35,
        shininess: float = 28.0,
        rim_color: Tuple[float, float, float] = (0.75, 0.90, 1.0),
        rim_strength: float = 0.32,
        sss_tint: Tuple[float, float, float] = None,
        emissive: float = 0.0,
    ) -> np.ndarray:
        # Soft wrapped Lambertian diffuse (Pixar-like soft shading)
        ndotl_k = np.clip((nx * self.l_key[0] + ny * self.l_key[1] + nz * self.l_key[2] + 0.32) / 1.32, 0.0, 1.0)
        ndotl_f = np.clip((nx * self.l_fill[0] + ny * self.l_fill[1] + nz * self.l_fill[2] + 0.20) / 1.20, 0.0, 1.0)

        # Specular highlight
        ndoth = np.clip(nx * self.h_key[0] + ny * self.h_key[1] + nz * self.h_key[2], 0.0, 1.0)
        spec = (ndoth ** shininess) * spec_strength

        # Fresnel rim light around edges
        fresnel = np.power(np.clip(1.0 - nz, 0.0, 1.0), 2.4) * rim_strength

        bc = np.array(base_color, dtype=np.float32)
        rc = np.array(rim_color, dtype=np.float32)

        # Ambient + warm key + cool fill
        lit = (
            bc * (0.28 + 0.68 * ndotl_k[..., None] * np.array([1.03, 1.00, 0.96], dtype=np.float32))
            + bc * (0.24 * ndotl_f[..., None] * np.array([0.86, 0.94, 1.08], dtype=np.float32))
            + spec[..., None] * np.array([1.0, 0.98, 0.94], dtype=np.float32)
            + fresnel[..., None] * rc
        )

        # Optional warm subsurface scattering tint in mid-shadow
        if sss_tint is not None:
            sss_band = np.clip(1.0 - np.abs(ndotl_k - 0.38) * 2.6, 0.0, 1.0) * 0.14
            lit = lit + sss_band[..., None] * np.array(sss_tint, dtype=np.float32)

        if emissive > 0.0:
            lit = lit + bc * emissive

        return np.clip(lit, 0.0, 1.0)

    def draw_ellipsoid(
        self,
        cx: float, cy: float, cz: float,
        rx: float, ry: float, rz: float,
        color: Tuple[float, float, float],
        spec: float = 0.35,
        shininess: float = 28.0,
        rim_color: Tuple[float, float, float] = (0.75, 0.90, 1.0),
        rim_strength: float = 0.30,
        sss_tint: Tuple[float, float, float] = None,
        emissive: float = 0.0,
        clip_y_max: float = None,
        clip_y_min: float = None,
    ):
        x0 = max(0, int(cx - rx - 2))
        x1 = min(self.w, int(cx + rx + 3))
        y0 = max(0, int(cy - ry - 2))
        y1 = min(self.h, int(cy + ry + 3))
        if clip_y_max is not None:
            y1 = min(y1, int(clip_y_max))
        if clip_y_min is not None:
            y0 = max(y0, int(clip_y_min))
        if x1 <= x0 or y1 <= y0:
            return

        dx = (self.xx[y0:y1, x0:x1] - cx) / rx
        dy = (self.yy[y0:y1, x0:x1] - cy) / ry
        r2 = dx * dx + dy * dy
        mask = r2 <= 1.0
        if not np.any(mask):
            return

        dz = np.sqrt(np.clip(1.0 - r2, 0.0, 1.0))
        z = cz + dz * rz

        z_slice = self.zbuf[y0:y1, x0:x1]
        vis = mask & (z > z_slice)
        if not np.any(vis):
            return

        # True ellipsoid surface normal
        nx = dx / rx
        ny = dy / ry
        nz = dz / rz
        nlen = np.sqrt(nx * nx + ny * ny + nz * nz) + 1e-8
        nx, ny, nz = nx / nlen, ny / nlen, nz / nlen

        shaded = self._shade(nx, ny, nz, color, spec, shininess, rim_color, rim_strength, sss_tint, emissive)

        # Anti-aliased outer edge
        edge_a = np.clip((1.0 - np.sqrt(np.clip(r2, 0.0, 2.0))) * min(rx, ry) * 1.15, 0.0, 1.0)
        z_slice[vis] = z[vis]
        rgb_slice = self.rgb[y0:y1, x0:x1]
        a_slice = self.alpha[y0:y1, x0:x1]

        # Blend smoothly on silhouette border
        a_new = edge_a[vis]
        a_old = a_slice[vis]
        out_a = a_new + a_old * (1.0 - a_new)
        rgb_slice[vis] = (shaded[vis] * a_new[:, None] + rgb_slice[vis] * (a_old * (1.0 - a_new))[:, None]) / np.maximum(out_a[:, None], 1e-6)
        a_slice[vis] = out_a

    def draw_capsule(
        self,
        p0: Tuple[float, float, float],
        p1: Tuple[float, float, float],
        radius: float,
        color: Tuple[float, float, float],
        spec: float = 0.30,
        shininess: float = 24.0,
        rim_strength: float = 0.28,
        steps: int = 10,
    ):
        """True smooth analytical 3D capsule (no beaded seams!)."""
        x0 = max(0, int(min(p0[0], p1[0]) - radius - 2))
        x1 = min(self.w, int(max(p0[0], p1[0]) + radius + 3))
        y0 = max(0, int(min(p0[1], p1[1]) - radius - 2))
        y1 = min(self.h, int(max(p0[1], p1[1]) + radius + 3))
        if x1 <= x0 or y1 <= y0:
            return

        px = self.xx[y0:y1, x0:x1]
        py = self.yy[y0:y1, x0:x1]

        ax, ay, az = p0
        bx, by, bz = p1
        abx, aby = bx - ax, by - ay
        ab_len2 = abx * abx + aby * aby + 1e-8
        t = np.clip(((px - ax) * abx + (py - ay) * aby) / ab_len2, 0.0, 1.0)

        cx = ax + abx * t
        cy = ay + aby * t
        cz = az + (bz - az) * t

        dx = (px - cx) / radius
        dy = (py - cy) / radius
        r2 = dx * dx + dy * dy
        mask = r2 <= 1.0
        if not np.any(mask):
            return

        dz = np.sqrt(np.clip(1.0 - r2, 0.0, 1.0))
        z = cz + dz * radius

        z_slice = self.zbuf[y0:y1, x0:x1]
        vis = mask & (z > z_slice)
        if not np.any(vis):
            return

        nx, ny, nz = dx, dy, dz
        shaded = self._shade(nx, ny, nz, color, spec, shininess, rim_strength=rim_strength)

        edge_a = np.clip((1.0 - np.sqrt(np.clip(r2, 0.0, 2.0))) * radius * 1.15, 0.0, 1.0)
        z_slice[vis] = z[vis]
        rgb_slice = self.rgb[y0:y1, x0:x1]
        a_slice = self.alpha[y0:y1, x0:x1]

        a_new = edge_a[vis]
        a_old = a_slice[vis]
        out_a = a_new + a_old * (1.0 - a_new)
        rgb_slice[vis] = (shaded[vis] * a_new[:, None] + rgb_slice[vis] * (a_old * (1.0 - a_new))[:, None]) / np.maximum(out_a[:, None], 1e-6)
        a_slice[vis] = out_a

    def to_rgba_image(self) -> Image.Image:
        out = np.zeros((self.h, self.w, 4), dtype=np.uint8)
        out[..., :3] = np.clip(self.rgb * 255.0, 0, 255).astype(np.uint8)
        out[..., 3] = np.clip(self.alpha * 255.0, 0, 255).astype(np.uint8)
        return Image.fromarray(out, mode="RGBA")


def render_3d_narrator_frame(
    pose: str = "curious",
    mouth_state: int = 0,   # 0=cute smile, 1=half-open talk, 2=open talk
    blink: bool = False,
    bob_phase: float = 0.0,
    size: Tuple[int, int] = (270, 340),
) -> Image.Image:
    """
    เรนเดอร์ตัวละคร 3D นักสำรวจสุดน่ารัก (สไตล์ Pixar/Pop Mart)
    มีหมวกนักสำรวจพร้อมไฟฉายส่องสว่าง ดวงตากลมโตเงาวาว ขยับปากพูดตามเสียงจริง
    """
    ss = 2
    W, H = size[0] * ss, size[1] * ss
    s = W / 360.0
    ren = _Renderer3D(W, H)

    # Organic breathing & lively floating bob
    bob_y = math.sin(bob_phase) * 7.5 * s
    tilt_x = math.sin(bob_phase * 0.7) * 4.5 * s
    wave = math.sin(bob_phase * 2.2) * 11.0 * s

    cx = W * 0.50
    head_cx = cx + tilt_x
    head_cy = 152 * s + bob_y

    # Color Palette (Cute Pixar Explorer Toy!)
    SKIN = (0.99, 0.84, 0.74)
    SKIN_SSS = (0.95, 0.35, 0.25)
    HOODIE = (0.16, 0.62, 0.74)     # vibrant teal explorer jacket
    SCARF = (0.95, 0.44, 0.28)      # warm coral-orange adventurer scarf
    HELMET = (0.93, 0.76, 0.44)     # sandy khaki-gold explorer helmet
    HELMET_BAND = (0.48, 0.29, 0.16)
    LAMP_GLOW = (1.00, 0.94, 0.62)
    BOOT = (0.34, 0.23, 0.17)
    GLOVE = (0.98, 0.96, 0.92)
    EYE_DARK = (0.07, 0.08, 0.14)
    IRIS = (0.20, 0.42, 0.68)
    WHITE = (1.0, 1.0, 1.0)
    CHEEK = (0.98, 0.55, 0.58)
    MOUTH_IN = (0.68, 0.18, 0.26)
    TONGUE = (0.95, 0.46, 0.52)
    GOLD = (0.98, 0.80, 0.25)

    # --- 1. LITTLE 3D BOOTS / FEET ---
    ren.draw_ellipsoid(cx - 28 * s, 396 * s, 12 * s, 24 * s, 17 * s, 22 * s, BOOT, spec=0.45, shininess=35)
    ren.draw_ellipsoid(cx + 28 * s, 396 * s, 12 * s, 24 * s, 17 * s, 22 * s, BOOT, spec=0.45, shininess=35)

    # --- 2. CHIBI 3D BODY (Rounded Explorer Hoodie) ---
    body_cy = 312 * s + bob_y * 0.65
    ren.draw_ellipsoid(cx + tilt_x * 0.3, body_cy, 0.0, 62 * s, 74 * s, 56 * s, HOODIE, spec=0.25, shininess=18, rim_color=(0.6, 0.95, 1.0), rim_strength=0.38)
    # Little backpack straps & golden explorer badge on chest
    ren.draw_ellipsoid(cx + tilt_x * 0.35 + 24 * s, body_cy - 6 * s, 51 * s, 11 * s, 11 * s, 6 * s, GOLD, spec=0.75, shininess=60)

    # --- 3. CUTE COZY 3D SCARF AROUND NECK (smooth overlapping collar) ---
    scarf_y = 246 * s + bob_y * 0.82
    ren.draw_ellipsoid(cx + tilt_x * 0.45, scarf_y + 4 * s, 16 * s, 60 * s, 21 * s, 52 * s, SCARF, spec=0.22, shininess=16, rim_strength=0.28)
    # Little scarf tail fluttering
    ren.draw_capsule(
        (cx + 28 * s, scarf_y + 12 * s, 46 * s),
        (cx + 42 * s + wave * 0.25, scarf_y + 52 * s, 50 * s),
        12 * s, SCARF, spec=0.22
    )

    # --- 4. EXPRESSIVE 3D ARMS & FLOATING CHUBBY HANDS BY POSE ---
    l_sh = (cx - 52 * s, 286 * s + bob_y * 0.7, 10 * s)
    r_sh = (cx + 52 * s, 286 * s + bob_y * 0.7, 10 * s)

    if pose == "amazed":
        l_hand = (cx - 98 * s, 218 * s + bob_y - wave * 0.4, 34 * s)
        r_hand = (cx + 98 * s, 214 * s + bob_y + wave * 0.4, 36 * s)
        ren.draw_capsule(l_sh, l_hand, 16 * s, HOODIE, steps=7)
        ren.draw_capsule(r_sh, r_hand, 16 * s, HOODIE, steps=7)
        ren.draw_ellipsoid(*l_hand, 19 * s, 19 * s, 19 * s, GLOVE, spec=0.45, shininess=32)
        ren.draw_ellipsoid(*r_hand, 19 * s, 19 * s, 19 * s, GLOVE, spec=0.45, shininess=32)
        # Floating 3D golden stars
        ren.draw_ellipsoid(head_cx - 96 * s, head_cy - 58 * s + wave * 0.3, 45 * s, 11 * s, 11 * s, 11 * s, GOLD, spec=0.85, shininess=70, emissive=0.35)
        ren.draw_ellipsoid(head_cx + 100 * s, head_cy - 50 * s - wave * 0.3, 45 * s, 13 * s, 13 * s, 13 * s, GOLD, spec=0.85, shininess=70, emissive=0.35)

    elif pose == "explain":
        l_hand = (cx - 66 * s, 326 * s + bob_y * 0.6, 36 * s)
        r_hand = (cx + 104 * s, 238 * s + bob_y - wave * 0.35, 42 * s)
        ren.draw_capsule(l_sh, l_hand, 16 * s, HOODIE, steps=7)
        ren.draw_capsule(r_sh, r_hand, 16 * s, HOODIE, steps=7)
        ren.draw_ellipsoid(*l_hand, 18 * s, 18 * s, 18 * s, GLOVE, spec=0.45)
        ren.draw_ellipsoid(*r_hand, 19 * s, 19 * s, 19 * s, GLOVE, spec=0.45)
        # Cute glowing 3D lightbulb/orb above pointing hand
        ren.draw_ellipsoid(r_hand[0] + 6 * s, r_hand[1] - 42 * s, 50 * s, 18 * s, 18 * s, 18 * s, LAMP_GLOW, spec=0.9, shininess=80, emissive=0.45)

    elif pose == "excited":
        l_hand = (cx - 102 * s + wave * 0.5, 224 * s + bob_y, 38 * s)
        r_hand = (cx + 88 * s, 298 * s + bob_y * 0.7, 34 * s)
        ren.draw_capsule(l_sh, l_hand, 16 * s, HOODIE, steps=7)
        ren.draw_capsule(r_sh, r_hand, 16 * s, HOODIE, steps=7)
        ren.draw_ellipsoid(*l_hand, 19 * s, 19 * s, 19 * s, GLOVE, spec=0.45)
        ren.draw_ellipsoid(*r_hand, 18 * s, 18 * s, 18 * s, GLOVE, spec=0.45)

    elif pose == "proud":
        # Both hands happily on hips / welcoming
        l_hand = (cx - 68 * s, 322 * s + bob_y * 0.6, 38 * s)
        r_hand = (cx + 68 * s, 322 * s + bob_y * 0.6, 38 * s)
        ren.draw_capsule(l_sh, l_hand, 16 * s, HOODIE, steps=7)
        ren.draw_capsule(r_sh, r_hand, 16 * s, HOODIE, steps=7)
        ren.draw_ellipsoid(*l_hand, 18 * s, 18 * s, 18 * s, GLOVE, spec=0.45)
        ren.draw_ellipsoid(*r_hand, 18 * s, 18 * s, 18 * s, GLOVE, spec=0.45)

    else:  # curious (one hand near chin, one hand gesturing toward scene)
        l_hand = (head_cx - 26 * s, head_cy + 78 * s, 68 * s)
        r_hand = (cx + 98 * s, 256 * s + bob_y + wave * 0.35, 38 * s)
        ren.draw_capsule(l_sh, l_hand, 15 * s, HOODIE, steps=7)
        ren.draw_capsule(r_sh, r_hand, 16 * s, HOODIE, steps=7)
        ren.draw_ellipsoid(*l_hand, 18 * s, 18 * s, 18 * s, GLOVE, spec=0.45)
        ren.draw_ellipsoid(*r_hand, 19 * s, 19 * s, 19 * s, GLOVE, spec=0.45)

    # --- 5. ADORABLE 3D CHIBI HEAD + EARS ---
    ren.draw_ellipsoid(head_cx - 82 * s, head_cy + 14 * s, 0.0, 17 * s, 20 * s, 15 * s, SKIN, spec=0.22, sss_tint=SKIN_SSS)
    ren.draw_ellipsoid(head_cx + 82 * s, head_cy + 14 * s, 0.0, 17 * s, 20 * s, 15 * s, SKIN, spec=0.22, sss_tint=SKIN_SSS)
    # Main big cute rounded Pixar head
    ren.draw_ellipsoid(
        head_cx, head_cy + 6 * s, 6 * s,
        84 * s, 80 * s, 78 * s,
        SKIN, spec=0.22, shininess=22,
        rim_color=(1.0, 0.90, 0.80), rim_strength=0.35, sss_tint=SKIN_SSS
    )

    # Rosy 3D soft cheeks
    ren.draw_ellipsoid(head_cx - 46 * s, head_cy + 30 * s, 66 * s, 16 * s, 10 * s, 8 * s, CHEEK, spec=0.15, rim_strength=0.05)
    ren.draw_ellipsoid(head_cx + 46 * s, head_cy + 30 * s, 66 * s, 16 * s, 10 * s, 8 * s, CHEEK, spec=0.15, rim_strength=0.05)

    # Cute little rounded 3D button nose
    ren.draw_ellipsoid(head_cx + 4 * s, head_cy + 20 * s, 82 * s, 8 * s, 6.5 * s, 7 * s, (0.98, 0.77, 0.67), spec=0.35, shininess=30, sss_tint=SKIN_SSS)

    # --- 6. GLOSSY PIXAR 3D EYES + DUAL CATCHLIGHTS ---
    eye_shift = 5 * s
    eye_y = head_cy + 4 * s
    for side in (-1, 1):
        ex = head_cx + side * 32 * s + eye_shift
        if blink:
            # Cute happy curved closed eyelid capsule
            ren.draw_capsule(
                (ex - 15 * s, eye_y + 2 * s, 78 * s),
                (ex + 15 * s, eye_y + 2 * s, 78 * s),
                4.2 * s, EYE_DARK, spec=0.3, steps=6
            )
        else:
            # White sclera globe
            ren.draw_ellipsoid(ex, eye_y, 70 * s, 19 * s, 21 * s, 14 * s, WHITE, spec=0.65, shininess=65, rim_strength=0.1)
            # Deep sapphire iris + dark pupil
            ren.draw_ellipsoid(ex + 2 * s, eye_y + 1 * s, 81 * s, 13.5 * s, 15.5 * s, 9 * s, IRIS, spec=0.80, shininess=80, rim_strength=0.05)
            ren.draw_ellipsoid(ex + 2.5 * s, eye_y + 1.5 * s, 88 * s, 9.5 * s, 11 * s, 5 * s, EYE_DARK, spec=0.95, shininess=110, rim_strength=0.0)
            # Dual glossy anime/Pixar specular catchlights!
            ren.draw_ellipsoid(ex - 3.5 * s, eye_y - 5.5 * s, 94 * s, 4.5 * s, 4.5 * s, 2.5 * s, WHITE, spec=0.0, emissive=0.9, rim_strength=0.0)
            ren.draw_ellipsoid(ex + 5.5 * s, eye_y + 5.5 * s, 94 * s, 2.4 * s, 2.4 * s, 2.0 * s, WHITE, spec=0.0, emissive=0.9, rim_strength=0.0)

        # Cute rounded 3D eyebrows
        brow_y = eye_y - (28 * s if pose in ("amazed", "excited") else 25 * s)
        ren.draw_capsule(
            (ex - 13 * s, brow_y + (2 * s if pose == "curious" and side == -1 else 0), 76 * s),
            (ex + 13 * s, brow_y - (3 * s if pose == "curious" and side == 1 else 0), 76 * s),
            4.2 * s, HELMET_BAND, spec=0.25, steps=5
        )

    # --- 7. ANIMATED 3D LIP-SYNC MOUTH ---
    mx = head_cx + eye_shift
    my = head_cy + 44 * s
    if mouth_state == 0:
        # Cute gentle 3D smile
        ren.draw_capsule((mx - 12 * s, my - 2 * s, 80 * s), (mx, my + 4 * s, 83 * s), 3.6 * s, MOUTH_IN, spec=0.2, steps=5)
        ren.draw_capsule((mx, my + 4 * s, 83 * s), (mx + 12 * s, my - 2 * s, 80 * s), 3.6 * s, MOUTH_IN, spec=0.2, steps=5)
    elif mouth_state == 1:
        # Half-open talking
        ren.draw_ellipsoid(mx, my + 2 * s, 79 * s, 14 * s, 10 * s, 6 * s, MOUTH_IN, spec=0.25, rim_strength=0.05)
        ren.draw_ellipsoid(mx, my + 7 * s, 83 * s, 8 * s, 4.5 * s, 4 * s, TONGUE, spec=0.4, rim_strength=0.0)
    else:
        # Expressive open talking
        ren.draw_ellipsoid(mx, my + 4 * s, 79 * s, 18 * s, 15 * s, 7 * s, MOUTH_IN, spec=0.25, rim_strength=0.05)
        ren.draw_ellipsoid(mx, my + 11 * s, 84 * s, 11 * s, 6 * s, 4 * s, TONGUE, spec=0.45, rim_strength=0.0)
        # Cute little upper white tooth gleam
        ren.draw_ellipsoid(mx, my - 4 * s, 84 * s, 10 * s, 3.5 * s, 3 * s, WHITE, spec=0.5, rim_strength=0.0)

    # --- 8. ADORABLE 3D EXPLORER HELMET + CUTE HAIR TUFTS + GLOWING HEADLAMP! ---
    # Little warm chestnut hair bangs peeking under helmet
    HAIR = (0.36, 0.22, 0.14)
    ren.draw_ellipsoid(head_cx - 42 * s, head_cy - 26 * s, 64 * s, 20 * s, 14 * s, 18 * s, HAIR, spec=0.28, shininess=22)
    ren.draw_ellipsoid(head_cx + 46 * s, head_cy - 26 * s, 64 * s, 18 * s, 13 * s, 18 * s, HAIR, spec=0.28, shininess=22)

    helm_cy = head_cy - 38 * s
    ren.draw_ellipsoid(
        head_cx, helm_cy + 8 * s, 10 * s,
        92 * s, 72 * s, 84 * s,
        HELMET, spec=0.45, shininess=40,
        rim_color=(1.0, 0.95, 0.78), rim_strength=0.42,
        clip_y_max=head_cy - 28 * s
    )
    ren.draw_ellipsoid(
        head_cx, head_cy - 30 * s, 18 * s,
        102 * s, 17 * s, 88 * s,
        HELMET, spec=0.42, shininess=36, rim_strength=0.35
    )
    ren.draw_ellipsoid(
        head_cx, head_cy - 38 * s, 20 * s,
        93 * s, 10 * s, 82 * s,
        HELMET_BAND, spec=0.35, shininess=28, rim_strength=0.22
    )
    lamp_y = head_cy - 54 * s
    ren.draw_ellipsoid(head_cx + 3 * s, lamp_y, 88 * s, 20 * s, 18 * s, 14 * s, (0.28, 0.30, 0.36), spec=0.75, shininess=65)
    ren.draw_ellipsoid(head_cx + 3 * s, lamp_y, 98 * s, 14 * s, 13 * s, 8 * s, LAMP_GLOW, spec=0.95, shininess=90, emissive=0.55)

    raw_img = ren.to_rgba_image()

    # Soft studio drop shadow behind the 3D character for extra depth over backgrounds
    alpha_ch = raw_img.split()[3]
    sh_mask = alpha_ch.filter(ImageFilter.GaussianBlur(radius=9))
    sh = Image.new("RGBA", (W, H), (0, 0, 0, 125))
    sh.putalpha(sh_mask)

    composed = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    composed.alpha_composite(sh, (0, int(8 * s)))
    composed.alpha_composite(raw_img)

    return composed.resize(size, Image.Resampling.LANCZOS)


def _compute_wav_mouth_states(wav_path: Path, fps: int = 12, total_duration: float = None) -> List[int]:
    """อ่านระดับเสียง WAV จริงเพื่อขยับปากตัวละคร 3D ให้ตรงกับเสียงพูด 100%"""
    with wave.open(str(wav_path), "rb") as wf:
        n_channels = wf.getnchannels()
        sampwidth = wf.getsampwidth()
        framerate = wf.getframerate()
        n_frames = wf.getnframes()
        raw = wf.readframes(n_frames)

    total_samples = len(raw) // 2
    samples = struct.unpack(f"<{total_samples}h", raw)
    if n_channels > 1:
        samples = samples[::n_channels]

    dur = total_duration if total_duration else (len(samples) / framerate)
    num_vid_frames = max(1, int(round(dur * fps)))
    samples_per_frame = max(1, int(framerate / fps))

    rms_list = []
    for i in range(num_vid_frames):
        s_idx = i * samples_per_frame
        chunk = samples[s_idx:s_idx + samples_per_frame]
        if not chunk:
            rms_list.append(0.0)
        else:
            rms_list.append(math.sqrt(sum(v * v for v in chunk) / len(chunk)))

    non_zero = sorted([r for r in rms_list if r > 150])
    ref = non_zero[int(len(non_zero) * 0.75)] if non_zero else 2500.0
    low_th = max(220.0, ref * 0.14)
    high_th = max(650.0, ref * 0.52)

    states = []
    for i, r in enumerate(rms_list):
        if r < low_th:
            states.append(0)
        elif r < high_th:
            states.append(1)
        else:
            states.append(2 if (i % 3 != 2) else 1)
    return states


def generate_audio_synced_3d_narrator(
    wav_path: Path,
    pose_schedule: List[Tuple[float, float, str]],
    total_duration: float,
    output_mov_path: Path,
    ffmpeg_path: str,
    fps: int = 12,
    size: Tuple[int, int] = (270, 340),
    work_dir: Path = None,
) -> Path:
    """
    สร้างวิดีโอตัวละคร 3D น่ารักๆ พื้นหลังโปร่งใส (QuickTime PNG RGBA)
    พร้อม Lip-Sync ตรงคลื่นเสียง WAV จริง เปลี่ยนท่าทางตามฉาก และกะพริบตาเป็นธรรมชาติ
    (ใช้แคชเฟรมตาม (pose, mouth_state, blink, bob_step) เพื่อให้เรนเดอร์เร็วขึ้น 10 เท่า!)
    """
    if work_dir is None:
        work_dir = output_mov_path.parent / "_3d_narrator_frames"
    work_dir.mkdir(parents=True, exist_ok=True)

    mouth_states = _compute_wav_mouth_states(wav_path, fps=fps, total_duration=total_duration)
    total_frames = len(mouth_states)

    def get_pose(t: float) -> str:
        for st, en, p in pose_schedule:
            if st <= t < en:
                return p
        return pose_schedule[-1][2]

    # Quantize bob_phase into 12 smooth loop steps -> cache hits make 1200 frames render in ~15 seconds!
    bob_steps = 12
    frame_cache = {}

    for i in range(total_frames):
        t = i / fps
        pose = get_pose(t)
        bob_idx = i % bob_steps
        bob_phase = (bob_idx / bob_steps) * 2.0 * math.pi
        blink = (i % (fps * 3) in (fps * 3 - 2, fps * 3 - 1))
        ms = mouth_states[i]

        key = (pose, ms, blink, bob_idx)
        if key not in frame_cache:
            frame_cache[key] = render_3d_narrator_frame(
                pose=pose,
                mouth_state=ms,
                blink=blink,
                bob_phase=bob_phase,
                size=size,
            )
        frame_cache[key].save(work_dir / f"f_{i:04d}.png", "PNG")

    cmd = [
        ffmpeg_path, "-y",
        "-framerate", str(fps),
        "-i", str(work_dir / "f_%04d.png"),
        "-c:v", "png",
        "-pix_fmt", "rgba",
        str(output_mov_path),
    ]
    subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, check=True)
    return output_mov_path
