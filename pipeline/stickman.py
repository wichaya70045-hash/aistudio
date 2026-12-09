"""
Stickman Narrator ("ตัวละครก้างปลาเล่าเรื่อง") Generator
สร้างตัวละครก้างปลาสไตล์ลายเส้นการ์ตูนมินิมอล คมชัด มีขอบสติกเกอร์สีขาว (Sticker Outline)
รองรับทั้งท่าทางแนวท่องเที่ยวสดใส และท่าทางแนวลึกลับ/สารคดี พร้อมระบบ Lip-Sync ตามคลื่นเสียงจริง!
"""
import math
import struct
import subprocess
import wave
from pathlib import Path
from typing import List, Tuple
from PIL import Image, ImageDraw, ImageFilter

POSES = [
    "wave_welcome",   # ทักทายโบกมือ + ชี้ชวนดูฉาก
    "amazed_point",   # ตื่นตาตื่นใจ + ชี้ขึ้นด้านบน
    "chill_lotus",    # ชิลล์ๆ ยิ้มสดใส ถือดอกบัวเล็กๆ
    "explorer",       # นักเล่าเรื่องประวัติศาสตร์ ถือแว่นขยายเล็กๆ
    "invite_grad",    # ใส่หมวกรับปริญญาน่ารักๆ โบกมือชวนเที่ยว
]

MYSTERY_POSES = [
    "shocked_mystery", # ตกตะลึง/ลึกลับ (เปิดเรื่องโศกนาฏกรรม)
    "point_calm",      # ชี้เล่าอย่างจริงจัง (แนะนำสถานที่/ต้นตอ)
    "science_explain", # อธิบายหลักวิทยาศาสตร์/ใต้ก้นบึ้ง
    "alarmed_wave",    # ตื่นตระหนกกับเหตุการณ์พลิกตัว/คลื่นก๊าซ
    "solemn_quiet",    # สลดใจ/เงียบสงัด (ช่วงสูญเสีย)
    "warning_final",   # เตือนสติปิดท้ายเรื่อง
]


def _draw_thick_line(draw: ImageDraw.ImageDraw, pts: List[Tuple[float, float]], width: int, color):
    if len(pts) < 2:
        return
    draw.line(pts, fill=color, width=width, joint="curve")
    r = width / 2.0
    for x, y in pts:
        draw.ellipse([x - r, y - r, x + r, y + r], fill=color)


def _draw_arc_curve(draw: ImageDraw.ImageDraw, p0, p1, p2, width: int, color, steps: int = 16):
    pts = []
    for i in range(steps + 1):
        t = i / steps
        x = (1 - t) ** 2 * p0[0] + 2 * (1 - t) * t * p1[0] + t ** 2 * p2[0]
        y = (1 - t) ** 2 * p0[1] + 2 * (1 - t) * t * p1[1] + t ** 2 * p2[1]
        pts.append((x, y))
    _draw_thick_line(draw, pts, width, color)


