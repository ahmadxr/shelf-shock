"""Where things live."""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "data" / "raw"
REFERENCE = ROOT / "data" / "reference"
MANIFEST = ROOT / "data" / "manifest.csv"
