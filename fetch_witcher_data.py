"""
Fetch data from the Witcher API, download all images, and save each resource
to a CSV file (with a local_image_path column added).

API source : https://github.com/diwashrestha/WitcherAPI
Endpoints  :
  GET /Character  → characters.csv  + images/characters/
  GET /Monster    → monsters.csv    + images/monsters/
  GET /Weapon     → weapons.csv     + images/weapons/
  GET /Armor      → armors.csv      + images/armors/

Usage:
    python fetch_witcher_data.py
    python fetch_witcher_data.py --base-url http://localhost:5000
    python fetch_witcher_data.py --no-images
"""

from __future__ import annotations

import argparse
import os
import sys
import urllib.parse
from pathlib import Path

import requests
import pandas as pd

# ── Configuration ────────────────────────────────────────────────────────────

DEFAULT_BASE_URL = "http://localhost:5000"

ENDPOINTS: dict[str, str] = {
    "characters": "/Character",
    "monsters":   "/Monster",
    "weapons":    "/Weapon",
    "armors":     "/Armor",
}

IMAGES_ROOT = Path("images")
CSV_ROOT    = Path(".")          # CSV files go in the project root

# ── Helpers ──────────────────────────────────────────────────────────────────

session = requests.Session()
session.headers.update({"Accept": "application/json"})


def fetch_resource(base_url: str, path: str) -> list[dict]:
    """GET one API endpoint and return the JSON list."""
    url = base_url.rstrip("/") + path
    try:
        resp = session.get(url, timeout=30)
        resp.raise_for_status()
        return resp.json()
    except requests.exceptions.ConnectionError:
        print(f"  [ERROR] Cannot connect to {url}.")
        print("          Make sure the Witcher API is running (dotnet run) or")
        print("          pass --base-url with the correct host.")
        sys.exit(1)
    except requests.exceptions.Timeout:
        print(f"  [ERROR] Request to {url} timed out.")
        sys.exit(1)
    except requests.exceptions.HTTPError as exc:
        print(f"  [ERROR] HTTP {exc.response.status_code} for {url}")
        sys.exit(1)
    except ValueError:
        print(f"  [ERROR] Response from {url} is not valid JSON.")
        sys.exit(1)


def download_image(image_url: str, dest_folder: Path) -> str:
    """
    Download *image_url* into *dest_folder* and return the relative local path.
    Returns an empty string if the URL is blank or the download fails.
    """
    if not image_url:
        return ""

    # Derive a safe filename from the last segment of the URL
    filename = urllib.parse.unquote(image_url.rstrip("/").split("/")[-1])
    if not filename:
        return ""

    dest_path = dest_folder / filename
    if dest_path.exists():
        return str(dest_path)

    try:
        resp = session.get(image_url, timeout=30, stream=True)
        resp.raise_for_status()
        dest_path.write_bytes(resp.content)
        return str(dest_path)
    except Exception as exc:
        print(f"    [WARN] Could not download {image_url}: {exc}")
        return ""


def fetch_and_save(
    base_url: str,
    resource: str,
    endpoint: str,
    download_images: bool,
) -> None:
    """Fetch one resource, optionally download images, and write the CSV."""
    print(f"\n{'─'*50}")
    print(f"  Resource : {resource}")
    print(f"  Endpoint : {base_url.rstrip('/')}{endpoint}")

    records = fetch_resource(base_url, endpoint)
    if not records:
        print("  [WARN] No records returned — skipping.")
        return

    print(f"  Records  : {len(records)}")

    if download_images:
        img_folder = IMAGES_ROOT / resource
        img_folder.mkdir(parents=True, exist_ok=True)
        print(f"  Downloading images → {img_folder}/")

        local_paths: list[str] = []
        for i, record in enumerate(records, 1):
            img_url: str = record.get("imageUrl") or record.get("ImageUrl") or ""
            local = download_image(img_url, img_folder)
            local_paths.append(local)
            # Progress indicator every 10 items
            if i % 10 == 0 or i == len(records):
                print(f"    {i}/{len(records)} images processed", end="\r")
        print()

        for record, path in zip(records, local_paths):
            record["local_image_path"] = path

    df = pd.DataFrame(records)
    csv_path = CSV_ROOT / f"{resource}.csv"
    df.to_csv(csv_path, index=False, encoding="utf-8")
    print(f"  Saved CSV : {csv_path}  ({len(df)} rows × {len(df.columns)} cols)")


# ── Entry point ───────────────────────────────────────────────────────────────

def main() -> None:
    parser = argparse.ArgumentParser(
        description="Fetch all Witcher API data + images and save to CSV."
    )
    parser.add_argument(
        "--base-url",
        default=DEFAULT_BASE_URL,
        help=f"Base URL of the running Witcher API  (default: {DEFAULT_BASE_URL})",
    )
    parser.add_argument(
        "--no-images",
        action="store_true",
        help="Skip image downloads (only save CSV files).",
    )
    args = parser.parse_args()

    print(f"Witcher API Data Fetcher")
    print(f"Base URL : {args.base_url}")
    print(f"Images   : {'disabled' if args.no_images else f'→ {IMAGES_ROOT}/'}")

    for resource, endpoint in ENDPOINTS.items():
        fetch_and_save(
            base_url=args.base_url,
            resource=resource,
            endpoint=endpoint,
            download_images=not args.no_images,
        )

    print(f"\n{'─'*50}")
    print("Done.")
    if not args.no_images:
        print(f"Images saved under: {IMAGES_ROOT.resolve()}/")


if __name__ == "__main__":
    main()

