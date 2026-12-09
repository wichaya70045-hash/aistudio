"""Search Wikimedia Commons for CC/Public-Domain images and build a visual contact sheet."""
import argparse
import re
from io import BytesIO
from pathlib import Path
import requests
from PIL import Image, ImageDraw

HEADERS = {"User-Agent": "AIReels3DStudio/1.0 (https://github.com/wichaya70045-hash/aistudio)"}
ALLOWED_LICENSES = ("CC", "Public", "No restrictions")


def slugify(text: str) -> str:
    s = re.sub(r"[^a-zA-Z0-9]+", "_", text.lower()).strip("_")
    return s[:22] or "img"


def fetch_query(query: str, out_dir: Path, max_count: int = 4, min_w: int = 700):
    r = requests.get(
        "https://commons.wikimedia.org/w/api.php",
        params={
            "action": "query",
            "generator": "search",
            "gsrsearch": f"filetype:bitmap {query}",
            "gsrnamespace": 6,
            "gsrlimit": max_count * 4,
            "prop": "imageinfo",
            "iiprop": "url|extmetadata|size",
            "iiurlwidth": 1280,
            "format": "json",
        },
        headers=HEADERS,
        timeout=20,
    )
    prefix = slugify(query)
    saved = 0
    for page in r.json().get("query", {}).get("pages", {}).values():
        if saved >= max_count:
            break
        ii = page.get("imageinfo", [{}])[0]
        lic = ii.get("extmetadata", {}).get("LicenseShortName", {}).get("value", "?")
        w, h = ii.get("width", 0), ii.get("height", 0)
        url = ii.get("thumburl") or ii.get("url")
        if url and w >= min_w and h >= 450 and any(k in lic for k in ALLOWED_LICENSES):
            try:
                ir = requests.get(url, headers=HEADERS, timeout=15)
                if ir.status_code == 200 and len(ir.content) > 15000:
                    im = Image.open(BytesIO(ir.content)).convert("RGB")
                    saved += 1
                    fname = f"{prefix}_{saved:02d}.jpg"
                    im.save(out_dir / fname, "JPEG", quality=92)
                    print(f"SAVED {fname} {im.size} <- {page.get('title')} [{lic}]")
            except Exception:
                continue


def build_contact_sheet(out_dir: Path, sheet_path: Path):
    files = sorted(out_dir.glob("*.jpg"))
    if not files:
        print("No images downloaded.")
        return
    cols = 5
    rows = (len(files) + cols - 1) // cols
    cw, ch = 260, 195
    sheet = Image.new("RGB", (cols * cw, rows * ch), (20, 20, 25))
    draw = ImageDraw.Draw(sheet)
    for idx, fp in enumerate(files):
        im = Image.open(fp).convert("RGB")
        im.thumbnail((cw - 8, ch - 24))
        x = (idx % cols) * cw + 4
        y = (idx // cols) * ch + 4
        sheet.paste(im, (x, y))
        draw.text((x + 4, y + ch - 22), fp.name, fill=(255, 230, 100))
    sheet_path.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(sheet_path, "JPEG", quality=88)
    print(f"CONTACT SHEET: {sheet_path} ({len(files)} images)")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description="Fetch CC/Public-Domain images from Wikimedia Commons")
    p.add_argument("--out", type=Path, required=True, help="Directory to save downloaded images")
    p.add_argument("--sheet", type=Path, required=True, help="Output path for visual contact sheet JPG")
    p.add_argument("--per-query", type=int, default=4, help="Max images per query")
    p.add_argument("--min-width", type=int, default=700, help="Minimum image width")
    p.add_argument("--queries", nargs="+", required=True, help="Search queries")
    args = p.parse_args()

    args.out.mkdir(parents=True, exist_ok=True)
    for q in args.queries:
        fetch_query(q, args.out, max_count=args.per_query, min_w=args.min_width)
    build_contact_sheet(args.out, args.sheet)
