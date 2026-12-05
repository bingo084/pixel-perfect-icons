#!/usr/bin/env python3
"""Extract reviewed app icon layers from the APK installed on an ADB device."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import shlex

from cleanicons.themed import original_entries, original_path, theme_specs
from scan import read_entry, shell

ROOT = Path(__file__).resolve().parent


def extract(package, artwork):
    paths = shell("pm path " + shlex.quote(package)).splitlines()
    candidates = [path.removeprefix("package:") for path in paths
                  if path.startswith("package:") and not Path(path).name.startswith("split_")]
    if len(candidates) != 1:
        raise ValueError("Expected one base APK for " + package)
    base = candidates[0]
    folder = ROOT / ".cache/theme-originals" / package
    folder.mkdir(parents=True, exist_ok=True)
    entries = original_entries(artwork)
    if bootstrap := artwork.get("numeric_mapping", {}).get("bootstrap_artwork"):
        entries.append(bootstrap)
    for entry in entries:
        path = original_path(ROOT, package, entry["entry"])
        content = read_entry(base, entry["entry"])
        if hashlib.sha256(content).hexdigest() != entry["sha256"]:
            raise ValueError("Original icon resource has changed: " + str(path))
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content)
    (folder / "AndroidManifest.xml").write_bytes(read_entry(base, "AndroidManifest.xml"))
    print("Extracted original icon resources for " + package)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--serial", help="ADB transport serial")
    parser.add_argument("--package", help="Extract artwork from one reviewed source package")
    args = parser.parse_args()
    if args.serial:
        os.environ["ANDROID_SERIAL"] = args.serial
    sources = {package: theme for package, theme in theme_specs(ROOT).items() if theme["theme_only"]}
    if args.package:
        targets = json.loads((ROOT / "targets.json").read_text())["apps"]
        for target in targets:
            for key in ("adaptive_artwork", "original_artwork"):
                if artwork := target.get(key):
                    sources[artwork["package"]] = artwork
        if args.package not in sources:
            raise SystemExit("No reviewed original icon layers for " + args.package)
        sources = {args.package: sources[args.package]}
    for package, artwork in sources.items():
        extract(package, artwork)


if __name__ == "__main__":
    main()
