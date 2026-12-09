---
name: ai-reels-3d-studio
description: >-
  End-to-end production workflow for creating dynamic 9:16 vertical Thai Reels/TikTok/Shorts
  videos from an uploaded narration audio file or a topic. Use whenever the user asks to
  create a vertical Reel/short video from audio or a topic with fast-paced varied shots,
  copyright-safe real/historical or original-angle painted visuals, an animated cute 3D
  narrator that changes outfits to match the story with WAV lip-sync, silky-smooth FFmpeg
  camera motions, and sleek thin-stroke Thai Prompt subtitles.
---

# AI Reels 3D Studio Workflow

This skill produces broadcast-quality **9:16 vertical videos (1080x1920, 30fps)** using the
workspace's `pipeline/` engine (`narrator3d.py`, `assembler.py`, `voice_gen.py`, `assets/fonts/Prompt-SemiBold.ttf`).

> **Windows Environment Note:** Always invoke Python 3.14 explicitly if `python` resolves to the WindowsApps stub:
> `C:\Users\Lab107_13\AppData\Local\Python\pythoncore-3.14-64\python.exe`

---

## Core Quality Standards (Non-Negotiable)

1. **Dynamic Pacing (Never Boring / Never Equal Length):**
   - Use **18–28 distinct shots** per 60–100s video (average **2.5–4.5s** per shot).
   - Mix rapid **0.9–2.2s** cuts on lists/punchlines, **2.5–4.2s** storytelling beats, and **4.5–5.8s** epic reveals.
   - Vary camera motion (`fast_zoom_in`, `slow_zoom_in`, `slow_zoom_out`, `tilt_up_zoom`, `pan_left_to_right`, `pan_right_to_left`) and transitions (`fade`, `smoothleft`, `smoothright`).
