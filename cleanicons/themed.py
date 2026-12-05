"""Reviewed monochrome artwork and the original color resources used alongside it."""

import hashlib
import json
from pathlib import Path
import re
import shutil
import xml.etree.ElementTree as ET
import zipfile

from cleanicons.resources import dump, xml_tree

ANDROID = "http://schemas.android.com/apk/res/android"
PALETTES = ("light", "dark")
VECTOR_ENUMS = {
    "fillType": {"0": "nonZero", "1": "evenOdd"},
    "strokeLineCap": {"0": "butt", "1": "round", "2": "square"},
    "strokeLineJoin": {"0": "miter", "1": "round", "2": "bevel"},
}


def theme_specs(root):
    return json.loads((root / "themed-icons.json").read_text())


def monochrome_source(root, package, theme):
    path = root / "artwork/themed" / package / "monochrome.png"
    content = path.read_bytes()
    if not content.startswith(b"\x89PNG\r\n\x1a\n") or hashlib.sha256(content).hexdigest() != theme["mask_sha256"]:
        raise ValueError("Monochrome artwork changed since review: " + package)
    return path


def original_entries(theme):
    if "legacy_bitmap" in theme:
        return [theme["legacy_bitmap"]]
    return [entry for layer in theme["color_layers"].values() if isinstance(layer, list) for entry in layer]


def original_path(root, package, entry):
    if not re.fullmatch(r"[A-Za-z0-9_.-]+(?:/[A-Za-z0-9_.-]+)+", entry) or ".." in Path(entry).parts:
        raise ValueError("Invalid original icon asset path: " + entry)
    return root / ".cache/theme-originals" / package / entry


def verified_original_path(root, package, entry):
    path = original_path(root, package, entry["entry"])
    if hashlib.sha256(path.read_bytes()).hexdigest() != entry["sha256"]:
        raise ValueError("Original icon artwork changed: " + str(path))
    return path


def original_icon(root, target, app, aapt2, write_xml, *, artwork=None):
    """Reuse reviewed adaptive icon layers from their source APK."""
    theme = app["theme"] if artwork is None else artwork
    package = theme.get("package", app["package"])
    version_code = theme.get("version_code", app["version_code"])
    original = root / ".cache/theme-originals" / package
    if not (original / "AndroidManifest.xml").is_file():
        raise ValueError("Run python fetch_theme_originals.py to extract original icon assets: " + package)
    source_apk = target / "original-assets.apk"
    with zipfile.ZipFile(source_apk, "w") as archive:
        archive.write(original / "AndroidManifest.xml", "AndroidManifest.xml")
        for entry in original_entries(theme):
            path = verified_original_path(root, package, entry)
            if path.suffix == ".xml":
                archive.write(path, entry["entry"])
    manifest = xml_tree(dump(aapt2, source_apk, "xmltree", "AndroidManifest.xml")).children[0]
    if manifest.attrs["versionCode"] != version_code or manifest.attrs["package"] != package:
        raise ValueError("Original color artwork needs its matching installed APK: " + package)

    icon = ET.Element("adaptive-icon")
    if bitmap := theme.get("legacy_bitmap"):
        source = original_path(root, package, bitmap["entry"])
        output = target / "res/drawable-nodpi/original_bitmap.png"
        output.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, output)
        write_xml(target / "res/drawable/original_bitmap_layer.xml", ET.Element("bitmap", {
            f"{{{ANDROID}}}src": "@drawable/original_bitmap", f"{{{ANDROID}}}gravity": "fill"}))
        # Match the existing white plate and keep the bitmap within the visible viewport.
        ET.SubElement(icon, "background", {f"{{{ANDROID}}}drawable": "@android:color/white"})
        foreground = ET.SubElement(icon, "foreground")
        ET.SubElement(foreground, "inset", {f"{{{ANDROID}}}drawable": "@drawable/original_bitmap_layer",
                                            f"{{{ANDROID}}}inset": "16.666667%"})
        return icon

    layers = theme["color_layers"]
    for name in ("background", "foreground", "monochrome"):
        if name == "monochrome" and name not in layers:
            continue
        layer = layers[name]
        drawable = "@drawable/original_" + name
        if isinstance(layer, str):
            if not re.fullmatch(r"#[0-9a-fA-F]{8}", layer):
                raise ValueError("Invalid original color")
            colors = ET.Element("resources")
            ET.SubElement(colors, "color", {"name": "original_" + name}).text = layer
            write_xml(target / "res/values" / ("original_" + name + ".xml"), colors)
            drawable = "@color/original_" + name
        else:
            for entry in layer:
                config = entry["config"]
                if config and not re.fullmatch(r"[A-Za-z0-9+_-]+", config):
                    raise ValueError("Invalid original icon configuration: " + config)
                path = original_path(root, package, entry["entry"])
                folder = "drawable-" + config if config else "drawable"
                output = target / "res" / folder / ("original_" + name + path.suffix)
                if path.suffix == ".xml":
                    node = xml_tree(dump(aapt2, source_apk, "xmltree", entry["entry"])).children[0]
                    if node.tag != "vector":
                        raise ValueError("Expected an original vector drawable: " + entry["entry"])
                    write_xml(output, vector_xml(node))
                else:
                    output.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copyfile(path, output)
        ET.SubElement(icon, name, {f"{{{ANDROID}}}drawable": drawable})
    return icon


def vector_xml(node):
    if any(value.startswith(("@", "?")) for value in node.attrs.values()):
        raise ValueError("Original vector contains an unresolved resource reference")
    attributes = {f"{{{ANDROID}}}{key}": VECTOR_ENUMS.get(key, {}).get(value, value)
                  for key, value in node.attrs.items()}
    result = ET.Element(node.tag, attributes)
    result.extend(vector_xml(child) for child in node.children)
    return result
