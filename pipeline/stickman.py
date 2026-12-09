"""
Stickman Narrator ("ตัวละครก้างปลาเล่าเรื่อง") Generator
สร้างตัวละครก้างปลาสไตล์ลายเส้นการ์ตูนมินิมอล คมชัด มีขอบสติกเกอร์สีขาว (Sticker Outline)
เพื่อให้เด่นชัดบนพื้นหลังภาพวาดทุกโทนสี พร้อมแอนิเมชันขยับปากพูด กะพริบตา และขยับตัวน่ารักๆ
"""
import math
from pathlib import Path
from typing import List, Tuple
from PIL import Image, ImageDraw, ImageFilter

POSES = [
    "wave_welcome",   # ทักทายโบกมือ + ชี้ชวนดูฉาก
    "amazed_point",   # ตื่นตาตื่นใจ + ชี้ขึ้นด้านบน
    "chill_lotus",    # ชิลล์ๆ ยิ้มสดใส ถือดอกบัวเล็กๆ
    "explorer",       # นักเล่าเรื่องประวัติศาสตร์ ถือแว่นขยายเล็กๆ
    "invite_grad",    # ใส่หมวกรับปริญญาน่ารักๆ (ตักสิลานคร) โบกมือชวนเที่ยว
]


def _draw_thick_line(draw: ImageDraw.ImageDraw, pts: List[Tuple[float, float]], width: int, color):
    if len(pts) < 2:
        return
    draw.line(pts, fill=color, width=width, joint="curve")
    r = width / 2.0
    for x, y in pts:
        draw.ellipse([x - r, y - r, x + r, y + r], fill=color)


def _draw_arc_curve(draw: ImageDraw.ImageDraw, p0, p1, p2, width: int, color, steps: int = 20):
    pts = []
    for i in range(steps + 1):
        t = i / steps
        x = (1 - t) ** 2 * p0[0] + 2 * (1 - t) * t * p1[0] + t ** 2 * p2[0]
        y = (1 - t) ** 2 * p0[1] + 2 * (1 - t) * t * p1[1] + t ** 2 * p2[1]
        pts.append((x, y))
    _draw_thick_line(draw, pts, width, color)