def render_stickman_frame(
    pose: str = "wave_welcome",
    mouth_state: int = 0,   # 0=closed, 1=half open talk, 2=open talk
    blink: bool = False,
    bob_phase: float = 0.0, # 0..2pi smooth subtle bounce & arm wave
    size: Tuple[int, int] = (280, 362)
) -> Image.Image:
    """
    วาดตัวละครก้างปลาความละเอียดสูง (2x supersampling คมชัดและเร็ว) พื้นหลังโปร่งใส พร้อมขอบขาวสติกเกอร์
    """
    ss = 2
    W, H = size[0] * ss, size[1] * ss
    ink_canvas = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(ink_canvas)

    INK = (24, 26, 34, 255)
    HEAD_FILL = (255, 255, 255, 255)
    CHEEK = (255, 145, 165, 165)
    ACCENT_GOLD = (245, 185, 45, 255)
    ACCENT_RED = (232, 72, 85, 255)
    ACCENT_PINK = (242, 118, 158, 255)
    ACCENT_GREEN = (76, 175, 108, 255)
    ACCENT_BLUE = (130, 210, 255, 220)
    CAP_DARK = (38, 44, 62, 255)

    is_serious = pose in MYSTERY_POSES
    scale_x = size[0] / 340.0
    scale_y = size[1] / 440.0
    s = ss * min(scale_x, scale_y)

    sw = max(4, int(10 * s))
    thin = max(3, int(6 * s))

    bob_y = math.sin(bob_phase) * (4.5 if is_serious else 7.0) * s
    wave_swing = math.sin(bob_phase * 2.0) * (8.0 if is_serious else 14.0) * s
    head_tilt = math.sin(bob_phase) * 3.0 * s

    cx = W * 0.48
    head_r = 56 * s
    head_cx = cx + head_tilt
    head_cy = 128 * s + bob_y

    neck = (cx + head_tilt * 0.4, head_cy + head_r + 2 * s)
    hip = (cx, 295 * s + bob_y * 0.5)

    # --- LEGS ---
    left_foot = (cx - 46 * s, 398 * s)
    right_foot = (cx + 50 * s, 398 * s)
    left_knee = (cx - 28 * s, 348 * s + bob_y * 0.25)
    right_knee = (cx + 30 * s, 348 * s + bob_y * 0.25)
    _draw_arc_curve(d, hip, left_knee, left_foot, sw, INK)
    _draw_arc_curve(d, hip, right_knee, right_foot, sw, INK)

    # --- TORSO ---
    shoulder = (cx + head_tilt * 0.3, 198 * s + bob_y * 0.85)
    torso_mid = (cx + head_tilt * 0.15, 248 * s + bob_y * 0.7)
    _draw_arc_curve(d, neck, torso_mid, hip, sw, INK)

    # --- ARMS & PROPS ---
    if pose == "wave_welcome":
        _draw_arc_curve(d, shoulder, (shoulder[0] - 52 * s, shoulder[1] - 12 * s),
                        (shoulder[0] - 78 * s + wave_swing * 0.6, shoulder[1] - 66 * s), sw, INK)
        r_hand = (shoulder[0] + 108 * s, shoulder[1] - 58 * s - wave_swing * 0.35)
        _draw_arc_curve(d, shoulder, (shoulder[0] + 54 * s, shoulder[1] - 10 * s), r_hand, sw, INK)
        sx, sy = r_hand[0] + 16 * s, r_hand[1] - 14 * s
        d.line([(sx - 10 * s, sy), (sx + 10 * s, sy)], fill=ACCENT_GOLD, width=int(4 * s))
        d.line([(sx, sy - 10 * s), (sx, sy + 10 * s)], fill=ACCENT_GOLD, width=int(4 * s))

    elif pose == "amazed_point":
        _draw_arc_curve(d, shoulder, (shoulder[0] - 58 * s, shoulder[1] - 28 * s),
                        (shoulder[0] - 64 * s, shoulder[1] - 88 * s + wave_swing * 0.4), sw, INK)
        _draw_arc_curve(d, shoulder, (shoulder[0] + 62 * s, shoulder[1] - 32 * s),
                        (shoulder[0] + 92 * s, shoulder[1] - 92 * s - wave_swing * 0.4), sw, INK)
        for sx, sy in [(head_cx - 72 * s, head_cy - 52 * s), (head_cx + 76 * s, head_cy - 48 * s)]:
            d.line([(sx - 11 * s, sy), (sx + 11 * s, sy)], fill=ACCENT_GOLD, width=int(4 * s))
            d.line([(sx, sy - 11 * s), (sx, sy + 11 * s)], fill=ACCENT_GOLD, width=int(4 * s))

    elif pose == "chill_lotus":
        _draw_arc_curve(d, shoulder, (shoulder[0] - 56 * s, shoulder[1] + 40 * s), (hip[0] - 10 * s, hip[1] - 4 * s), sw, INK)
        r_hand = (shoulder[0] + 88 * s, shoulder[1] - 14 * s + wave_swing * 0.3)
        _draw_arc_curve(d, shoulder, (shoulder[0] + 48 * s, shoulder[1] + 22 * s), r_hand, sw, INK)
        lx, ly = r_hand[0] + 4 * s, r_hand[1] - 36 * s
        _draw_thick_line(d, [(r_hand[0], r_hand[1] + 12 * s), (lx, ly + 8 * s)], int(5 * s), ACCENT_GREEN)
        d.ellipse([lx - 22 * s, ly - 10 * s, lx + 4 * s, ly + 14 * s], fill=ACCENT_PINK, outline=INK, width=int(3.5 * s))
        d.ellipse([lx - 4 * s, ly - 10 * s, lx + 22 * s, ly + 14 * s], fill=ACCENT_PINK, outline=INK, width=int(3.5 * s))
        d.ellipse([lx - 13 * s, ly - 22 * s, lx + 13 * s, ly + 12 * s], fill=(255, 175, 200, 255), outline=INK, width=int(3.5 * s))

    elif pose == "explorer":
        _draw_arc_curve(d, shoulder, (shoulder[0] - 54 * s, shoulder[1] + 26 * s), (head_cx - 18 * s, head_cy + head_r - 4 * s), sw, INK)
        r_hand = (shoulder[0] + 86 * s, shoulder[1] - 24 * s + wave_swing * 0.35)
        _draw_arc_curve(d, shoulder, (shoulder[0] + 50 * s, shoulder[1] + 14 * s), r_hand, sw, INK)
        mx, my = r_hand[0] + 24 * s, r_hand[1] - 28 * s
        _draw_thick_line(d, [r_hand, (mx - 10 * s, my + 12 * s)], int(7 * s), (120, 75, 40, 255))
        d.ellipse([mx - 22 * s, my - 22 * s, mx + 22 * s, my + 22 * s], fill=ACCENT_BLUE, outline=INK, width=int(5 * s))

    elif pose == "shocked_mystery":
        # Both hands up near cheeks/chest in disbelief, subtle exclamation marks
        _draw_arc_curve(d, shoulder, (shoulder[0] - 62 * s, shoulder[1] + 8 * s),
                        (head_cx - 52 * s, head_cy + 36 * s + wave_swing * 0.25), sw, INK)
        _draw_arc_curve(d, shoulder, (shoulder[0] + 62 * s, shoulder[1] + 8 * s),
                        (head_cx + 58 * s, head_cy + 30 * s - wave_swing * 0.25), sw, INK)
        # Dramatic red exclamation mark
        ex_x, ex_y = head_cx + 76 * s, head_cy - 54 * s
        _draw_thick_line(d, [(ex_x, ex_y), (ex_x - 3 * s, ex_y + 30 * s)], int(7 * s), ACCENT_RED)
        d.ellipse([ex_x - 8 * s, ex_y + 38 * s, ex_x + 2 * s, ex_y + 48 * s], fill=ACCENT_RED)

    elif pose == "point_calm":
        # Left arm relaxed down, right arm pointing toward the lake
        _draw_arc_curve(d, shoulder, (shoulder[0] - 44 * s, shoulder[1] + 46 * s),
                        (shoulder[0] - 32 * s, shoulder[1] + 92 * s), sw, INK)
        r_hand = (shoulder[0] + 110 * s, shoulder[1] - 36 * s + wave_swing * 0.3)
        _draw_arc_curve(d, shoulder, (shoulder[0] + 54 * s, shoulder[1] + 4 * s), r_hand, sw, INK)

    elif pose == "science_explain":
        # Explaining with one hand gesturing down/up, holding a glowing CO2 bubble/flask indicator
        _draw_arc_curve(d, shoulder, (shoulder[0] - 54 * s, shoulder[1] + 24 * s),
                        (shoulder[0] - 28 * s, shoulder[1] + 60 * s), sw, INK)
        r_hand = (shoulder[0] + 92 * s, shoulder[1] - 26 * s + wave_swing * 0.35)
        _draw_arc_curve(d, shoulder, (shoulder[0] + 50 * s, shoulder[1] + 16 * s), r_hand, sw, INK)
        # Rising gas bubbles near hand
        for bx, by, br in [(r_hand[0] + 12 * s, r_hand[1] - 26 * s, 11 * s),
                           (r_hand[0] + 28 * s, r_hand[1] - 46 * s, 8 * s),
                           (r_hand[0] + 4 * s, r_hand[1] - 54 * s, 6 * s)]:
            d.ellipse([bx - br, by - br, bx + br, by + br], fill=ACCENT_BLUE, outline=INK, width=int(3 * s))

    elif pose == "alarmed_wave":
        # Arms flung out dramatically as gas tsunami strikes
        _draw_arc_curve(d, shoulder, (shoulder[0] - 64 * s, shoulder[1] - 22 * s),
                        (shoulder[0] - 88 * s, shoulder[1] - 74 * s + wave_swing * 0.5), sw, INK)
        _draw_arc_curve(d, shoulder, (shoulder[0] + 64 * s, shoulder[1] - 26 * s),
                        (shoulder[0] + 96 * s, shoulder[1] - 82 * s - wave_swing * 0.5), sw, INK)
        # Sweat drop / tension lines
        sx, sy = head_cx - 70 * s, head_cy - 34 * s
        _draw_thick_line(d, [(sx, sy), (sx - 12 * s, sy - 14 * s)], int(4.5 * s), ACCENT_RED)
        _draw_thick_line(d, [(sx - 8 * s, sy + 16 * s), (sx - 22 * s, sy + 12 * s)], int(4.5 * s), ACCENT_RED)

    elif pose == "solemn_quiet":
        # Hand placed gently over heart/chest, other arm down quietly
        _draw_arc_curve(d, shoulder, (shoulder[0] - 48 * s, shoulder[1] + 40 * s),
                        (shoulder[0] - 36 * s, shoulder[1] + 90 * s), sw, INK)
        _draw_arc_curve(d, shoulder, (shoulder[0] + 54 * s, shoulder[1] + 34 * s),
                        (shoulder[0] + 6 * s, shoulder[1] + 38 * s), sw, INK)

    elif pose == "warning_final":
        # Left hand on hip, right hand raised with a serious warning gesture
        _draw_arc_curve(d, shoulder, (shoulder[0] - 54 * s, shoulder[1] + 40 * s),
                        (hip[0] - 10 * s, hip[1] - 4 * s), sw, INK)
        r_hand = (shoulder[0] + 72 * s, shoulder[1] - 72 * s + wave_swing * 0.25)
        _draw_arc_curve(d, shoulder, (shoulder[0] + 58 * s, shoulder[1] - 14 * s), r_hand, sw, INK)
        # Warning triangle icon floating near hand
        wx, wy = r_hand[0] + 24 * s, r_hand[1] - 18 * s
        tri = [(wx, wy - 18 * s), (wx + 20 * s, wy + 16 * s), (wx - 20 * s, wy + 16 * s)]
        d.polygon(tri, fill=ACCENT_GOLD, outline=INK)
        d.line(tri + [tri[0]], fill=INK, width=int(3.5 * s), joint="curve")
        _draw_thick_line(d, [(wx, wy - 6 * s), (wx, wy + 4 * s)], int(3.5 * s), INK)
        d.ellipse([wx - 2.5 * s, wy + 8 * s, wx + 2.5 * s, wy + 13 * s], fill=INK)

    else:  # invite_grad
        _draw_arc_curve(d, shoulder, (shoulder[0] - 56 * s, shoulder[1] + 14 * s),
                        (shoulder[0] - 88 * s, shoulder[1] - 24 * s + wave_swing * 0.35), sw, INK)
        _draw_arc_curve(d, shoulder, (shoulder[0] + 54 * s, shoulder[1] - 6 * s),
                        (shoulder[0] + 88 * s + wave_swing * 0.5, shoulder[1] - 62 * s), sw, INK)

    # --- HEAD ---
    d.ellipse(
        [head_cx - head_r, head_cy - head_r, head_cx + head_r, head_cy + head_r],
        fill=HEAD_FILL, outline=INK, width=sw
    )

    if not is_serious:
        d.ellipse([head_cx - 38 * s, head_cy + 4 * s, head_cx - 20 * s, head_cy + 16 * s], fill=CHEEK)
        d.ellipse([head_cx + 20 * s, head_cy + 4 * s, head_cx + 38 * s, head_cy + 16 * s], fill=CHEEK)

    eye_shift = 5 * s
    eye_y = head_cy - 10 * s
    for idx_e, ex in enumerate([head_cx - 18 * s + eye_shift, head_cx + 16 * s + eye_shift]):
        if blink:
            _draw_arc_curve(d, (ex - 8 * s, eye_y), (ex, eye_y + (4 * s if is_serious else -6 * s)), (ex + 8 * s, eye_y), thin, INK)
        elif pose in ("shocked_mystery", "alarmed_wave"):
            # Wide tense eyes with small pupils
            er = 10 * s
            d.ellipse([ex - er, eye_y - er, ex + er, eye_y + er], fill=HEAD_FILL, outline=INK, width=int(4 * s))
            pr = 4 * s
            d.ellipse([ex - pr, eye_y - pr, ex + pr, eye_y + pr], fill=INK)
        elif pose == "amazed_point":
            er = 9 * s
            d.ellipse([ex - er, eye_y - er, ex + er, eye_y + er], fill=INK)
            d.ellipse([ex - 3 * s, eye_y - 5 * s, ex + 2 * s, eye_y], fill=HEAD_FILL)
        else:
            er = 6.5 * s
            d.ellipse([ex - er, eye_y - er, ex + er, eye_y + er], fill=INK)
            d.ellipse([ex - 2 * s, eye_y - 4 * s, ex + 1.5 * s, eye_y - 0.5 * s], fill=HEAD_FILL)

        # Expressive eyebrows for serious/mystery poses
        if pose in ("point_calm", "science_explain", "warning_final"):
            tilt = 4 * s if idx_e == 0 else -4 * s
            _draw_thick_line(d, [(ex - 10 * s, eye_y - 16 * s - tilt), (ex + 10 * s, eye_y - 16 * s + tilt)], int(4 * s), INK)
        elif pose == "solemn_quiet":
            tilt = -5 * s if idx_e == 0 else 5 * s
            _draw_thick_line(d, [(ex - 10 * s, eye_y - 16 * s - tilt), (ex + 10 * s, eye_y - 16 * s + tilt)], int(4 * s), INK)
        elif pose in ("shocked_mystery", "alarmed_wave"):
            _draw_arc_curve(d, (ex - 10 * s, eye_y - 16 * s), (ex, eye_y - 24 * s), (ex + 10 * s, eye_y - 16 * s), int(3.5 * s), INK)

    # --- MOUTH ---
    mx = head_cx + eye_shift
    my = head_cy + 20 * s
    if mouth_state == 0:
        if is_serious:
            if pose in ("solemn_quiet", "shocked_mystery", "alarmed_wave"):
                _draw_arc_curve(d, (mx - 12 * s, my + 4 * s), (mx, my - 4 * s), (mx + 12 * s, my + 4 * s), thin, INK)
            else:
                _draw_thick_line(d, [(mx - 11 * s, my), (mx + 11 * s, my)], thin, INK)
        else:
            _draw_arc_curve(d, (mx - 14 * s, my - 2 * s), (mx, my + 12 * s), (mx + 14 * s, my - 2 * s), thin, INK)
    elif mouth_state == 1:
        fill_m = (180, 65, 75, 255) if is_serious else (235, 95, 110, 255)
        d.ellipse([mx - 10 * s, my - 5 * s, mx + 10 * s, my + 9 * s], fill=fill_m, outline=INK, width=thin)
    else:
        fill_m = (180, 65, 75, 255) if is_serious else (235, 95, 110, 255)
        d.ellipse([mx - 13 * s, my - 8 * s, mx + 13 * s, my + 13 * s], fill=fill_m, outline=INK, width=thin)

    if pose == "invite_grad":
        top_y = head_cy - head_r + 6 * s
        cap_pts = [
            (head_cx, top_y - 28 * s),
            (head_cx + 56 * s, top_y - 8 * s),
            (head_cx, top_y + 10 * s),
            (head_cx - 56 * s, top_y - 8 * s),
        ]
        d.polygon(cap_pts, fill=CAP_DARK, outline=INK)
        d.line(cap_pts + [cap_pts[0]], fill=INK, width=int(4.5 * s), joint="curve")
        tassel_end = (head_cx + 48 * s, top_y + 24 * s + wave_swing * 0.25)
        _draw_thick_line(d, [(head_cx, top_y - 8 * s), (head_cx + 46 * s, top_y - 4 * s), tassel_end], int(4 * s), ACCENT_GOLD)
        d.ellipse([tassel_end[0] - 6 * s, tassel_end[1] - 4 * s, tassel_end[0] + 6 * s, tassel_end[1] + 10 * s], fill=ACCENT_GOLD)

    # --- WHITE STICKER HALO + SOFT SHADOW (Fast 2x supersampled!) ---
    alpha = ink_canvas.split()[3]
    halo_mask = alpha.filter(ImageFilter.MaxFilter(size=11))
    halo_mask = halo_mask.filter(ImageFilter.GaussianBlur(radius=1.0))
    white_halo = Image.new("RGBA", (W, H), (255, 255, 255, 245))
    white_halo.putalpha(halo_mask)

    shadow_mask = halo_mask.filter(ImageFilter.GaussianBlur(radius=6))
    shadow_layer = Image.new("RGBA", (W, H), (0, 0, 0, 120))
    shadow_layer.putalpha(shadow_mask)

    final_hi = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    final_hi.alpha_composite(shadow_layer, (0, int(5 * s)))
    final_hi.alpha_composite(white_halo)
    final_hi.alpha_composite(ink_canvas)

    return final_hi.resize(size, Image.Resampling.LANCZOS)


