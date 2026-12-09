# Outfits, Poses, Motions & Pacing Reference

## 1. Cute 3D Narrator Outfits (`pipeline/narrator3d.py`)

| Outfit ID | Visual Style | Best Used For |
| :--- | :--- | :--- |
| `gentleman_1925` | Black tuxedo suit, crimson bowtie, gold pocket square, black top hat w/ gold band, golden monocle | 1920s Paris, businessmen, luxury, con artists, historical elites, intros/finales |
| `french_beret` | Navy Parisian coat, crimson scarf, tilted red French beret w/ stem, gold lapel badge | France, Eiffel Tower, art, European culture & architecture |
| `conman_cash` | Dark suit, green bowtie, charcoal fedora, holding 3D brown leather briefcase w/ cash stack | Heists, scams, bribes, wealth, escapes, finance |
| `detective` | Warm tan belted trench coat, brown fedora, crimson tie, 3D magnifying glass (`curious`/`explain`) | Mysteries, investigations, checking newspapers, true crime, horror |
| `scientist` | Crisp white lab coat, blue tie, fluffy hair, cyan safety goggles on forehead | Science, volcanoes, toxic gas (Lake Nyos), medicine, space |
| `traveler_thai` | Woven straw sunhat w/ teal band, turquoise shirt, miniature 3D camera on chest | Tourism, Thai provinces (Maha Sarakham), landmarks, food/travel |
| `explorer` | Teal hoodie, coral scarf, khaki helmet w/ glowing headlamp | Archaeology, underground cities (Derinkuyu), caves, ancient ruins |

Auto-inference helper: `pipeline.narrator3d.infer_outfit_from_story(topic, style)` selects a default outfit automatically when a per-segment schedule is not specified.

## 2. 3D Narrator Poses (`POSES_3D`)

- `curious` — Hand near chin, gesturing toward scene (great for hooks, questions, suspense)
- `amazed` — Both arms raised + floating 3D golden stars (great for big reveals, shocking numbers)
- `explain` — Pointing toward scene + glowing 3D idea orb (great for facts, mechanics, architecture)
- `excited` — Waving cheerfully (great for travel, escapes, energetic beats)
- `proud` — Hands on hips warmly (great for conclusions, morals, CTAs)

## 3. Smooth Camera Motions (`motion`)

All motions use **2x upscaling before `zoompan`** + **cosine easing** `0.5*(1-cos(PI*on/N))` to eliminate pixel-snapping jitter:
- `fast_zoom_in`: Punchy `1.02 -> 1.20` zoom (use on 1.0–2.8s intense shots / shock facts)
- `slow_zoom_in`: Steady `1.03 -> 1.16` push-in (use on 3.0–5.5s storytelling shots)
- `slow_zoom_out`: Dramatic `1.17 -> 1.03` pull-back reveal (use on epic landmarks / finales)
- `tilt_up_zoom`: Upward vertical glide + `1.10 -> 1.19` zoom (use on tall towers, shafts, temples)
- `pan_left_to_right`: Smooth horizontal sweep left → right at `1.14` zoom (use on landscapes/streets)
- `pan_right_to_left`: Smooth horizontal sweep right → left at `1.14` zoom (alternate with L→R)

## 4. Color Grading Presets (`grade`)

- `vintage_sepia` — Warm 1920s archival sepia tone
- `vintage_noir` — High-contrast desaturated historical noir
- `warm_gold` — Rich golden-hour sunlight warmth
- `golden_paris` — Balanced luminous European golden-hour grade
- `torch_cave` / `torch_steel` — Warm amber torchlight with deep shadows
- `blue_shaft` / `twilight_blue` — Deep indigo/cyan twilight mystery grade
- `twilight_gold` — Vibrant evening blue + golden lights contrast
- `dramatic_noir` — Moody high-contrast thriller grade

## 5. Crop Helpers (`crop_type`)

- `full` — Standard center/xbias cover crop to 1080x1920
- `border_trim` — Trims 5% outer scan margins before cover crop (ideal for archival scans/postcards)
- `custom` — Optional `"crop_box": [x0_frac, y0_frac, x1_frac, y1_frac]` in the shot JSON for exact archival cutouts (e.g., newspaper headlines or wanted posters)

## 6. Viral Pacing Formula

- **0–5s (Hook):** 2 fast shots (`2.0–2.6s` each) + opening date/location badge on Shot 1.
- **Fact Lists / Montages:** Ultra-punchy `0.9–2.0s` rapid cuts with `0.18–0.22s` fade transitions.
- **Narrative Beats:** Varied `2.8–4.4s` shots with alternating motions and `0.38s` `fade` / `smoothleft` / `smoothright` transitions.
- **Hero Reveals & Finale:** `4.8–5.8s` slow pull-back or tilt-up holds with `0.50s` fade-in and `0.75s` fade-out.
