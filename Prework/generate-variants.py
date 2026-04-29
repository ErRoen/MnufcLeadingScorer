"""
Generates three emotional variants (Happy, Normal, Sad) for every player
headshot found in rawImages/.

Each variant gets a mood badge drawn in the bottom-right corner:
  Happy  - green circle  with an upward arc  (smile)
  Normal - grey  circle  with a straight line (neutral)
  Sad    - blue  circle  with a downward arc  (frown)

Output files are written to images/ as:
  {stem}-happy.png  |  {stem}-normal.png  |  {stem}-sad.png
"""

from pathlib import Path
from PIL import Image, ImageDraw

RAW_DIR = Path(__file__).parent / "rawImages"
OUT_DIR = Path(__file__).parent / "images"

# Badge colours (R, G, B, A)
HAPPY_COLOR  = (60,  179, 113, 220)   # medium sea green
NORMAL_COLOR = (150, 150, 150, 220)   # grey
SAD_COLOR    = (70,  130, 180, 220)   # steel blue

FACE_COLOR   = (255, 255, 255, 255)   # white lines on badge

BADGE_RATIO  = 0.20   # badge diameter as fraction of image width
LINE_RATIO   = 0.30   # arc/line width as fraction of badge diameter
LINE_WIDTH   = 4      # px


def draw_badge(draw: ImageDraw.ImageDraw, cx: int, cy: int, r: int, mood: str, fill: tuple):
    """Draw a circular badge with a mood expression centred at (cx, cy)."""
    draw.ellipse([cx - r, cy - r, cx + r, cy + r], fill=fill)

    inner = int(r * LINE_RATIO)  # half-width of the expression line
    lw = max(LINE_WIDTH, int(r * 0.07))

    if mood == "happy":
        # Upward arc (smile): bounding box sits in bottom half of badge
        bbox = [cx - inner, cy - inner // 2, cx + inner, cy + inner + inner // 2]
        draw.arc(bbox, start=0, end=180, fill=FACE_COLOR, width=lw)
    elif mood == "normal":
        # Horizontal line
        draw.line([cx - inner, cy, cx + inner, cy], fill=FACE_COLOR, width=lw)
    else:  # sad
        # Downward arc (frown): bounding box sits in upper half of badge
        bbox = [cx - inner, cy - inner - inner // 2, cx + inner, cy + inner // 2]
        draw.arc(bbox, start=180, end=360, fill=FACE_COLOR, width=lw)


def make_variant(src: Image.Image, mood: str, badge_color: tuple) -> Image.Image:
    img = src.convert("RGBA")
    w, h = img.size

    r = int(w * BADGE_RATIO / 2)
    margin = int(r * 0.3)
    cx = w - r - margin
    cy = h - r - margin

    overlay = Image.new("RGBA", img.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)
    draw_badge(draw, cx, cy, r, mood, badge_color)

    combined = Image.alpha_composite(img, overlay)
    return combined.convert("RGB")


def main():
    OUT_DIR.mkdir(exist_ok=True)
    sources = sorted(RAW_DIR.glob("*.png"))

    if not sources:
        print(f"No PNG files found in {RAW_DIR}")
        return

    moods = [
        ("happy",  HAPPY_COLOR),
        ("normal", NORMAL_COLOR),
        ("sad",    SAD_COLOR),
    ]

    for src_path in sources:
        src = Image.open(src_path)
        stem = src_path.stem  # e.g. "2vQ1NBY8Mr-Pereyra"

        for mood, color in moods:
            out_path = OUT_DIR / f"{stem}-{mood}.png"
            variant = make_variant(src, mood, color)
            variant.save(out_path)

        print(f"  {stem}")

    total = len(sources) * len(moods)
    print(f"\nDone — {total} images written to {OUT_DIR}/")


if __name__ == "__main__":
    main()
