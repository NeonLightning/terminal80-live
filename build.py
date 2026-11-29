#!/usr/bin/env python3
"""Build the Live Terminal addon into the central Kodi repository."""
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED, ZipInfo
import subprocess
import sys
import xml.etree.ElementTree as ET
ROOT = Path(__file__).resolve().parent
REPO = ROOT.parent / "neonlightning.github.io" / "repo"
ADDON_ID = "service.terminal80.live"
OUTPUT = REPO / ADDON_ID
manifest = ET.parse(ROOT / "addon.xml").getroot()
version = manifest.get("version")
if manifest.get("id") != ADDON_ID or not version:
    raise SystemExit("Invalid addon manifest")
OUTPUT.mkdir(parents=True, exist_ok=True)
for name in ("addon.xml", "icon.png"):
    (OUTPUT / name).write_bytes((ROOT / name).read_bytes())
package = OUTPUT / f"{ADDON_ID}-{version}.zip"
with ZipFile(package, "w", ZIP_DEFLATED, compresslevel=9) as archive:
    for name in ("addon.xml", "service.py", "icon.png", "LICENSE.txt"):
        info = ZipInfo(f"{ADDON_ID}/{name}", (1980, 1, 1, 0, 0, 0))
        info.compress_type = ZIP_DEFLATED
        info.external_attr = 0o644 << 16
        archive.writestr(info, (ROOT / name).read_bytes())
with ZipFile(package) as archive:
    if archive.testzip() or f"{ADDON_ID}/addon.xml" not in archive.namelist():
        raise SystemExit(f"Invalid package: {package}")
subprocess.run([sys.executable, str(REPO / "build_catalog.py")], check=True)
print(package)
