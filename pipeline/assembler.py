import os
import re
import subprocess
from pathlib import Path
from typing import List, Optional
from config import BASE_DIR, FFMPEG_PATH, VIDEO_WIDTH, VIDEO_HEIGHT, VIDEO_FPS
from pipeline.stickman import POSES as STICKMAN_POSES, generate_stickman_overlay_video
from pipeline.narrator3d import POSES_3D, generate_3d_narrator_clip_for_scene, infer_outfit_from_story

FONTS_DIR = BASE_DIR / "assets" / "fonts"

MOTION_PRESETS = [
    "tilt_up_zoom",
    "slow_zoom_out",
    "pan_left_to_right",
    "slow_zoom_in",
    "pan_right_to_left",
]


def _build_smooth_motion_filter(
    duration: float,
    motion: str = "slow_zoom_in",
    upscale_factor: int = 3
) -> str:
    """
    สร้าง FFmpeg filter ที่ลื่นไหลระดับ Cinematic:
    - Upscale ภาพก่อนเข้า zoompan (3x) เพื่อลดอาการสั่น/กระตุกจากการปัดเศษพิกเซล
    - ใช้ Cosine Easing (เริ่มนุ่ม-หยุดนุ่ม) และรองรับมุมกล้องหลากหลายแบบ
    """
    up_w = VIDEO_WIDTH * upscale_factor
    up_h = VIDEO_HEIGHT * upscale_factor
    total_frames = max(1, int(round(duration * VIDEO_FPS)))
    denom = max(1, total_frames - 1)

    # Smooth cosine-eased progress p in [0, 1]
    p = f"(0.5*(1-cos(PI*min(on/{denom},1))))"

    if motion == "slow_zoom_out":
        z_expr = f"1.18-0.14*{p}"
        x_expr = "iw/2-(iw/zoom/2)"
        y_expr = "ih/2-(ih/zoom/2)"
    elif motion == "pan_left_to_right":
        z_expr = f"1.14+0.03*{p}"
        x_expr = f"(iw-iw/zoom)*(0.10+0.80*{p})"
        y_expr = "ih/2-(ih/zoom/2)"
    elif motion == "pan_right_to_left":
        z_expr = f"1.14+0.03*{p}"
        x_expr = f"(iw-iw/zoom)*(0.90-0.80*{p})"
        y_expr = "ih/2-(ih/zoom/2)"
    elif motion == "tilt_up_zoom":
        z_expr = f"1.10+0.08*{p}"
        x_expr = "iw/2-(iw/zoom/2)"
        y_expr = f"(ih-ih/zoom)*(0.78-0.56*{p})"
    else:  # slow_zoom_in
        z_expr = f"1.03+0.14*{p}"
        x_expr = "iw/2-(iw/zoom/2)"
        y_expr = "ih/2-(ih/zoom/2)"

    return (
        f"scale={up_w}:{up_h}:force_original_aspect_ratio=increase:flags=lanczos,"
        f"crop={up_w}:{up_h},"
        f"zoompan=z='{z_expr}':d={total_frames}:x='{x_expr}':y='{y_expr}':s={VIDEO_WIDTH}x{VIDEO_HEIGHT}:fps={VIDEO_FPS},"
        f"format=yuv420p"
    )


