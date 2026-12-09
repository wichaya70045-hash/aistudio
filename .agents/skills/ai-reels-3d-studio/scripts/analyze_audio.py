"""Inspect audio duration and speech pause timestamps via FFmpeg silencedetect."""
import argparse
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT))
import config


def analyze_audio(audio_path: Path, noise_db: str = "-32dB", min_silence: float = 0.35):
    cmd = [
        config.FFMPEG_PATH,
        "-i", str(audio_path),
        "-af", f"silencedetect=noise={noise_db}:d={min_silence}",
        "-f", "null", "-",
    ]
    res = subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True, encoding="utf-8", errors="ignore")

    dur_m = re.search(r"Duration:\s*(\d+):(\d+):(\d+\.\d+)", res.stderr)
    total_sec = (
        float(dur_m.group(1)) * 3600 + float(dur_m.group(2)) * 60 + float(dur_m.group(3))
        if dur_m else 0.0
    )
    print(f"FILE: {audio_path}")
    print(f"DURATION_SEC: {total_sec:.2f}")
    print("SILENCES:")
    for line in res.stderr.splitlines():
        if "silence_start:" in line or "silence_end:" in line:
            print(" ", line.strip())


if __name__ == "__main__":
    p = argparse.ArgumentParser(description="Analyze narration audio duration & silences")
    p.add_argument("audio", type=Path, help="Path to WAV/MP3 audio file")
    p.add_argument("--noise", default="-32dB", help="Silence noise threshold (default: -32dB)")
    p.add_argument("--min-dur", type=float, default=0.35, help="Minimum silence duration in seconds")
    args = p.parse_args()
    analyze_audio(args.audio, args.noise, args.min_dur)
