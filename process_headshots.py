"""
Processes a directory of PNG headshot images through a multi-step pipeline:

  1. DNN face detection via face-crop-plus (RetinaFace)
  2. Haar cascade fallback for undetected faces
  3. Geometric heuristic as last resort — WARNING is logged
  4. Background removal via rembg (transparent PNG)
  5. Two output sizes saved via Pillow:
       150×150 → <input_dir>/large/<stem>.png
        50×50  → <input_dir>/small/<stem>.png

Originals are never modified.

Usage:
    python process_headshots.py <input_dir>
"""

import argparse
import sys
import tempfile
from pathlib import Path

import cv2
import numpy as np
from PIL import Image
from rembg import remove as rembg_remove
from face_crop_plus import Cropper


# Padding multipliers for manual fallback crop (relative to face-box height).
# Generous top for hair/forehead; moderate sides; small bottom for chin.
_PAD = {"top": 1.2, "bottom": 0.4, "left": 0.5, "right": 0.5}


# ---------------------------------------------------------------------------
# Face detection helpers
# ---------------------------------------------------------------------------

def _detect_haar(img_path: Path, cascade: cv2.CascadeClassifier) -> tuple | None:
    """Return (x, y, w, h) of the largest face found by Haar, or None."""
    img_gray = cv2.imread(str(img_path), cv2.IMREAD_GRAYSCALE)
    if img_gray is None:
        return None
    faces = cascade.detectMultiScale(
        img_gray, scaleFactor=1.1, minNeighbors=5, minSize=(30, 30)
    )
    if not len(faces):
        return None
    areas = [fw * fh for (_, _, fw, fh) in faces]
    return tuple(int(v) for v in faces[int(np.argmax(areas))])


def _heuristic_bbox(w: int, h: int) -> tuple:
    """Full width, top two-thirds of the image height, x/y at origin."""
    return (0, 0, w, int(h * 2 / 3))


# ---------------------------------------------------------------------------
# Crop helpers
# ---------------------------------------------------------------------------

