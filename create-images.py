"""
Generates Happy, Normal, and Sad image variants for every player headshot
in rawImages/ using the Google Gemini image-editing API.

Configuration is loaded from a .env file (see .env.example).
"""

import mimetypes
import os
import time
from pathlib import Path

from dotenv import load_dotenv
from google import genai
from google.genai import types

load_dotenv()

BASE = Path(__file__).parent
RAW_DIR = BASE / "rawImages"
OUT_DIR = BASE / "images"

# Stay safely within the 5-requests-per-minute API limit.
# 60s / 5 RPM = 12s per request; 13s gives a small safety buffer.
RATE_LIMIT_DELAY_SECS = 13

MOODS = {
    "happy": "Edit the image to make the person comically happy without changing anything else.",
    "normal": "Edit the image to make the person look completely neutral and normal without changing anything else.",
    "sad": "Edit the image to make the person comically sad without changing anything else.",
}


def save_binary_file(path: Path, data: bytes):
    path.write_bytes(data)
    print(f"    Saved: {path.name}")


def generate_variant(client, model: str, image_bytes: bytes, prompt: str, out_stem: Path):
    contents = [
        types.Content(
            role="user",
            parts=[
                types.Part.from_bytes(mime_type="image/png", data=image_bytes),
                types.Part.from_text(text=prompt),
            ],
        ),
    ]
    config = types.GenerateContentConfig(response_modalities=["IMAGE", "TEXT"])

    try:
        for chunk in client.models.generate_content_stream(
            model=model, contents=contents, config=config
        ):
            if chunk.parts is None:
                continue
            part = chunk.parts[0]
            if part.inline_data and part.inline_data.data:
                ext = mimetypes.guess_extension(part.inline_data.mime_type) or ".png"
                save_binary_file(Path(f"{out_stem}{ext}"), part.inline_data.data)
            elif text := chunk.text:
                print(f"    API: {text}")
    except Exception as e:
        print(f"\nERROR: {e}")
        raise


def main():
    OUT_DIR.mkdir(exist_ok=True)

    api_key = os.environ.get("GEMINI_API_KEY")
    if not api_key:
        raise ValueError("GEMINI_API_KEY is not set. Add it to a .env file or your environment.")

    client = genai.Client(api_key=api_key)
    model = "gemini-2.5-flash-image"

    images = sorted(RAW_DIR.glob("*.png"))
    if not images:
        print(f"No PNG files found in {RAW_DIR}")
        return

    print(f"Found {len(images)} images. Generating {len(MOODS)} variants each...\n")

    for img_path in images:
        stem = img_path.stem
        image_bytes = img_path.read_bytes()
        print(f"Processing: {stem}")

        for i, (mood, prompt) in enumerate(MOODS.items()):
            if i > 0 or img_path != images[0]:
                time.sleep(RATE_LIMIT_DELAY_SECS)
            print(f"  -> {mood}")
            out_stem = OUT_DIR / f"{stem}-{mood}"
            try:
                generate_variant(client, model, image_bytes, prompt, out_stem)
            except Exception:
                print("Stopping — no further images will be processed.")
                return

    print("\nDone.")


if __name__ == "__main__":
    main()
