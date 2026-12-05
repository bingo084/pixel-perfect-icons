"""Bundle the offline KSU interface and reviewed icon comparisons."""

import hashlib
import json
from pathlib import Path
import shutil

from preview import FONT, circle, compose_layers, render_adaptive, run
from cleanicons.artwork import bitmap_background, bitmap_source, foreground_scale
from cleanicons.themed import PALETTES

SDK_SHA256 = "35d1da95e89db19398a1e848a98ec20ad72b4d85964033341d57dc2b7d39da36"


def build_webui(root: Path, destination: Path, spec: dict, version: str, themes: dict):
    sdk = root / "webui/vendor/kernelsu.js"
    if hashlib.sha256(sdk.read_bytes()).hexdigest() != SDK_SHA256:
        raise ValueError("Vendored KernelSU SDK changed; review its pinned version and checksum")
    inventory = json.loads((root / ".cache/inventory.json").read_text())
    scanned = {a["package"]: a for a in inventory["apps"]}
    reasons = json.loads((root / "selection.json").read_text())
    shutil.copytree(root / "webui", destination)
    assets = destination / "assets"
    assets.mkdir()
    apps = []
    for target in spec["apps"]:
        package = target["package"]
        if artwork := target.get("adaptive_artwork"):
            before, after = package + ".before.png", package + ".after.png"
            render_adaptive(root, target["original_artwork"], assets / before)
            render_adaptive(root, artwork, assets / after)
            apps.append(dict(package=package, name=target["label"], reason=reasons[package],
                             before="assets/" + before, after="assets/" + after, source=artwork["label"]))
            continue
        original = scanned.get(package)
        if not original or original["version_code"] != target["version_code"]:
            raise ValueError("Icon comparison needs a matching APK scan: " + package)
        selected_ids = {r["id"] for r in target["roots"] + target.get("seed_roots", [])}
        bitmaps = [(r, v) for r in original["roots"] if r["id"] in selected_ids
                   for v in r["variants"] if not v["file"].endswith(".xml")]
        before = None
        snapshot = root / "artwork/originals" / f"{package}-{target['version_code']}.png"
        if bitmaps:
            primary = original.get("primary_icon_id")
            _, variant = max(bitmaps, key=lambda rv: (rv[0]["id"] == primary, len(rv[1]["config"])))
            name = package + ".before.png"
            circle(root / variant["file"], assets / name)
            before = "assets/" + name
        elif snapshot.is_file():
            name = package + ".before.png"
            shutil.copyfile(snapshot, assets / name)
            before = "assets/" + name
        elif target.get("original_preview"):
            name = package + ".before.png"
            # The installer replaces this explicit placeholder with the exact APK PNG.
            run("magick", "-size", "160x160", "xc:transparent", "-fill", "#eef1f7",
                "-draw", "circle 80,80 80,0", "-font", FONT, "-pointsize", "16",
                "-fill", "#788397", "-gravity", "center", "-annotate", "+0+0", "待提取", assets / name)
            before = "assets/" + name
        after = package + ".after.png"
        if bitmap := bitmap_source(root, target):
            source = "应用原图"
            circle(bitmap, assets / after, background=bitmap_background(target))
        else:
            source = "补全计划"
            upstream = root / ".cache/upstream" / package
            merged = assets / (package + ".layers.png")
            compose_layers(upstream / "0.png", upstream / "1.png", merged, foreground_scale(target))
            circle(merged, assets / after, adaptive=True)
            merged.unlink()
        apps.append({"package": package, "name": target["label"], "reason": reasons[package],
                     "before": before, "after": "assets/" + after, "source": source})
    themed = []
    for package, theme in themes.items():
        folder = root / "artwork/themed" / package
        entry = dict(package=package, name=theme["label"], reason=theme["reason"], source=theme["source"])
        for stage in ("before", "after"):
            for mode in PALETTES:
                image = f"{stage}-{mode}.png"
                dest = f"{package}.themed-{image}"
                shutil.copyfile(folder / image, assets / dest)
                key = stage if mode == "light" else stage + "Dark"
                entry[key] = "assets/" + dest
        themed.append(entry)
    catalog = {"version": version, "apps": apps, "themed": themed}
    (destination / "catalog.json").write_text(json.dumps(catalog, ensure_ascii=False, indent=2) + "\n")
    return catalog
