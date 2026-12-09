"""
Universal 1-Command Dynamic 9:16 3D-Narrator Reel Renderer.
Reads a declarative JSON manifest and produces:
- Graded 1080x1920 painterly shots with varied smooth cosine-eased motions & xfade transitions
- Real-time WAV-amplitude lip-synced multi-outfit cute 3D narrator overlay
- Exact millisecond-synced Prompt SemiBold thin-stroke Thai subtitles
- Verification preview frames extracted from the finished MP4
"""
import argparse
import json
import subprocess
import sys
from pathlib import Path
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT))
import config
from pipeline.assembler import burn_subtitles
from pipeline.narrator3d import generate_audio_synced_3d_narrator

W, H, FPS = config.VIDEO_WIDTH, config.VIDEO_HEIGHT, config.VIDEO_FPS


def _resolve(p: str) -> Path:
    path = Path(p)
    return path if path.is_absolute() else (ROOT / path)


def prep_shot_image(
    raw_path: Path,
    out_path: Path,
    mode: str = "warm_gold",
    crop_type: str = "full",
    crop_box=None,
    xbias: float = 0.5,
    badge_text: str = "",
):
    im = Image.open(raw_path).convert("RGB")
    iw, ih = im.size

    if crop_box and len(crop_box) == 4:
        im = im.crop((int(iw * crop_box[0]), int(ih * crop_box[1]), int(iw * crop_box[2]), int(ih * crop_box[3])))
    elif crop_type == "border_trim":
        im = im.crop((int(iw * 0.05), int(ih * 0.05), int(iw * 0.95), int(ih * 0.93)))

    iw, ih = im.size
    sc = max(W / iw, H / ih)
    nw, nh = int(round(iw * sc)), int(round(ih * sc))
    im = im.resize((nw, nh), Image.Resampling.LANCZOS)
    left = int((nw - W) * xbias)
    top = int((nh - H) * 0.5)
    im = im.crop((left, top, left + W, top + H))

    # Subtle painterly finish
    smooth = im.filter(ImageFilter.ModeFilter(size=5))
    im = Image.blend(im, smooth, 0.28)
    im = ImageEnhance.Sharpness(im).enhance(1.22)

    if mode == "vintage_sepia":
        im = ImageEnhance.Color(im).enhance(0.45)
        im = ImageEnhance.Contrast(im).enhance(1.22)
        r, g, b = im.split()
        im = Image.merge("RGB", (r.point(lambda v: min(255, int(v * 1.10))), g.point(lambda v: min(255, int(v * 0.98))), b.point(lambda v: int(v * 0.78))))
    elif mode == "vintage_noir":
        im = ImageEnhance.Color(im).enhance(0.28)
        im = ImageEnhance.Contrast(im).enhance(1.30)
        im = ImageEnhance.Brightness(im).enhance(0.92)
    elif mode == "warm_gold":
        im = ImageEnhance.Color(im).enhance(1.12)
        im = ImageEnhance.Contrast(im).enhance(1.18)
        r, g, b = im.split()
        im = Image.merge("RGB", (r.point(lambda v: min(255, int(v * 1.09))), g.point(lambda v: min(255, int(v * 1.01))), b.point(lambda v: int(v * 0.86))))
    elif mode == "golden_paris":
        im = ImageEnhance.Color(im).enhance(1.06)
        im = ImageEnhance.Contrast(im).enhance(1.18)
        r, g, b = im.split()
        im = Image.merge("RGB", (r.point(lambda v: min(255, int(v * 1.06))), g.point(lambda v: min(255, int(v * 1.00))), b.point(lambda v: int(v * 0.90))))
    elif mode in ("torch_cave", "torch_steel"):
        im = ImageEnhance.Color(im).enhance(0.88)
        im = ImageEnhance.Contrast(im).enhance(1.28)
        r, g, b = im.split()
        im = Image.merge("RGB", (r.point(lambda v: min(255, int(v * 1.09))), g.point(lambda v: min(255, int(v * 0.97))), b.point(lambda v: int(v * 0.84))))
    elif mode in ("blue_shaft", "twilight_blue"):
        im = ImageEnhance.Color(im).enhance(1.06)
        im = ImageEnhance.Contrast(im).enhance(1.24)
        r, g, b = im.split()
        im = Image.merge("RGB", (r.point(lambda v: int(v * 0.94)), g.point(lambda v: min(255, int(v * 1.01))), b.point(lambda v: min(255, int(v * 1.10)))))
    elif mode == "twilight_gold":
        im = ImageEnhance.Color(im).enhance(1.15)
        im = ImageEnhance.Contrast(im).enhance(1.24)
    else:  # dramatic_noir
        im = ImageEnhance.Color(im).enhance(0.70)
        im = ImageEnhance.Contrast(im).enhance(1.30)
        im = ImageEnhance.Brightness(im).enhance(0.88)

    # Top/bottom cinematic vignette scrim for crisp captions & 3D character legibility
    ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    od = ImageDraw.Draw(ov)
    for y in range(H):
        a = 0
        if y < 270:
            a = int(110 * (1 - y / 270) ** 1.5)
        elif y > H - 520:
            a = int(190 * ((y - (H - 520)) / 520) ** 1.45)
        if a:
            od.line([(0, y), (W, y)], fill=(8, 10, 16, a))
    comp = im.convert("RGBA")
    comp.alpha_composite(ov)
    final = comp.convert("RGB")

    if badge_text:
        d = ImageDraw.Draw(final)
        try:
            fb = ImageFont.truetype(str(config.BASE_DIR / "assets" / "fonts" / "Prompt-SemiBold.ttf"), 34)
        except Exception:
            fb = ImageFont.load_default()
        bb = d.textbbox((0, 0), badge_text, font=fb)
        tw = bb[2] - bb[0]
        d.text(((W - tw) // 2 + 2, 114), badge_text, font=fb, fill=(0, 0, 0))
        d.text(((W - tw) // 2, 112), badge_text, font=fb, fill=(255, 238, 195))

    final.save(out_path, "JPEG", quality=93)


def render_smooth_shot(img_path: Path, dur: float, out_path: Path, motion: str):
    up_w, up_h = W * 2, H * 2
    frames = max(2, int(round(dur * FPS)))
    denom = max(1, frames - 1)
    p = f"(0.5*(1-cos(PI*min(on/{denom},1))))"

    if motion == "fast_zoom_in":
        z_expr = f"1.02+0.18*{p}"
        x_expr, y_expr = "iw/2-(iw/zoom/2)", "ih/2-(ih/zoom/2)"
    elif motion == "slow_zoom_out":
        z_expr = f"1.17-0.14*{p}"
        x_expr, y_expr = "iw/2-(iw/zoom/2)", "ih/2-(ih/zoom/2)"
    elif motion == "pan_left_to_right":
        z_expr = f"1.14+0.03*{p}"
        x_expr, y_expr = f"(iw-iw/zoom)*(0.08+0.84*{p})", "ih/2-(ih/zoom/2)"
    elif motion == "pan_right_to_left":
        z_expr = f"1.14+0.03*{p}"
        x_expr, y_expr = f"(iw-iw/zoom)*(0.92-0.84*{p})", "ih/2-(ih/zoom/2)"
    elif motion == "tilt_up_zoom":
        z_expr = f"1.10+0.09*{p}"
        x_expr, y_expr = "iw/2-(iw/zoom/2)", f"(ih-ih/zoom)*(0.80-0.60*{p})"
    else:
        z_expr = f"1.03+0.13*{p}"
        x_expr, y_expr = "iw/2-(iw/zoom/2)", "ih/2-(ih/zoom/2)"

    vf = (
        f"scale={up_w}:{up_h}:force_original_aspect_ratio=increase:flags=lanczos,"
        f"crop={up_w}:{up_h},"
        f"zoompan=z='{z_expr}':d={frames}:x='{x_expr}':y='{y_expr}':s={W}x{H}:fps={FPS},"
        f"format=yuv420p"
    )
    cmd = [
        config.FFMPEG_PATH, "-y",
        "-i", str(img_path),
        "-vf", vf,
        "-c:v", "libx264", "-preset", "fast", "-crf", "18",
        "-pix_fmt", "yuv420p", "-t", f"{dur:.3f}",
        str(out_path),
    ]
    res = subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True, encoding="utf-8", errors="ignore")
    if res.returncode != 0:
        raise RuntimeError(f"Shot render failed: {res.stderr[-300:]}")


def fmt_ts(sec: float) -> str:
    hrs = int(sec // 3600)
    mins = int((sec % 3600) // 60)
    secs = int(sec % 60)
    ms = int(round((sec - int(sec)) * 1000))
    if ms >= 1000:
        secs += 1
        ms -= 1000
    return f"{hrs:02d}:{mins:02d}:{secs:02d},{ms:03d}"


def build_from_manifest(manifest_path: Path):
    m = json.loads(manifest_path.read_text(encoding="utf-8"))
    audio_path = _resolve(m["audio_path"])
    raw_dir = _resolve(m["raw_dir"])
    work_dir = _resolve(m["work_dir"])
    output_path = _resolve(m["output_path"])
    scenes_dir = work_dir / "scenes"
    work_dir.mkdir(parents=True, exist_ok=True)
    scenes_dir.mkdir(parents=True, exist_ok=True)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    total_dur = float(m["total_duration"])
    badge_text = m.get("badge_text", "")
    shots = m["shots"]
    captions = m["captions"]
    narrator_sched = m.get("narrator_schedule", [])
    trim_audio = bool(m.get("trim_audio", False))

    # Ensure 16-bit PCM WAV for amplitude lip-sync
    wav_for_sync = work_dir / "audio_pcm.wav"
    if audio_path.suffix.lower() == ".wav":
        wav_for_sync = audio_path
    else:
        subprocess.run([
            config.FFMPEG_PATH, "-y", "-i", str(audio_path),
            "-ac", "1", "-ar", "24000", "-c:a", "pcm_s16le", str(wav_for_sync)
        ], stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, check=True)

    # 1. Write exact SRT
    srt_path = work_dir / "subtitles.srt"
    srt_lines = []
    for idx, c in enumerate(captions, start=1):
        srt_lines.append(str(idx))
        srt_lines.append(f"{fmt_ts(float(c['start']))} --> {fmt_ts(float(c['end']))}")
        srt_lines.append(c["text"].strip() + "\n")
    srt_path.write_text("\n".join(srt_lines), encoding="utf-8")
    print(f"1. Wrote {len(captions)} captions -> {srt_path}", flush=True)

    # 2. Prepare graded 1080x1920 shots
    shot_imgs = []
    for i, s in enumerate(shots, start=1):
        src = _resolve(s["image"]) if ("/" in s["image"] or "\\" in s["image"]) else (raw_dir / s["image"])
        dst = scenes_dir / f"shot_{i:02d}.jpg"
        prep_shot_image(
            src, dst,
            mode=s.get("grade", "warm_gold"),
            crop_type=s.get("crop_type", "full"),
            crop_box=s.get("crop_box"),
            xbias=float(s.get("xbias", 0.5)),
            badge_text=badge_text if i == 1 else "",
        )
        shot_imgs.append(dst)
    print(f"2. Prepared {len(shot_imgs)} graded shots", flush=True)

    # 3. Render multi-outfit WAV lip-synced 3D narrator (optional)
    narrator_mov = None
    if narrator_sched:
        sched_tuples = [
            (float(it["start"]), float(it["end"]), it.get("pose", "curious"), it.get("outfit", "explorer"))
            for it in narrator_sched
        ]
        narrator_mov = work_dir / "narrator_3d.mov"
        print("3. Rendering Multi-Outfit WAV Lip-Synced 3D Narrator...", flush=True)
        generate_audio_synced_3d_narrator(
            wav_path=wav_for_sync,
            pose_schedule=sched_tuples,
            total_duration=total_dur,
            output_mov_path=narrator_mov,
            ffmpeg_path=config.FFMPEG_PATH,
            fps=12,
            size=(265, 334),
            work_dir=work_dir / "_3d_frames",
        )

    # 4. Render smooth varied-pacing shot clips
    n = len(shots)
    seg_durs = [float(s["end"]) - float(s["start"]) for s in shots]
    xfades = [0.20 if min(seg_durs[i], seg_durs[i + 1]) < 2.3 else 0.38 for i in range(n - 1)]
    vid_durs = [
        seg_durs[i] + (xfades[i - 1] / 2.0 if i > 0 else 0.0) + (xfades[i] / 2.0 if i < n - 1 else 0.0)
        for i in range(n)
    ]

    bg_clips = []
    for i, s in enumerate(shots):
        c_out = work_dir / f"clip_{i+1:02d}.mp4"
        motion = s.get("motion", "slow_zoom_in")
        print(f"4. Rendering shot {i+1:02d}/{n} [{motion}] ({vid_durs[i]:.2f}s)...", flush=True)
        render_smooth_shot(shot_imgs[i], vid_durs[i], c_out, motion)
        bg_clips.append(c_out)

    # 5. Merge xfade chain + overlay 3D narrator + audio
    merged_nosub = work_dir / "merged_nosub.mp4"
    cmd = [config.FFMPEG_PATH, "-y"]
    for c in bg_clips:
        cmd.extend(["-i", str(c)])
    aud_idx = n
    if narrator_mov is not None:
        cmd.extend(["-i", str(narrator_mov)])
        aud_idx = n + 1
    cmd.extend(["-i", str(audio_path)])

    trans_cycle = ["fade", "fade", "smoothleft", "fade", "smoothright"]
    parts = []
    prev = "[0:v]"
    acc = 0.0
    for i in range(1, n):
        acc += seg_durs[i - 1]
        xf = xfades[i - 1]
        offset = max(0.0, acc - xf / 2.0)
        tr = "fade" if xf < 0.25 else trans_cycle[i % len(trans_cycle)]
        lbl = f"[vx{i}]"
        parts.append(f"{prev}[{i}:v]xfade=transition={tr}:duration={xf:.3f}:offset={offset:.3f}{lbl}")
        prev = lbl

    if narrator_mov is not None:
        parts.append(
            f"{prev}[{n}:v]overlay=18:H-h-235:shortest=1,"
            f"fade=t=in:st=0:d=0.50,fade=t=out:st={total_dur - 0.75:.3f}:d=0.75,format=yuv420p[vout]"
        )
    else:
        parts.append(
            f"{prev}fade=t=in:st=0:d=0.50,fade=t=out:st={total_dur - 0.75:.3f}:d=0.75,format=yuv420p[vout]"
        )

    if trim_audio:
        parts.append(
            f"[{aud_idx}:a]aresample=44100,aformat=channel_layouts=stereo,"
            f"atrim=0:{total_dur:.3f},afade=t=out:st={total_dur - 0.55:.3f}:d=0.55[aout]"
        )
    else:
        parts.append(
            f"[{aud_idx}:a]aresample=44100,aformat=channel_layouts=stereo,"
            f"apad=pad_dur=0.80,atrim=0:{total_dur:.3f}[aout]"
        )

    cmd.extend([
        "-filter_complex", ";".join(parts),
        "-map", "[vout]", "-map", "[aout]",
        "-c:v", "libx264", "-preset", "medium", "-crf", "18",
        "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k",
        str(merged_nosub),
    ])

    print("5. Merging shots + 3D narrator + audio...", flush=True)
    res = subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True, encoding="utf-8", errors="ignore")
    if res.returncode != 0:
        raise RuntimeError(f"FFmpeg merge failed: {res.stderr[-600:]}")

    # 6. Burn Prompt SemiBold thin-stroke Thai subtitles
    print("6. Burning Prompt SemiBold thin-stroke Thai subtitles...", flush=True)
    burn_subtitles(merged_nosub, srt_path, output_path)
    print(f"SUCCESS: {output_path} ({round(output_path.stat().st_size / (1024*1024), 2)} MB)", flush=True)

    # 7. Extract verification preview frames
    for ts in m.get("preview_timestamps", [4, 20, 45]):
        if float(ts) < total_dur:
            pv = work_dir / f"preview_{int(ts)}s.jpg"
            subprocess.run([
                config.FFMPEG_PATH, "-loglevel", "error", "-y",
                "-ss", str(ts), "-i", str(output_path), "-frames:v", "1", str(pv)
            ], check=False)
            if pv.exists():
                print(f"PREVIEW: {pv}")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description="Build 9:16 3D-Narrator Reel from JSON manifest")
    p.add_argument("manifest", type=Path, help="Path to storyboard manifest.json")
    args = p.parse_args()
    build_from_manifest(args.manifest)
