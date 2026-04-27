"""
Populates AsaId and MnufcId fields in League.json by looking up player names
against asa-Players.json (player_id) and mnufc-Players.json (id).
"""

import json
import unicodedata
from pathlib import Path

BASE = Path(__file__).parent

# Manual overrides: League.json Name -> (asa last-name keyword, mnufc name keyword)
# Used when the short name in League.json doesn't directly match a last name in the source files.
OVERRIDES = {
    "Nectar":   ("Triantis",      "Triantis"),       # Nectarios Triantis
    "Bongi":    ("Hlongwane",     "Hlongwane"),       # Bongokuhle Hlongwane
    "James":    ("James",         "Rodríguez"),       # James Rodríguez (ASA stores "James Rodríguez")
    "Mamadou":  ("Dieng",         "Dieng"),           # Mamadou Dieng (ASA stores "Dieng Mamadou")
    "JA-Smith": (None,            "Adebayo-Smith"),   # No ASA entry
    "Calderia": (None,            "Caldeira"),        # Spelling variant; no ASA entry
}

# Manual id overrides for players missing from source files entirely.
MANUAL_IDS = {
    "Randell": {"AsaId": "", "MnufcId": "tqgkd4eqwhmgkdwzamyp"},
}

# MnufcId entries known to be data errors (image URLs, etc.) - leave empty.
MNUFC_BAD_IDS = {"https://www.mnufc.com/assets/images/Fallback-Headshot.png"}


def normalize(text: str) -> str:
    """Lowercase and strip accents for loose matching."""
    return unicodedata.normalize("NFD", text).encode("ascii", "ignore").decode().lower()


def build_asa_lookup(players: list) -> dict:
    """Build a dict keyed by every word in player_name (normalized)."""
    lookup = {}
    for p in players:
        for word in p["player_name"].split():
            key = normalize(word)
            lookup.setdefault(key, p["player_id"])
    return lookup


def build_mnufc_lookup(players: list) -> dict:
    """Build a dict keyed by the name field (normalized)."""
    lookup = {}
    for p in players:
        key = normalize(p["name"])
        mnufc_id = p["id"]
        if mnufc_id not in MNUFC_BAD_IDS:
            lookup[key] = mnufc_id
        else:
            lookup[key] = ""
    return lookup


def resolve(league_name: str, asa_lookup: dict, mnufc_lookup: dict) -> tuple[str, str]:
    asa_key, mnufc_key = league_name, league_name

    if league_name in OVERRIDES:
        asa_override, mnufc_override = OVERRIDES[league_name]
        asa_key = asa_override
        mnufc_key = mnufc_override

    asa_id = asa_lookup.get(normalize(asa_key), "") if asa_key else ""
    mnufc_id = mnufc_lookup.get(normalize(mnufc_key), "") if mnufc_key else ""
    return asa_id, mnufc_id


def main():
    with open(BASE / "League.json", encoding="utf-8") as f:
        league = json.load(f)
    with open(BASE / "asa-Players.json", encoding="utf-8") as f:
        asa_players = json.load(f)
    with open(BASE / "mnufc-Players.json", encoding="utf-8") as f:
        mnufc_players = json.load(f)

    asa_lookup = build_asa_lookup(asa_players)
    mnufc_lookup = build_mnufc_lookup(mnufc_players)

    unresolved = []

    for team in league["Degenerates"]:
        for player in team["Players"]:
            name = player["Name"]

            if name in MANUAL_IDS:
                player["AsaId"] = MANUAL_IDS[name]["AsaId"]
                player["MnufcId"] = MANUAL_IDS[name]["MnufcId"]
                continue

            asa_id, mnufc_id = resolve(name, asa_lookup, mnufc_lookup)
            player["AsaId"] = asa_id
            player["MnufcId"] = mnufc_id

            if not asa_id and not mnufc_id:
                unresolved.append(f"  {team['Name']}: {name}")

    with open(BASE / "League.json", "w", encoding="utf-8") as f:
        json.dump(league, f, indent="\t", ensure_ascii=False)
        f.write("\n")

    print("League.json updated.")
    if unresolved:
        print("WARNING - could not resolve IDs for:")
        print("\n".join(unresolved))


if __name__ == "__main__":
    main()
