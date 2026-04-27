"""
Downloads headshot images for each player in League.json.

URL priority:
  1. MnufcId present -> MLS Soccer CDN
  2. MnufcId absent  -> ASA S3 headshots (requires AsaId)

Images are saved to rawImages/ as "{asaId}-{name}.png".
If a player has no AsaId, '123' is used in its place.
"""

import json
import urllib.request
import urllib.error
from pathlib import Path

BASE = Path(__file__).parent
OUT_DIR = BASE / "rawImages"

MLS_URL = "https://images.mlssoccer.com/image/private/t_editorial_squared_6_desktop/f_png/mls-min/{}.png"
ASA_URL = "https://american-soccer-analysis-headshots.s3.amazonaws.com/player_headshots/{}.png"


def download(url: str, dest: Path) -> bool:
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=15) as resp:
            dest.write_bytes(resp.read())
        return True
    except urllib.error.HTTPError as e:
        print(f"  HTTP {e.code}: {url}")
    except Exception as e:
        print(f"  Error: {e}")
    return False


def main():
    OUT_DIR.mkdir(exist_ok=True)

    with open(BASE / "League.json", encoding="utf-8") as f:
        league = json.load(f)

    for team in league["Degenerates"]:
        for player in team["Players"]:
            name = player["Name"]
            asa_id = player.get("AsaId", "")
            mnufc_id = player.get("MnufcId", "")

            if mnufc_id:
                url = MLS_URL.format(mnufc_id)
            elif asa_id:
                url = ASA_URL.format(asa_id)
            else:
                print(f"  SKIP {name}: no ids available")
                continue

            file_prefix = asa_id if asa_id else "123"
            dest = OUT_DIR / f"{file_prefix}-{name}.png"

            print(f"Downloading {name} ({team['Name']})...")
            if download(url, dest):
                print(f"  -> {dest.name}")
            else:
                print(f"  FAILED: {name}")

    print("\nDone.")


if __name__ == "__main__":
    main()