def render_stickman_frame(
    pose: str = "wave_welcome",
    mouth_state: int = 0,   # 0=smile closed, 1=half open talk, 2=open talk
    blink: bool = False,
    bob_phase: float = 0.0, # 0..2pi smooth subtle bounce & arm wave
    size: Tuple[int, int] = (340, 440)
) -> Image.Image:
    """
    วาดตัวละครก้างปลาความละเอียดสูง (3x supersampling) พื้นหลังโปร่งใส พร้อมขอบขาวสติกเกอร์
    """
    ss = 3
    W, H = size[0] * ss, size[1] * ss
    ink_canvas = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(ink_canvas)

    # Colors
    INK = (26, 28, 36, 255)
    HEAD_FILL = (255, 255, 255, 255)
    CHEEK = (255, 145, 165, 170)
    ACCENT_GOLD = (245, 185, 45, 255)
    ACCENT_PINK = (242, 118, 158, 255)
    ACCENT_GREEN = (76, 175, 108, 255)
    ACCENT_BLUE = (130, 210, 255, 210)
    CAP_DARK = (38, 44, 62, 255)

    sw = int(10 * ss)       # main stick stroke width
    thin = int(6 * ss)

    # Gentle organic bounce & wave offset
    bob_y = math.sin(bob_phase) * 7 * ss
    wave_swing = math.sin(bob_phase * 2.0) * 14 * ss
    head_tilt = math.sin(bob_phase) * 3.5 * ss

    cx = W * 0.48
    head_r = 56 * ss
    head_cx = cx + head_tilt
    head_cy = 128 * ss + bob_y

    neck = (cx + head_tilt * 0.4, head_cy + head_r + 2 * ss)
    hip = (cx, 295 * ss + bob_y * 0.5)

    # --- LEGS (standing firmly on ground) ---
    left_foot = (cx - 46 * ss, 398 * ss)
    right_foot = (cx + 50 * ss, 398 * ss)
    left_knee = (cx - 28 * ss, 348 * ss + bob_y * 0.25)
    right_knee = (cx + 30 * ss, 348 * ss + bob_y * 0.25)
    _draw_arc_curve(d, hip, left_knee, left_foot, sw, INK)
    _draw_arc_curve(d, hip, right_knee, right_foot, sw, INK)

    # --- TORSO (slight expressive curve) ---
    shoulder = (cx + head_tilt * 0.3, 198 * ss + bob_y * 0.85)
    torso_mid = (cx + head_tilt * 0.15, 248 * ss + bob_y * 0.7)
    _draw_arc_curve(d, neck, torso_mid, hip, sw, INK)

    # --- ARMS & PROPS BY POSE ---
    if pose == "wave_welcome":
        # Left arm waving cheerfully
        l_elbow = (shoulder[0] - 52 * ss, shoulder[1] - 12 * ss)
        l_hand = (shoulder[0] - 78 * ss + wave_swing * 0.6, shoulder[1] - 66 * ss)
        _draw_arc_curve(d, shoulder, l_elbow, l_hand, sw, INK)
        # Right arm pointing up-right toward landmark
        r_elbow = (shoulder[0] + 54 * ss, shoulder[1] - 10 * ss)
        r_hand = (shoulder[0] + 108 * ss, shoulder[1] - 58 * ss - wave_swing * 0.35)
        _draw_arc_curve(d, shoulder, r_elbow, r_hand, sw, INK)
        # Cute little sparkle near pointing hand
        sx, sy = r_hand[0] + 16 * ss, r_hand[1] - 14 * ss
        d.line([(sx - 10 * ss, sy), (sx + 10 * ss, sy)], fill=ACCENT_GOLD, width=int(4 * ss))
        d.line([(sx, sy - 10 * ss), (sx, sy + 10 * ss)], fill=ACCENT_GOLD, width=int(4 * ss))

    elif pose == "amazed_point":
        # Both arms raised excitedly gesturing toward the grand golden temple
        l_elbow = (shoulder[0] - 58 * ss, shoulder[1] - 28 * ss)
        l_hand = (shoulder[0] - 64 * ss, shoulder[1] - 88 * ss + wave_swing * 0.4)
        r_elbow = (shoulder[0] + 62 * ss, shoulder[1] - 32 * ss)
        r_hand = (shoulder[0] + 92 * ss, shoulder[1] - 92 * ss - wave_swing * 0.4)
        _draw_arc_curve(d, shoulder, l_elbow, l_hand, sw, INK)
        _draw_arc_curve(d, shoulder, r_elbow, r_hand, sw, INK)
        # Sparkles
        for sx, sy in [(head_cx - 72 * ss, head_cy - 52 * ss), (head_cx + 76 * ss, head_cy - 48 * ss)]:
            d.line([(sx - 11 * ss, sy), (sx + 11 * ss, sy)], fill=ACCENT_GOLD, width=int(4 * ss))
            d.line([(sx, sy - 11 * ss), (sx, sy + 11 * ss)], fill=ACCENT_GOLD, width=int(4 * ss))

    elif pose == "chill_lotus":
        # Left hand resting on hip
        l_elbow = (shoulder[0] - 56 * ss, shoulder[1] + 40 * ss)
        l_hand = (hip[0] - 10 * ss, hip[1] - 4 * ss)
        _draw_arc_curve(d, shoulder, l_elbow, l_hand, sw, INK)
        # Right hand holding a cute pink lotus flower!
        r_elbow = (shoulder[0] + 48 * ss, shoulder[1] + 22 * ss)
        r_hand = (shoulder[0] + 88 * ss, shoulder[1] - 14 * ss + wave_swing * 0.3)
        _draw_arc_curve(d, shoulder, r_elbow, r_hand, sw, INK)
        # Lotus stem & petals
        lx, ly = r_hand[0] + 4 * ss, r_hand[1] - 36 * ss
        _draw_thick_line(d, [(r_hand[0], r_hand[1] + 12 * ss), (lx, ly + 8 * ss)], int(5 * ss), ACCENT_GREEN)
        # Petals
        d.ellipse([lx - 22 * ss, ly - 10 * ss, lx + 4 * ss, ly + 14 * ss], fill=ACCENT_PINK, outline=INK, width=int(3.5 * ss))
        d.ellipse([lx - 4 * ss, ly - 10 * ss, lx + 22 * ss, ly + 14 * ss], fill=ACCENT_PINK, outline=INK, width=int(3.5 * ss))
        d.ellipse([lx - 13 * ss, ly - 22 * ss, lx + 13 * ss, ly + 12 * ss], fill=(255, 175, 200, 255), outline=INK, width=int(3.5 * ss))

    elif pose == "explorer":
        # Left hand on chin (thoughtful storyteller)
        l_elbow = (shoulder[0] - 54 * ss, shoulder[1] + 26 * ss)
        l_hand = (head_cx - 18 * ss, head_cy + head_r - 4 * ss)
        _draw_arc_curve(d, shoulder, l_elbow, l_hand, sw, INK)
        # Right hand holding a cute magnifying glass
        r_elbow = (shoulder[0] + 50 * ss, shoulder[1] + 14 * ss)
        r_hand = (shoulder[0] + 86 * ss, shoulder[1] - 24 * ss + wave_swing * 0.35)
        _draw_arc_curve(d, shoulder, r_elbow, r_hand, sw, INK)
        mx, my = r_hand[0] + 24 * ss, r_hand[1] - 28 * ss
        _draw_thick_line(d, [r_hand, (mx - 10 * ss, my + 12 * ss)], int(7 * ss), (120, 75, 40, 255))
        d.ellipse([mx - 22 * ss, my - 22 * ss, mx + 22 * ss, my + 22 * ss], fill=ACCENT_BLUE, outline=INK, width=int(5 * ss))

    else:  # invite_grad
        # Left arm gesturing open warmly
        l_elbow = (shoulder[0] - 56 * ss, shoulder[1] + 14 * ss)
        l_hand = (shoulder[0] - 88 * ss, shoulder[1] - 24 * ss + wave_swing * 0.35)
        _draw_arc_curve(d, shoulder, l_elbow, l_hand, sw, INK)
        # Right arm waving warmly
        r_elbow = (shoulder[0] + 54 * ss, shoulder[1] - 6 * ss)
        r_hand = (shoulder[0] + 88 * ss + wave_swing * 0.5, shoulder[1] - 62 * ss)
        _draw_arc_curve(d, shoulder, r_elbow, r_hand, sw, INK)

    # --- HEAD (clean white circle with bold ink outline) ---
    d.ellipse(
        [head_cx - head_r, head_cy - head_r, head_cx + head_r, head_cy + head_r],
        fill=HEAD_FILL, outline=INK, width=sw
    )

    # Cute rosy cheeks
    d.ellipse([head_cx - 38 * ss, head_cy + 4 * ss, head_cx - 20 * ss, head_cy + 16 * ss], fill=CHEEK)
    d.ellipse([head_cx + 20 * ss, head_cy + 4 * ss, head_cx + 38 * ss, head_cy + 16 * ss], fill=CHEEK)

    # Eyes (facing slightly right toward the landmark!)
    eye_shift = 5 * ss
    eye_y = head_cy - 10 * ss
    for ex in [head_cx - 18 * ss + eye_shift, head_cx + 16 * ss + eye_shift]:
        if blink:
            _draw_arc_curve(d, (ex - 8 * ss, eye_y), (ex, eye_y - 6 * ss), (ex + 8 * ss, eye_y), thin, INK)
        elif pose == "amazed_point":
            # Big sparkling eyes
            er = 9 * ss
            d.ellipse([ex - er, eye_y - er, ex + er, eye_y + er], fill=INK)
            d.ellipse([ex - 3 * ss, eye_y - 5 * ss, ex + 2 * ss, eye_y], fill=HEAD_FILL)
        else:
            er = 6.5 * ss
            d.ellipse([ex - er, eye_y - er, ex + er, eye_y + er], fill=INK)
            d.ellipse([ex - 2 * ss, eye_y - 4 * ss, ex + 1.5 * ss, eye_y - 0.5 * ss], fill=HEAD_FILL)

    # Mouth (animated lip-sync states!)
    mx = head_cx + eye_shift
    my = head_cy + 18 * ss
    if mouth_state == 0:
        # Warm friendly smile
        _draw_arc_curve(d, (mx - 14 * ss, my - 2 * ss), (mx, my + 12 * ss), (mx + 14 * ss, my - 2 * ss), thin, INK)
    elif mouth_state == 1:
        # Half-open talking
        d.ellipse([mx - 11 * ss, my - 6 * ss, mx + 11 * ss, my + 10 * ss], fill=(235, 95, 110, 255), outline=INK, width=thin)
    else:
        # Wide cheerful talking
        d.ellipse([mx - 14 * ss, my - 9 * ss, mx + 14 * ss, my + 14 * ss], fill=(235, 95, 110, 255), outline=INK, width=thin)

    # Graduation cap for pose "invite_grad" (ตักสิลานคร เมืองแห่งการศึกษา!)
    if pose == "invite_grad":
        top_y = head_cy - head_r + 6 * ss
        # Mortarboard diamond
        cap_pts = [
            (head_cx, top_y - 28 * ss),
            (head_cx + 56 * ss, top_y - 8 * ss),
            (head_cx, top_y + 10 * ss),
            (head_cx - 56 * ss, top_y - 8 * ss),
        ]
        d.polygon(cap_pts, fill=CAP_DARK, outline=INK)
        d.line(cap_pts + [cap_pts[0]], fill=INK, width=int(4.5 * ss), joint="curve")
        # Gold tassel
        tassel_end = (head_cx + 48 * ss, top_y + 24 * ss + wave_swing * 0.25)
        _draw_thick_line(d, [(head_cx, top_y - 8 * ss), (head_cx + 46 * ss, top_y - 4 * ss), tassel_end], int(4 * ss), ACCENT_GOLD)
        d.ellipse([tassel_end[0] - 6 * ss, tassel_end[1] - 4 * ss, tassel_end[0] + 6 * ss, tassel_end[1] + 10 * ss], fill=ACCENT_GOLD)

    # --- WHITE STICKER HALO + SOFT DROP SHADOW (so stickman pops over ANY painting!) ---
    alpha = ink_canvas.split()[3]
    # Expand alpha outward to create crisp white sticker border
    halo_mask = alpha.filter(ImageFilter.MaxFilter(size=19))
    halo_mask = halo_mask.filter(ImageFilter.GaussianBlur(radius=1.5))
    white_halo = Image.new("RGBA", (W, H), (255, 255, 255, 245))
    white_halo.putalpha(halo_mask)

    # Subtle dark drop shadow behind sticker
    shadow_mask = halo_mask.filter(ImageFilter.GaussianBlur(radius=9))
    shadow_layer = Image.new("RGBA", (W, H), (0, 0, 0, 115))
    shadow_layer.putalpha(shadow_mask)

    final_hi = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    final_hi.alpha_composite(shadow_layer, (0, int(6 * ss)))
    final_hi.alpha_composite(white_halo)
    final_hi.alpha_composite(ink_canvas)

    return final_hi.resize(size, Image.Resampling.LANCZOS)