def assemble_scene_clip(
    image_path: Path,
    audio_path: Optional[Path],
    duration: float,
    output_clip_path: Path,
    motion: str = "slow_zoom_in"
) -> Path:
    """
    สร้างคลิปวิดีโอ 1 ฉากแนวตั้ง 9:16 (1080x1920) พร้อม Smooth Cinematic Motion
    """
    output_clip_path.parent.mkdir(parents=True, exist_ok=True)
    vf = _build_smooth_motion_filter(duration=duration, motion=motion, upscale_factor=3)

    if audio_path is not None:
        cmd = [
            FFMPEG_PATH, "-y",
            "-i", str(image_path),
            "-i", str(audio_path),
            "-filter_complex", f"[0:v]{vf}[v]",
            "-map", "[v]",
            "-map", "1:a",
            "-c:v", "libx264",
            "-preset", "medium",
            "-crf", "18",
            "-pix_fmt", "yuv420p",
            "-c:a", "aac",
            "-b:a", "192k",
            "-t", f"{duration:.3f}",
            str(output_clip_path)
        ]
    else:
        cmd = [
            FFMPEG_PATH, "-y",
            "-i", str(image_path),
            "-vf", vf,
            "-c:v", "libx264",
            "-preset", "medium",
            "-crf", "18",
            "-pix_fmt", "yuv420p",
            "-t", f"{duration:.3f}",
            str(output_clip_path)
        ]

    res = subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True, encoding="utf-8", errors="ignore")
    if res.returncode != 0:
        # Fallback with 2x upscale if memory constrained
        vf_2x = _build_smooth_motion_filter(duration=duration, motion=motion, upscale_factor=2)
        cmd_2x = [c if c != f"[0:v]{vf}[v]" and c != vf else (f"[0:v]{vf_2x}[v]" if audio_path else vf_2x) for c in cmd]
        res2 = subprocess.run(cmd_2x, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True, encoding="utf-8", errors="ignore")
        if res2.returncode != 0:
            raise RuntimeError(f"FFmpeg scene render error: {res2.stderr[-400:]}")

    return output_clip_path


def _split_caption_chunks(text: str, max_chars: int = 26) -> List[str]:
    """
    แบ่งคำบรรยายยาวๆ ออกเป็นซับไตเติลช่วงสั้นๆ สไตล์ TikTok / Reels
    (แสดงทีละ 1-2 บรรทัดสั้นๆ ไม่บังภาพและไม่ล้นขอบจอ)
    """
    words = [w for w in text.strip().split(" ") if w]
    if not words:
        return []
    chunks = []
    cur = ""
    for w in words:
        if not cur:
            cur = w
        elif len(cur) + 1 + len(w) <= max_chars:
            cur = f"{cur} {w}"
        else:
            chunks.append(cur)
            cur = w
    if cur:
        chunks.append(cur)
    return chunks


def write_wrapped_srt(
    scenes: List[dict],
    audio_durations: List[float],
    srt_path: Path,
    pause_between: float = 0.45
) -> Path:
    """เขียนไฟล์ .srt แบบซับไตเติลช่วงสั้นทีละประโยค สไตล์ Reels อ่านง่ายไม่บังภาพ"""
    def fmt(sec: float) -> str:
        hrs = int(sec // 3600)
        mins = int((sec % 3600) // 60)
        secs = int(sec % 60)
        ms = int(round((sec - int(sec)) * 1000))
        if ms >= 1000:
            secs += 1
            ms -= 1000
        return f"{hrs:02d}:{mins:02d}:{secs:02d},{ms:03d}"

    lines = []
    sub_idx = 1
    cur_t = 0.0
    for scene, dur in zip(scenes, audio_durations):
        chunks = _split_caption_chunks(scene.get("narration", ""), max_chars=26)
        total_chars = max(1, sum(len(c) for c in chunks))
        chunk_t = cur_t
        for c in chunks:
            c_dur = dur * (len(c) / total_chars)
            lines.append(str(sub_idx))
            lines.append(f"{fmt(chunk_t)} --> {fmt(chunk_t + c_dur)}")
            lines.append(c + "\n")
            sub_idx += 1
            chunk_t += c_dur
        cur_t += dur + pause_between

    srt_path.parent.mkdir(parents=True, exist_ok=True)
    srt_path.write_text("\n".join(lines), encoding="utf-8")
    return srt_path


def burn_subtitles(
    input_video: Path,
    srt_path: Path,
    output_video: Path
) -> Path:
    """
    ใส่ซับไตเติลภาษาไทยด้วยฟอนต์ Prompt สวยทันสมัย ขอบเส้นบางคมชัด (thin stroke)
    """
    srt_escaped = str(srt_path.resolve()).replace("\\", "/").replace(":", "\\:")
    fonts_arg = ""
    font_name = "Leelawadee UI"
    if FONTS_DIR.exists() and any(FONTS_DIR.glob("Prompt*.ttf")):
        fonts_escaped = str(FONTS_DIR.resolve()).replace("\\", "/").replace(":", "\\:")
        fonts_arg = f":fontsdir='{fonts_escaped}'"
        font_name = "Prompt"

    subtitle_style = (
        f"FontName={font_name},"
        "FontSize=10,"
        "Bold=0,"
        "PrimaryColour=&H00FFFFFF,"
        "OutlineColour=&H26141418,"
        "BackColour=&H66000000,"
        "BorderStyle=1,"
        "Outline=0.9,"
        "Shadow=0.8,"
        "Alignment=2,"
        "MarginL=28,"
        "MarginR=28,"
        "MarginV=36"
    )

    cmd = [
        FFMPEG_PATH, "-y",
        "-i", str(input_video),
        "-vf", f"subtitles='{srt_escaped}'{fonts_arg}:force_style='{subtitle_style}'",
        "-c:v", "libx264",
        "-preset", "medium",
        "-crf", "18",
        "-pix_fmt", "yuv420p",
        "-c:a", "copy",
        str(output_video)
    ]

    res = subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True, encoding="utf-8", errors="ignore")
    if res.returncode != 0:
        print(f"[Notice] ไม่สามารถ Render ซับไตเติลฝังในวิดีโอได้ ({res.stderr[-200:]})")
        return input_video

    return output_video


def _overlay_stickman_on_clip(
    scene_clip: Path,
    stickman_mov: Path,
    output_clip: Path,
    x_pos: int = 24,
    y_from_bottom: int = 260
) -> Path:
    """ซ้อนแอนิเมชันตัวละครก้างปลาลงมุมล่างซ้ายของฉากอย่างเนียนตา"""
    cmd = [
        FFMPEG_PATH, "-y",
        "-i", str(scene_clip),
        "-i", str(stickman_mov),
        "-filter_complex", f"[0:v][1:v]overlay={x_pos}:H-h-{y_from_bottom}:shortest=1[v]",
        "-map", "[v]",
        "-c:v", "libx264",
        "-preset", "medium",
        "-crf", "18",
        "-pix_fmt", "yuv420p",
        str(output_clip)
    ]
    res = subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True, encoding="utf-8", errors="ignore")
    if res.returncode != 0:
        raise RuntimeError(f"FFmpeg stickman overlay error: {res.stderr[-300:]}")
    return output_clip