2. **Authentic & Copyright-Safe Visuals:**
   - Research real landmarks/historical facts first — never guess landmark silhouettes.
   - Source **Public Domain / CC0 / CC BY** real photographs via Wikimedia Commons, **or** generate 100% original-angle paintings (never trace a third-party photo's exact framing/composition).
   - Always inspect the visual contact sheet with `read_file` before rendering to reject watermarked, irrelevant, or off-tone images.
3. **Story-Aware Multi-Outfit Cute 3D Narrator:**
   - Place the cute 3D narrator (`pipeline/narrator3d.py`) in the bottom-left (`x=18, y=H-h-235`), cleanly above subtitles.
   - Match the outfit to the topic **and switch outfits mid-video** when the narrative shifts (e.g., `gentleman_1925` → `french_beret` → `conman_cash` → `detective`). See [outfits-and-pacing.md](./references/outfits-and-pacing.md).
   - Drive mouth animations from actual WAV amplitude (`generate_audio_synced_3d_narrator`).
4. **Sleek Thai Subtitles:**
   - Short 1-line captions (max ~26–32 chars) timed to exact spoken phrases.
   - Use `assets/fonts/Prompt-SemiBold.ttf` (`FontName=Prompt`, `FontSize=10`, `Outline=0.9`, `Shadow=0.8`, `MarginV=36`).
5. **Visual QA Before Delivery:**
   - Extract 3–4 frames across different outfits/scenes from the rendered MP4 and inspect them with `read_file` to confirm zero subtitle clipping, zero character/text overlap, and clean framing.

---

## Step-by-Step Procedure

### Step 1: Prepare & Analyze Audio
- **If the user uploaded an audio file:**
  1. Locate the newest file in `.user_uploaded/` inside the conversation brain directory.
  2. Listen/transcribe carefully and check for any accidental stray audio appended at the end (trim cleanly if detected and inform the user).
  3. Run [analyze_audio.py](./scripts/analyze_audio.py) to get exact duration and silence boundaries:
     ```powershell
     & "C:\Users\Lab107_13\AppData\Local\Python\pythoncore-3.14-64\python.exe" ".agents/skills/ai-reels-3d-studio/scripts/analyze_audio.py" "<path_to_audio>"
     ```
- **If starting from a text topic (no uploaded audio):**
  1. Write a tight Thai viral script (Hook → Beats → Climax → CTA) and synthesize Thai neural speech via `pipeline/voice_gen.py` (`th-TH-NiwatNeural` or `th-TH-PremwadeeNeural`), converting/concatenating to a single 16-bit PCM WAV for exact lip-sync.

### Step 2: Research & Gather 20+ Copyright-Safe Visuals
1. If depicting real places or historical events, run `search_web` to verify authentic visual details.
2. Fetch high-resolution Public Domain / Creative Commons photos and generate a contact sheet using [fetch_commons_visuals.py](./scripts/fetch_commons_visuals.py):
   ```powershell
   & "C:\Users\Lab107_13\AppData\Local\Python\pythoncore-3.14-64\python.exe" ".agents/skills/ai-reels-3d-studio/scripts/fetch_commons_visuals.py" --out "output/<slug>_raw" --sheet "output/<slug>_sheet.jpg" --queries "query 1" "query 2" "query 3"
   ```
3. **Mandatory QA:** Inspect `output/<slug>_sheet.jpg` with `read_file`. Exclude any images with watermarks, modern mismatches, or unwanted symbols. Run supplemental queries if fewer than 16–20 clean unique visuals are available.
   *(If the user specifically requests original oil paintings instead of archival visuals, generate original-angle 9:16 paintings with `image-generator`.)*

### Step 3: Author the Storyboard Manifest (`manifest.json`)
Create `output/<slug>_work/manifest.json` aligned to the exact timestamps from Step 1. Consult [outfits-and-pacing.md](./references/outfits-and-pacing.md) for all valid `outfit`, `pose`, `motion`, `grade`, and `crop_type` values.

```json
{
  "audio_path": "C:/.../uploaded.wav",
  "raw_dir": "output/<slug>_raw",
  "work_dir": "output/<slug>_work",
  "output_path": "output/<slug>_3d_reel.mp4",
  "total_duration": 88.80,
  "trim_audio": false,
  "badge_text": "1925  •  PARIS, FRANCE",
  "shots": [
    {
      "start": 0.00,
      "end": 2.55,
      "image": "paris_01.jpg",
      "motion": "slow_zoom_in",
      "grade": "vintage_sepia",
      "crop_type": "border_trim",
      "xbias": 0.50
    }
  ],
  "narrator_schedule": [
    { "start": 0.00, "end": 12.50, "pose": "curious", "outfit": "gentleman_1925" },
    { "start": 12.50, "end": 25.40, "pose": "explain", "outfit": "french_beret" }
  ],
  "captions": [
    { "start": 0.05, "end": 2.32, "text": "ในปี 1925" }
  ],
  "preview_timestamps": [4, 14, 52, 64]
}
```

### Step 4: Render & Extract Verification Frames
Run [build_reel_from_manifest.py](./scripts/build_reel_from_manifest.py):
```powershell
& "C:\Users\Lab107_13\AppData\Local\Python\pythoncore-3.14-64\python.exe" ".agents/skills/ai-reels-3d-studio/scripts/build_reel_from_manifest.py" "output/<slug>_work/manifest.json"
```
This script automatically:
- Grades and formats all shots to 1080x1920 with subtle painterly finish and vignette scrim.
- Generates the real-time WAV lip-synced multi-outfit 3D narrator overlay (`pipeline/narrator3d.py`).
- Renders 2x-upscaled cosine-eased motion clips and merges them with dynamic `xfade` transitions.
- Burns `Prompt SemiBold` thin-stroke Thai subtitles via `pipeline/assembler.py`.
- Extracts preview frames (`preview_<t>s.jpg`) into `work_dir`.

### Step 5: Inspect Preview Frames & Deliver
1. Call `read_file` on every generated `preview_<t>s.jpg`.
2. Verify:
   - Each 3D outfit change rendered cleanly without floating/clipped geometry.
   - Thai subtitles are crisp, single/two short lines, never cut off at screen edges, and never overlapping the 3D narrator.
   - No unwanted scan borders or watermarks appear in any shot.
3. Deliver clickable `file:///` links to the final `.mp4`, `.srt`, and preview frames.