def generate_stickman_overlay_video(
    pose: str,
    duration: float,
    talking_duration: float,
    output_mov_path: Path,
    ffmpeg_path: str,
    fps: int = 12,
    size: Tuple[int, int] = (300, 390),
    work_dir: Path = None
) -> Path:
    """
    สร้างคลิปแอนิเมชันตัวละครก้างปลาพื้นหลังโปร่งใส (QuickTime PNG RGBA)
    สำหรับซ้อนบนวิดีโอฉากนั้นๆ — ขยับปากพูดตามจังหวะเสียงพากย์และหยุดยิ้มช่วงพักหายใจ
    """
    import subprocess
    if work_dir is None:
        work_dir = output_mov_path.parent / f"_stick_{pose}"
    work_dir.mkdir(parents=True, exist_ok=True)

    total_frames = max(1, int(round(duration * fps)))
    talk_frames = int(round(talking_duration * fps))

    # Mouth cadence pattern while talking (natural speech rhythm)
    mouth_pattern = [1, 2, 1, 0, 2, 1, 2, 0, 1, 1, 2, 0]

    for i in range(total_frames):
        t = i / fps
        bob_phase = t * 2.4  # gentle lively sway
        blink = (i % (fps * 3) in (fps * 3 - 2, fps * 3 - 1))
        if i < talk_frames:
            mouth_state = mouth_pattern[i % len(mouth_pattern)]
        else:
            mouth_state = 0  # warm smile during breath pause

        frame_img = render_stickman_frame(
            pose=pose,
            mouth_state=mouth_state,
            blink=blink,
            bob_phase=bob_phase,
            size=size,
        )
        frame_img.save(work_dir / f"f_{i:04d}.png", "PNG")

    cmd = [
        ffmpeg_path, "-y",
        "-framerate", str(fps),
        "-i", str(work_dir / "f_%04d.png"),
        "-c:v", "png",
        "-pix_fmt", "rgba",
        str(output_mov_path)
    ]
    subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, check=True)
    return output_mov_path