def assemble_cinematic_reel(
    image_paths: List[Path],
    audio_paths: List[Path],
    audio_durations: List[float],
    srt_path: Path,
    final_output_path: Path,
    motions: Optional[List[str]] = None,
    crossfade: float = 0.65,
    pause_between: float = 0.45,
    outro_hold: float = 0.85,
    work_dir: Optional[Path] = None,
    use_stickman: bool = True,
    stickman_poses: Optional[List[str]] = None,
    narrator_mode: str = "3d",
    narrator_outfit: str = "auto",
    topic: str = "",
    style: str = ""
) -> Path:
    """
    ตัดต่อวิดีโอระดับ Cinematic:
    - Smooth 3x-upscaled cosine-eased motion แตกต่างกันทุกฉาก
    - ตัวละคร 3D น่ารัก (เปลี่ยนชุดอัตโนมัติตามเรื่อง) หรือตัวละครก้างปลา ยืนเล่าเรื่องมุมล่างซ้าย
    - Crossfade (xfade) นุ่มนวลระหว่างฉากในช่วงพักหายใจ
    - ฟอนต์ Prompt สวยทันสมัย ขอบบางคมชัด
    """
    n = len(image_paths)
    if n == 0:
        raise ValueError("ไม่พบภาพสำหรับสร้างวิดีโอ")

    final_output_path.parent.mkdir(parents=True, exist_ok=True)
    if work_dir is None:
        work_dir = final_output_path.parent / "_work_clips"
    work_dir.mkdir(parents=True, exist_ok=True)

    if not motions or len(motions) < n:
        motions = [MOTION_PRESETS[i % len(MOTION_PRESETS)] for i in range(n)]

    if not stickman_poses or len(stickman_poses) < n:
        stickman_poses = [STICKMAN_POSES[i % len(STICKMAN_POSES)] for i in range(n)]

    effective_mode = "none" if (not use_stickman or narrator_mode == "none") else narrator_mode
    resolved_outfit = infer_outfit_from_story(topic, style) if narrator_outfit == "auto" else narrator_outfit

    # Segment durations (audio + natural breath pause)
    seg_durs = [
        audio_durations[i] + (outro_hold if i == n - 1 else pause_between)
        for i in range(n)
    ]

    # Video clip durations engineered so xfade overlaps land centered on the pause!
    if n == 1:
        vid_durs = [seg_durs[0]]
    else:
        vid_durs = []
        for i in range(n):
            if i == 0 or i == n - 1:
                vid_durs.append(seg_durs[i] + crossfade / 2.0)
            else:
                vid_durs.append(seg_durs[i] + crossfade)

    # 1. Render smooth video-only clip for each scene (+ optional 3D / stickman narrator)
    video_clips = []
    for i in range(n):
        raw_clip_out = work_dir / f"vclip_raw_{i+1:02d}.mp4"
        print(f"   🎬 ฉากที่ {i+1}/{n} [{motions[i]}] ({vid_durs[i]:.2f}s)...", flush=True)
        assemble_scene_clip(
            image_path=image_paths[i],
            audio_path=None,
            duration=vid_durs[i],
            output_clip_path=raw_clip_out,
            motion=motions[i]
        )

        if effective_mode == "3d":
            pose3d = POSES_3D[i % len(POSES_3D)]
            char_mov = work_dir / f"narrator3d_{i+1:02d}.mov"
            char_frames_dir = work_dir / f"_3d_frames_{i+1:02d}"
            print(f"      🧸 ซ้อนตัวละคร 3D เล่าเรื่อง (ชุด: {resolved_outfit}, ท่า: {pose3d})...", flush=True)
            generate_3d_narrator_clip_for_scene(
                pose=pose3d,
                outfit=resolved_outfit,
                duration=vid_durs[i],
                talking_duration=audio_durations[i],
                output_mov_path=char_mov,
                ffmpeg_path=FFMPEG_PATH,
                fps=12,
                size=(265, 334),
                work_dir=char_frames_dir,
            )
            clip_with_char = work_dir / f"vclip_{i+1:02d}.mp4"
            _overlay_stickman_on_clip(
                scene_clip=raw_clip_out,
                stickman_mov=char_mov,
                output_clip=clip_with_char,
                x_pos=18,
                y_from_bottom=235,
            )
            video_clips.append(clip_with_char)
        elif effective_mode == "stickman":
            pose = stickman_poses[i]
            stick_mov = work_dir / f"stickman_{i+1:02d}.mov"
            stick_frames_dir = work_dir / f"_stick_frames_{i+1:02d}"
            print(f"      🧍 ซ้อนตัวละครก้างปลาเล่าเรื่อง (ท่า: {pose})...", flush=True)
            generate_stickman_overlay_video(
                pose=pose,
                duration=vid_durs[i],
                talking_duration=audio_durations[i],
                output_mov_path=stick_mov,
                ffmpeg_path=FFMPEG_PATH,
                fps=12,
                size=(280, 362),
                work_dir=stick_frames_dir,
            )
            clip_with_stick = work_dir / f"vclip_{i+1:02d}.mp4"
            _overlay_stickman_on_clip(
                scene_clip=raw_clip_out,
                stickman_mov=stick_mov,
                output_clip=clip_with_stick,
                x_pos=24,
                y_from_bottom=255,
            )
            video_clips.append(clip_with_stick)
        else:
            video_clips.append(raw_clip_out)

    # 2. Build xfade video graph + clean audio concat graph
    merged_path = work_dir / "merged_cinematic.mp4"
    cmd = [FFMPEG_PATH, "-y"]
    for vc in video_clips:
        cmd.extend(["-i", str(vc)])
    for ap in audio_paths:
        cmd.extend(["-i", str(ap)])

    filter_parts = []

    # Video xfade chain
    if n == 1:
        total_dur = seg_durs[0]
        filter_parts.append(
            f"[0:v]fade=t=in:st=0:d=0.45,fade=t=out:st={max(0, total_dur-0.7):.3f}:d=0.7[vout]"
        )
    else:
        prev_label = "[0:v]"
        acc_seg = 0.0
        for i in range(1, n):
            acc_seg += seg_durs[i - 1]
            offset = max(0.0, acc_seg - crossfade / 2.0)
            out_label = f"[vx{i}]"
            filter_parts.append(
                f"{prev_label}[{i}:v]xfade=transition=fade:duration={crossfade:.3f}:offset={offset:.3f}{out_label}"
            )
            prev_label = out_label
        total_dur = sum(seg_durs)
        filter_parts.append(
            f"{prev_label}fade=t=in:st=0:d=0.45,fade=t=out:st={max(0, total_dur-0.75):.3f}:d=0.75,format=yuv420p[vout]"
        )

    # Audio chain: pad each voice clip with exact breath pause then concat
    aud_labels = []
    for i in range(n):
        in_idx = n + i
        pad_dur = outro_hold if i == n - 1 else pause_between
        alabel = f"[a{i}]"
        filter_parts.append(
            f"[{in_idx}:a]aresample=44100,aformat=channel_layouts=stereo,apad=pad_dur={pad_dur:.3f},atrim=0:{seg_durs[i]:.3f}{alabel}"
        )
        aud_labels.append(alabel)

    filter_parts.append(
        f"{''.join(aud_labels)}concat=n={n}:v=0:a=1[aout]"
    )

    cmd.extend([
        "-filter_complex", ";".join(filter_parts),
        "-map", "[vout]",
        "-map", "[aout]",
        "-c:v", "libx264",
        "-preset", "medium",
        "-crf", "18",
        "-pix_fmt", "yuv420p",
        "-c:a", "aac",
        "-b:a", "192k",
        str(merged_path)
    ])

    print("🎞️ [Video Engine] กำลังเชื่อมฉากด้วย Smooth Crossfade และซิงก์เสียง...", flush=True)
    res = subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True, encoding="utf-8", errors="ignore")
    if res.returncode != 0:
        raise RuntimeError(f"FFmpeg xfade merge failed: {res.stderr[-500:]}")

    # 3. Burn Thai subtitles
    print("📝 [Subtitle Engine] กำลังฝังซับไตเติลภาษาไทยลงบนวิดีโอ...", flush=True)
    final_path = burn_subtitles(merged_path, srt_path, final_output_path)
    return final_path


