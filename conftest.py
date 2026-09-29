"""Test the current checkout instead of stale globally installed packages."""
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
for package in sorted((ROOT / "mcp-servers").iterdir()):
    if package.is_dir():
        sys.path.insert(0, str(package))