def _compute_wav_mouth_states(wav_path: Path, fps: int = 12, total_duration: float = None) -> List[int]:
    """อ่านระดับเสียงจากไฟล์ WAV จริงเพื่อขยับปากตัวละครก้างปลาให้ตรงกับเสียงพูด 100%"""
    with wave.open(str(wav_path), "rb") as wf:
        n_channels = wf.getnchannels()
        sampwidth = wf.getsampwidth()
        framerate = wf.getframerate()
        n_frames = wf.getnframes()
        raw = wf.readframes(n_frames)

    if sampwidth != 2:
        raise ValueError("รองรับเฉพาะ WAV 16-bit PCM")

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
            rms = math.sqrt(sum(v * v for v in chunk) / len(chunk))
            rms_list.append(rms)

    # Adaptive thresholds based on 85th percentile speech loudness
    non_zero = sorted([r for r in rms_list if r > 150])
    ref = non_zero[int(len(non_zero) * 0.75)] if non_zero else 2500.0
    low_th = max(220.0, ref * 0.14)
    high_th = max(650.0, ref * 0.55)

    states = []
    for i, r in enumerate(rms_list):
        if r < low_th:
            states.append(0)
        elif r < high_th:
            states.append(1)
        else:
            # Slight cadence modulation so sustained loud words look natural
            states.append(2 if (i % 3 != 2) else 1)
    return states