def _get_media_duration(media_path: Path) -> float:
    res = subprocess.run(
        [FFMPEG_PATH, "-i", str(media_path)],
        stderr=subprocess.PIPE, stdout=subprocess.DEVNULL,
        text=True, encoding="utf-8", errors="ignore"
    )
    m = re.search(r"Duration:\s*(\d+):(\d+):(\d+\.\d+)", res.stderr)
    if m:
        return float(m.group(1)) * 3600 + float(m.group(2)) * 60 + float(m.group(3))
    return 5.0


def assemble_final_reel(
    scene_clips: List[Path],
    srt_path: Path,
    final_output_path: Path
) -> Path:
    """
    รวมคลิปแต่ละฉากเข้าด้วยกันพร้อม Smooth Fade-in/Fade-out และฝังซับไตเติล
    (คงความเข้ากันได้กับ main.py และ web_studio.py)
    """
    final_output_path.parent.mkdir(parents=True, exist_ok=True)
    temp_concat_file = final_output_path.parent / "concat_list.txt"
    merged_raw_path = final_output_path.parent / "merged_raw.mp4"

    with open(temp_concat_file, "w", encoding="utf-8") as f:
        for clip in scene_clips:
            clean_path = str(clip.resolve()).replace("\\", "/")
            f.write(f"file '{clean_path}'\n")

    print("🎞️ [Video Engine] กำลังรวมทุกฉากเข้าด้วยกัน...")
    concat_cmd = [
        FFMPEG_PATH, "-y",
        "-f", "concat",
        "-safe", "0",
        "-i", str(temp_concat_file),
        "-c", "copy",
        str(merged_raw_path)
    ]
    subprocess.run(concat_cmd, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, check=True)

    print("📝 [Subtitle Engine] กำลังฝังซับไตเติลภาษาไทยลงบนวิดีโอ...")
    final_path = burn_subtitles(merged_raw_path, srt_path, final_output_path)

    try:
        if temp_concat_file.exists():
            temp_concat_file.unlink()
        if merged_raw_path.exists() and final_path != merged_raw_path:
            merged_raw_path.unlink()
    except Exception:
        pass

    return final_path