def _head_crop(img: Image.Image, bbox: tuple, pad: dict = _PAD) -> Image.Image:
    """
    Return a square crop centered on *bbox* with head-shot padding.

    Strategy:
      1. Expand the face box by padding multipliers.
      2. Calculate a square whose side = max(padded_width, padded_height).
      3. Center that square on the face center and shift it wholly inside
         the image bounds (without resizing).
      4. If the image itself is smaller than the target square, pad the
         result with black pixels so the output is always square.
    """
    x, y, fw, fh = bbox
    w, h = img.size

    # Padded region (pre-square)
    x1 = x - int(fh * pad["left"])
    y1 = y - int(fh * pad["top"])
    x2 = x + fw + int(fh * pad["right"])
    y2 = y + fh + int(fh * pad["bottom"])

    # Target square side, centered on the padded region
    side = max(x2 - x1, y2 - y1)
    cx = (x1 + x2) // 2
    cy = (y1 + y2) // 2
    x1 = cx - side // 2
    y1 = cy - side // 2
    x2 = x1 + side
    y2 = y1 + side

    # Shift to keep the square inside the image (preserving size)
    if x1 < 0:
        x2 -= x1
        x1 = 0
    if y1 < 0:
        y2 -= y1
        y1 = 0
    if x2 > w:
        x1 -= x2 - w
        x2 = w
    if y2 > h:
        y1 -= y2 - h
        y2 = h

    # Clamp hard — handles images smaller than the desired square
    x1, y1 = max(0, x1), max(0, y1)
    x2, y2 = min(w, x2), min(h, y2)

    cropped = img.crop((x1, y1, x2, y2))
    cw, ch = cropped.size

    if cw == ch:
        return cropped

    # Pad to square when the image is too small to accommodate the full crop
    canvas_size = max(cw, ch)
    canvas = Image.new(img.mode, (canvas_size, canvas_size), (0, 0, 0))
    canvas.paste(cropped, ((canvas_size - cw) // 2, (canvas_size - ch) // 2))
    return canvas


# ---------------------------------------------------------------------------
# Background removal + resize
# ---------------------------------------------------------------------------

def _remove_bg(img: Image.Image) -> Image.Image:
    """Remove background; always returns an RGBA PIL Image."""
    return rembg_remove(img.convert("RGBA"))


def _save_sizes(img: Image.Image, stem: str, large_dir: Path, small_dir: Path):
    """Resize to 150×150 and 50×50, save as RGBA PNG."""
    img.resize((150, 150), Image.LANCZOS).save(large_dir / f"{stem}.png")
    img.resize((50, 50), Image.LANCZOS).save(small_dir / f"{stem}.png")


def _save_processed(img: Image.Image, stem: str, processed_dir: Path):
    img.save(processed_dir / f"{stem}.png")


# ---------------------------------------------------------------------------
# Per-image pipeline
# ---------------------------------------------------------------------------

def _process_image(
    img_path: Path,
    dnn_crop_dir: Path,
    large_dir: Path,
    small_dir: Path,
    haar: cv2.CascadeClassifier | None,
    no_face_files: list,
) -> str:
    """
    Run the full pipeline for one image.
    Returns the detection method used: "DNN", "Haar", or "Heuristic".
    """
    stem = img_path.stem
    dnn_result = dnn_crop_dir / img_path.name

    if dnn_result.exists():
        cropped = Image.open(dnn_result)
        method = "DNN"
    else:
        original = Image.open(img_path)

        bbox = _detect_haar(img_path, haar) if haar is not None else None
        if bbox:
            cropped = _head_crop(original, bbox)
            method = "Haar"
        else:
            print(
                f"  WARNING: No face detected in '{img_path.name}' "
                "— falling back to heuristic crop"
            )
            no_face_files.append(img_path.name)
            iw, ih = original.size
            cropped = _head_crop(original, _heuristic_bbox(iw, ih))
            method = "Heuristic"

    bg_removed = _remove_bg(cropped)
    _save_sizes(bg_removed, stem, large_dir, small_dir)
    #_save_processed(bg_removed, stem, large_dir)
    return method


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

def main():
    parser = argparse.ArgumentParser(
        description=(
            "Process headshot PNGs: "
            "face-crop (DNN → Haar → heuristic) → background removal → "
            "150×150 + 50×50 output sizes."
        )
    )
    parser.add_argument("input_dir", help="Directory containing .png images to process.")
    args = parser.parse_args()

    input_dir = Path(args.input_dir).resolve()
    if not input_dir.is_dir():
        print(f"ERROR: '{input_dir}' is not a directory.")
        sys.exit(1)

    pngs = sorted(p for p in input_dir.glob("*.png"))
    if not pngs:
        print(f"No PNG files found in {input_dir}")
        sys.exit(0)

    print(f"Found {len(pngs)} image(s) in {input_dir}")
    print("Step 1/4 — DNN face detection + crop (face-crop-plus / RetinaFace)...")

    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)

        # --- DNN detection + crop ---
        cropper = Cropper(
            output_size=512,
            output_format="png",
            strategy="largest",
            det_threshold=0.5,
            enh_threshold=None,
        )
        cropper.process_dir(input_dir=str(input_dir), output_dir=str(tmp_path))

        # --- Create output dirs after face-crop-plus to avoid it seeing them ---
        large_dir = input_dir / "large"
        small_dir = input_dir / "small"
        large_dir.mkdir(exist_ok=True)
        small_dir.mkdir(exist_ok=True)

        # --- Load Haar cascade ---
        haar_path = cv2.data.haarcascades + "haarcascade_frontalface_default.xml"
        haar = cv2.CascadeClassifier(haar_path)
        if haar.empty():
            print("  WARNING: Haar cascade failed to load — Haar fallback disabled.")
            haar = None

        print("Step 2/4 — Haar fallback / heuristic for any undetected faces...")
        print("Step 3/4 — Background removal (rembg)...")
        print("Step 4/4 — Resize and save...")
        print()

        counts: dict[str, int] = {"DNN": 0, "Haar": 0, "Heuristic": 0}
        no_face_files: list[str] = []

        for img_path in pngs:
            try:
                method = _process_image(
                    img_path, tmp_path, large_dir, small_dir, haar, no_face_files
                )
                counts[method] += 1
                print(f"  [{method:10s}] {img_path.name}")
            except Exception as exc:
                print(f"  [ERROR     ] {img_path.name}: {exc}")

    total = sum(counts.values())
    print(f"\nDone — {total} image(s) processed.")
    print(
        f"  DNN: {counts['DNN']}  |  Haar: {counts['Haar']}  "
        f"|  Heuristic: {counts['Heuristic']}"
    )
    if no_face_files:
        print(f"\n  WARNING: {len(no_face_files)} image(s) had no face detected:")
        for name in no_face_files:
            print(f"    - {name}")


if __name__ == "__main__":
    main()