def generate_audio_synced_stickman_video(
    wav_path: Path,
    pose_schedule: List[Tuple[float, float, str]],
    total_duration: float,
    output_mov_path: Path,
    ffmpeg_path: str,
    fps: int = 12,
    size: Tuple[int, int] = (260, 336),
    work_dir: Path = None
) -> Path:
    """
    สร้างแอนิเมชันตัวละครก้างปลาทั้งคลิปแบบ Lip-Sync ตรงกับคลื่นเสียง WAV จริง
    และเปลี่ยนท่าทางตามตารางเวลา [(start_sec, end_sec, pose_name), ...]
    """
    if work_dir is None:
        work_dir = output_mov_path.parent / "_stick_sync_frames"
    work_dir.mkdir(parents=True, exist_ok=True)

    mouth_states = _compute_wav_mouth_states(wav_path, fps=fps, total_duration=total_duration)
    total_frames = len(mouth_states)

    def get_pose(t: float) -> str:
        for st, en, p in pose_schedule:
            if st <= t < en:
                return p
        return pose_schedule[-1][2]

    for i in range(total_frames):
        t = i / fps
        pose = get_pose(t)
        bob_phase = t * 2.1
        blink = (i % (fps * 3) in (fps * 3 - 2, fps * 3 - 1))
        im = render_stickman_frame(
            pose=pose,
            mouth_state=mouth_states[i],
            blink=blink,
            bob_phase=bob_phase,
            size=size,
        )
        im.save(work_dir / f"f_{i:04d}.png", "PNG")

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


def generate_stickman_overlay_video(
    pose: str,
    duration: float,
    talking_duration: float,
    output_mov_path: Path,
    ffmpeg_path: str,
    fps: int = 12,
    size: Tuple[int, int] = (280, 362),
    work_dir: Path = None
) -> Path:
    """
    สร้างคลิปแอนิเมชันตัวละครก้างปลาพื้นหลังโปร่งใสสำหรับ 1 ฉาก
    """
    if work_dir is None:
        work_dir = output_mov_path.parent / f"_stick_{pose}"
    work_dir.mkdir(parents=True, exist_ok=True)

    total_frames = max(1, int(round(duration * fps)))
    talk_frames = int(round(talking_duration * fps))
    mouth_pattern = [1, 2, 1, 0, 2, 1, 2, 0, 1, 1, 2, 0]

    for i in range(total_frames):
        t = i / fps
        bob_phase = t * 2.3
        blink = (i % (fps * 3) in (fps * 3 - 2, fps * 3 - 1))
        mouth_state = mouth_pattern[i % len(mouth_pattern)] if i < talk_frames else 0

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
