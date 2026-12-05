import copy
from collections import Counter
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
import zipfile

from build import validate_target
from cleanicons.artwork import bootstrap_source
from cleanicons.resources import dump, file_values, launcher_icons, resolved_values, resource_table, xml_tree

ROOT = Path(__file__).resolve().parents[1]


class LauncherResourceTests(unittest.TestCase):
    def test_disabled_marketing_alias_is_included_but_non_launcher_is_not(self):
        tree = xml_tree('''E: manifest
  E: application
    A: android:icon(0x01010002)=@0x7f010001
    E: activity-alias
      A: android:name="MarketingAlias"
      A: android:enabled=false
      A: android:icon=@0x7f010002
      E: intent-filter
        E: action
          A: android:name="android.intent.action.MAIN"
        E: category
          A: android:name="android.intent.category.LAUNCHER"
    E: activity
      A: android:name="PaymentScreen"
      A: android:icon=@0x7f010099
''')
        refs, components = launcher_icons(tree)
        self.assertEqual(refs, ["@0x7f010001", "@0x7f010002"])
        self.assertEqual(components, ["MarketingAlias"])

    def test_density_and_version_specific_configurations_are_retained(self):
        table = resource_table('''resource 0x7f010001 mipmap/icon
  (xxhdpi) (file) res/A.png type=PNG
  (anydpi-v33) (file) res/B.xml type=XML
resource 0x7f010002 drawable/other
  () #ff000000
''')
        self.assertEqual([v["config"] for v in table["@0x7f010001"]["values"]], ["xxhdpi", "anydpi-v33"])
        self.assertEqual(table["@0x7f010002"]["name"], "drawable/other")

    def test_ambiguous_obfuscated_names_fail_closed(self):
        app = copy.deepcopy(json.loads((ROOT / "targets.json").read_text())["apps"][0])
        app["roots"] = [{"name": "mipmap/_"}, {"name": "mipmap/_"}]
        with self.assertRaisesRegex(ValueError, "Ambiguous"):
            validate_target(app)

    def test_named_alias_and_shrunk_resource_path_are_resolved(self):
        table = resource_table('''resource 0x7f010001 drawable/logo
  () @mipmap/pdd
resource 0x7f020001 mipmap/pdd
  (xxhdpi) "r/ab/icon.png"
''')
        values = list(resolved_values(table, "@0x7f010001"))
        self.assertEqual(values, [{"config": "xxhdpi", "value": '"r/ab/icon.png"'}])

    def test_resource_alias_cycle_is_rejected(self):
        table = resource_table('''resource 0x7f010001 drawable/a
  () @drawable/b
resource 0x7f010002 drawable/b
  () @drawable/a
''')
        with self.assertRaisesRegex(ValueError, "Cyclic"):
            list(resolved_values(table, "@0x7f010001"))

    def test_overlayable_targets_require_explicit_review(self):
        app = copy.deepcopy(json.loads((ROOT / "targets.json").read_text())["apps"][0])
        app["has_overlayable"] = True
        with self.assertRaisesRegex(ValueError, "policy"):
            validate_target(app)


class InstallerTests(unittest.TestCase):
    def install_simulation(self, version="42", sdk="37", device="komodo", legacy_dir=None,
                           legacy_removed=False):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            (folder / "targets.tsv").write_text("example.app\t42\tlocal.overlay\n")
            if legacy_dir:
                legacy = folder / legacy_dir / "pixel-clean-icons"
                legacy.mkdir(parents=True)
                if legacy_removed:
                    (legacy / "remove").touch()
            customize = (ROOT / "module/customize.sh").read_text().replace("/data/adb/", f"{tmp}/")
            script = f'''
KSU=true
MODPATH={tmp}
abort() {{ printf 'ABORT %s\\n' "$*"; exit 1; }}
ui_print() {{ :; }}
getprop() {{ case "$1" in ro.product.device) printf '%s' '{device}';; *) printf '%s' '{sdk}';; esac; }}
dumpsys() {{ printf '%s\\n' 'versionCode={version} minSdk=26'; }}
set_perm_recursive() {{ printf 'PERMISSIONS_APPLIED\\n'; }}
set_perm() {{ :; }}
{customize}
[ ! -f "$MODPATH/.refresh-pending" ] || printf 'REFRESH_PENDING\\n'
'''
            return subprocess.run(["sh", "-c", script], capture_output=True, text=True)

    def test_matching_versions_pass(self):
        result = self.install_simulation()
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertIn("PERMISSIONS_APPLIED", result.stdout)
        self.assertIn("REFRESH_PENDING", result.stdout)

    def test_legacy_module_blocks_install_unless_marked_for_removal(self):
        for folder, message in (("modules", "for uninstall in KernelSU"), ("modules_update", "install or update is pending")):
            with self.subTest(folder=folder):
                result = self.install_simulation(legacy_dir=folder)
                self.assertNotEqual(result.returncode, 0)
                self.assertIn(message, result.stdout)
                self.assertNotIn("PERMISSIONS_APPLIED", result.stdout)
                self.assertNotIn("REFRESH_PENDING", result.stdout)

    def test_legacy_uninstall_and_new_install_can_share_a_reboot(self):
        result = self.install_simulation(legacy_dir="modules", legacy_removed=True)
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertIn("REFRESH_PENDING", result.stdout)

    def test_install_accepts_android_11_and_later_with_other_models_and_app_versions(self):
        for sdk in ("30", "36", "37", "38"):
            with self.subTest(sdk=sdk):
                result = self.install_simulation(version="43", sdk=sdk, device="pudding")
                self.assertEqual(result.returncode, 0, result.stdout)
                self.assertIn("REFRESH_PENDING", result.stdout)

    def test_wrong_platform_aborts(self):
        result = self.install_simulation(sdk="29", device="pudding")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("Android 11 or newer is required", result.stdout)
        self.assertNotIn("PERMISSIONS_APPLIED", result.stdout)
        self.assertNotIn("REFRESH_PENDING", result.stdout)

    def test_shell_syntax(self):
        for script in (ROOT / "module").glob("*.sh"):
            subprocess.run(["sh", "-n", str(script)], check=True)


class BuiltArtifactTests(unittest.TestCase):
    def setUp(self):
        self.tools = ROOT / ".cache/toolchain/aapt2"
        self.apk = ROOT / "build/overlays/tv.danmaku.bili/overlay.apk"
        if not self.tools.exists() or not self.apk.exists():
            self.skipTest("Build the APKs first to run the binary resource regression checks")

    def test_compiled_adaptive_icon_keeps_version_specific_configuration(self):
        table = resource_table(dump(self.tools, self.apk, "resources"))
        icon = next(r for r in table.values() if r["name"] == "drawable/clean_icon")
        configs = {v["config"] for v in icon["values"]}
        self.assertIn("anydpi-v26", configs)
        self.assertIn("xxhdpi-v26", configs)

    def test_pre26_fallback_and_adaptive_variant_have_correct_drawable_types(self):
        legacy = xml_tree(dump(self.tools, self.apk, "xmltree", "res/drawable/clean_icon.xml"))
        adaptive = xml_tree(dump(self.tools, self.apk, "xmltree", "res/drawable-v26/clean_icon.xml"))
        self.assertIn("layer-list", {n.tag for n in legacy.walk()})
        self.assertIn("adaptive-icon", {n.tag for n in adaptive.walk()})


class NetdiskArtifactTests(unittest.TestCase):
    def setUp(self):
        self.tools = ROOT / ".cache/toolchain/aapt2"
        self.apk = ROOT / "build/overlays/com.baidu.netdisk/overlay.apk"
        if not self.tools.exists() or not self.apk.exists():
            self.skipTest("Build the APKs first")
        self.expected = {"drawable/ic_element_appicon_netdisk", "drawable/ic_element_appicon_op", "drawable/ic_element_appicon_svip"}

    def test_default_and_both_alternate_entry_icons_are_mapped(self):
        mapping = xml_tree(dump(self.tools, self.apk, "xmltree", "res/xml/overlays.xml"))
        self.assertEqual({n.attrs["target"] for n in mapping.walk() if n.tag == "item"}, self.expected)
        table = resource_table(dump(self.tools, self.apk, "resources"))
        icon = next(r for r in table.values() if r["name"] == "drawable/clean_icon")
        self.assertTrue({"v26", "mdpi-v26", "hdpi-v26", "xhdpi-v26", "xxhdpi-v26"}.issubset({v["config"] for v in icon["values"]}))

    def test_all_targets_are_unique_resources_in_the_base_apk(self):
        base = ROOT / ".cache/device/com.baidu.netdisk/base.apk"
        table = resource_table(dump(self.tools, base, "resources"))
        names = Counter(r["name"] for r in table.values())
        manifest = xml_tree(dump(self.tools, base, "xmltree", "AndroidManifest.xml"))
        refs, _ = launcher_icons(manifest)
        self.assertEqual({table[r]["name"] for r in refs}, self.expected)
        for name in self.expected:
            self.assertEqual(names[name], 1, name)


class PddIdlefishArtifactTests(unittest.TestCase):
    def setUp(self):
        self.tools = ROOT / ".cache/toolchain/aapt2"
        self.targets = {a["package"]: a for a in json.loads((ROOT / "targets.json").read_text())["apps"]}
        if not self.tools.exists():
            self.skipTest("Build the APKs first")

    def overlay(self, package):
        apk = ROOT / "build/overlays" / package / "overlay.apk"
        if not apk.exists():
            self.skipTest("Build the APKs first")
        return apk

    def test_pdd_maps_only_the_unique_base_launcher_alias(self):
        package = "com.xunmeng.pinduoduo"
        mapping = xml_tree(dump(self.tools, self.overlay(package), "xmltree", "res/xml/overlays.xml"))
        self.assertEqual([n.attrs["target"] for n in mapping.walk() if n.tag == "item"], ["drawable/logo"])
        table = resource_table(dump(self.tools, ROOT / ".cache/device" / package / "base.apk", "resources"))
        self.assertEqual(sum(e["name"] == "drawable/logo" for e in table.values()), 1)
        self.assertEqual(sum(e["name"] == "mipmap/pdd" for e in table.values()), 13)
        target_id = self.targets[package]["roots"][0]["id"]
        bitmaps = {path for _, path in file_values(table[target_id]) if path.endswith(".png")}
        if plan := self.targets[package].get("original_preview"):
            self.assertEqual((plan["apk"], plan["resolved_resource"]), ("base.apk", target_id))
            self.assertIn(plan["entry"], bitmaps)
        else:
            self.assertTrue(any((ROOT / ".cache/device" / package / "files" / path).is_file() for path in bitmaps))
        self.assertEqual(table[target_id]["name"], "mipmap/pdd")
        self.assertEqual(table[self.targets[package]["seed_roots"][0]["id"]]["name"], "drawable/logo")
        compiled = resource_table(dump(self.tools, self.overlay(package), "resources"))
        icon = next(r for r in compiled.values() if r["name"] == "drawable/clean_icon")
        self.assertIn("anydpi-v26", {v["config"] for v in icon["values"]})

    def test_idlefish_bootstrap_uses_badge_but_runtime_mapping_targets_the_normal_icon(self):
        package = "com.taobao.idlefish"
        mapping = xml_tree(dump(self.tools, self.overlay(package), "xmltree", "res/xml/overlays.xml"))
        self.assertEqual([n.attrs["target"] for n in mapping.walk() if n.tag == "item"],
                         ["drawable/appicon_skin_default_badge"])
        base = resource_table(dump(self.tools, ROOT / ".cache/device" / package / "base.apk", "resources"))
        self.assertEqual(base["@0x7f08021e"]["name"], "drawable/appicon_skin_default_badge")
        self.assertNotIn("@0x7f0807a6", base)
        self.assertEqual(self.targets[package]["roots"][0]["id"], "@0x7f0807a6")
        self.assertEqual(self.targets[package]["seed_roots"][0]["id"], "@0x7f08021e")
        self.assertEqual(self.targets[package]["mapping_mode"], "numeric-idmap-v11")

    def test_idlefish_uses_verified_upstream_layers_for_the_adaptive_icon(self):
        package = "com.taobao.idlefish"
        apk = self.overlay(package)
        table = resource_table(dump(self.tools, apk, "resources"))
        icon = next(r for r in table.values() if r["name"] == "drawable/clean_icon")
        self.assertTrue({"", "v26", "xxhdpi-v26"}.issubset({v["config"] for v in icon["values"]}))
        for entry in ["res/drawable-v26/clean_icon.xml", "res/drawable-xxhdpi-v26/clean_icon.xml"]:
            adaptive = xml_tree(dump(self.tools, apk, "xmltree", entry))
            self.assertIn("adaptive-icon", {n.tag for n in adaptive.walk()})
            self.assertTrue({"background", "foreground"}.issubset({n.tag for n in adaptive.walk()}))
        self.assertNotIn("artwork", self.targets[package])
        self.assertEqual(set(self.targets[package]["assets"]), {"0", "1"})
        with zipfile.ZipFile(apk) as archive:
            self.assertFalse(any(p.endswith("/clean_original.png") for p in archive.namelist()))
            for number, layer in [(0, "background"), (1, "foreground")]:
                paths = [p for p in archive.namelist() if p.endswith(f"/clean_{layer}.png")]
                self.assertEqual(len(paths), 1)
                self.assertEqual(archive.read(paths[0]), (ROOT / ".cache/upstream" / package / f"{number}.png").read_bytes())


class SplitLauncherArtifactTests(unittest.TestCase):
    def setUp(self):
        self.tools = ROOT / ".cache/toolchain/aapt2"
        self.apps = {a['package']: a for a in json.loads((ROOT / 'targets.json').read_text())['apps']}
        self.packages = ['cmb.pb', 'com.autonavi.minimap']
        if not all((ROOT / 'build/overlays' / p / 'overlay.apk').exists() for p in self.packages):
            self.skipTest('Build the APKs first')

    def test_actual_launcher_ids_exist_only_in_the_reviewed_density_split(self):
        for package in self.packages:
            with self.subTest(package=package):
                app = self.apps[package]
                folder = ROOT / '.cache/device' / package
                base = resource_table(dump(self.tools, folder / 'base.apk', 'resources'))
                split = resource_table(dump(self.tools, folder / app['numeric_target_apk'], 'resources'))
                target = app['roots'][0]
                self.assertNotIn(target['id'], base)
                self.assertEqual(split[target['id']]['name'], target['name'])
                refs, _ = launcher_icons(xml_tree(dump(self.tools, folder / 'base.apk', 'xmltree', 'AndroidManifest.xml')))
                self.assertEqual(refs, [target['id']])

    def test_bootstrap_preserves_original_bytes_density_and_changes_to_the_actual_icon(self):
        rows = {row.split('\t')[0]: row.split('\t') for row in (ROOT / 'build/module/numeric-targets.tsv').read_text().splitlines()}
        for package in self.packages:
            with self.subTest(package=package):
                app = self.apps[package]
                apk = ROOT / 'build/overlays' / package / 'overlay.apk'
                table = resource_table(dump(self.tools, apk, 'resources'))
                seed_id, seed = next((rid, r) for rid, r in table.items() if r['name'] == 'drawable/clean_seed')
                icon_id, icon = next((rid, r) for rid, r in table.items() if r['name'] == 'drawable/clean_icon')
                self.assertEqual([v['config'] for v in seed['values']], app['seed_roots'][0]['configs'])
                self.assertIn('xxhdpi-v26', {v['config'] for v in icon['values']})
                mapping = xml_tree(dump(self.tools, apk, 'xmltree', 'res/xml/overlays.xml'))
                items = [n for n in mapping.walk() if n.tag == 'item']
                self.assertEqual([(n.attrs['target'], n.attrs['value']) for n in items],
                                 [(app['seed_roots'][0]['name'], seed_id)])
                with zipfile.ZipFile(apk) as archive:
                    original = bootstrap_source(ROOT, app)
                    copies = [p for p in archive.namelist() if p.endswith('/clean_seed' + original.suffix)]
                    self.assertEqual(len(copies), 1)
                    self.assertEqual(archive.read(copies[0]), original.read_bytes())
                row = rows[package]
                self.assertEqual(len(row), 8)
                self.assertEqual(row[3:], [app['seed_roots'][0]['id'][1:], app['roots'][0]['id'][1:],
                                         app['numeric_target_crc'], seed_id[1:], icon_id[1:]])
                self.assertNotEqual(seed_id, icon_id)

    def test_changed_bootstrap_bytes_path_or_configuration_are_rejected(self):
        for fields in [{'sha256': '0' * 64}, {'file': '../outside.webp'}, {'config': 'hdpi'}]:
            app = copy.deepcopy(self.apps['cmb.pb'])
            app['bootstrap_artwork'].update(fields)
            with self.subTest(fields=fields), self.assertRaises(ValueError):
                bootstrap_source(ROOT, app)


class QQArtifactTests(unittest.TestCase):
    def test_ordinary_icon_uses_a_normal_named_overlay_with_adaptive_layers(self):
        tools = ROOT / '.cache/toolchain/aapt2'
        apk = ROOT / 'build/overlays/com.tencent.mobileqq/overlay.apk'
        if not apk.exists():
            self.skipTest('Build the APKs first')
        apps = json.loads((ROOT / 'targets.json').read_text())['apps']
        app = next(a for a in apps if a['package'] == 'com.tencent.mobileqq')
        self.assertNotIn('mapping_mode', app)
        root, = app['roots']
        self.assertEqual(root['name'], 'drawable/icon')
        self.assertEqual(root['configs'], ['xxhdpi'])
        self.assertNotIn('com.tencent.mobileqq', (ROOT / 'build/module/numeric-targets.tsv').read_text())
        mapping = xml_tree(dump(tools, apk, 'xmltree', 'res/xml/overlays.xml'))
        self.assertEqual([n.attrs['target'] for n in mapping.walk() if n.tag == 'item'], ['drawable/icon'])
        table = resource_table(dump(tools, apk, 'resources'))
        icon = next(r for r in table.values() if r['name'] == 'drawable/clean_icon')
        self.assertTrue({'v26', 'xxhdpi-v26'}.issubset({v['config'] for v in icon['values']}))
        with zipfile.ZipFile(apk) as archive:
            for number, layer in [(0, 'background'), (1, 'foreground')]:
                path = next(p for p in archive.namelist() if p.endswith('/clean_' + layer + '.png'))
                self.assertEqual(archive.read(path), (ROOT / '.cache/upstream/com.tencent.mobileqq' / f'{number}.png').read_bytes())
        scanned = next(a for a in json.loads((ROOT / '.cache/inventory.json').read_text())['apps'] if a['package'] == app['package'])
        self.assertEqual(scanned['primary_icon_id'], root['id'])
        self.assertEqual(scanned['roots'][0]['variants'][0]['path'], 'r/b/icon.png')


class RuntimeCheckerTests(unittest.TestCase):
    def run_checker(self, value, mode=None, state="STATE_ENABLED", dump_exit=0, lookup_exit=0,
                    mapping=True, packages=("example.app",), alternate_name=False):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            (folder / "check.sh").write_bytes((ROOT / "module/check.sh").read_bytes())
            (folder / "targets.tsv").write_text("".join(f"{package}\t42\tlocal.overlay\n" for package in packages))
            maps = "local.overlay\tmipmap/icon\n"
            if alternate_name:
                maps += "local.overlay\tdrawable/alternative\n"
            (folder / "maps.tsv").write_text(maps)
            command = folder / "cmd"
            command.write_text('''#!/bin/sh
if [ "$2" = dump ]; then
 printf 'mState: %s\\n' "$ICON_OVERLAY_STATE"
 if [ "$ICON_MAPPING" = 1 ]; then printf '%s\\n' '0x7f010001 -> 0x7f010002 (mipmap/icon -> drawable/clean_icon)'; fi
 exit "$ICON_DUMP_EXIT"
else
 printf '%s\\n' "$ICON_LOOKUP_VALUE"
 exit "$ICON_LOOKUP_EXIT"
fi
''')
            command.chmod(0o755)
            env = dict(os.environ, TMPDIR=tmp, PATH=tmp+os.pathsep+os.environ["PATH"], ICON_LOOKUP_VALUE=value,
                       ICON_OVERLAY_STATE=state, ICON_DUMP_EXIT=str(dump_exit), ICON_LOOKUP_EXIT=str(lookup_exit),
                       ICON_MAPPING="1" if mapping else "0")
            result = subprocess.run(["sh", str(folder / "check.sh"), *([mode] if mode else [])], capture_output=True, text=True, env=env)
            self.assertEqual(list(folder.glob("pixel-icons-status.*")), [])
            return result

    def test_enabled_mapping_with_original_resource_is_not_success(self):
        result = self.run_checker("res/mipmap-anydpi-v26/ic_launcher.xml")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("NOT SELECTED", result.stdout)

    def test_enabled_mapping_selecting_clean_icon_succeeds(self):
        result = self.run_checker("res/drawable-anydpi-v26/clean_icon.xml")
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertIn("Failed overlay/resource checks: 0", result.stdout)

    def test_parallel_status_keeps_every_package_in_input_order(self):
        packages = tuple(f"example.app{i}" for i in (7, 1, 4, 6, 2, 5))
        result = self.run_checker("res/drawable-anydpi-v26/clean_icon.xml", "--tsv", packages=packages)
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertEqual(result.stdout.splitlines(), [f"{package}\tactive\t-" for package in packages])

    def test_checker_accepts_one_of_multiple_names_and_reports_no_match(self):
        for mapping, expected in ((True, "active\t-"), (False, "inactive\tmapping-missing")):
            with self.subTest(mapping=mapping):
                result = self.run_checker("res/drawable/clean_icon.xml", "--tsv",
                                          mapping=mapping, alternate_name=True)
                self.assertEqual(result.stdout, f"example.app\t{expected}\n")
                self.assertEqual(result.returncode, 0 if mapping else 1)

    def test_webui_state_is_active_only_when_replacement_is_selected(self):
        for value, status, code in [("res/drawable-anydpi-v26/clean_icon.xml", "active", 0),
                                    ("res/mipmap-anydpi-v26/ic_launcher.xml", "inactive", 1)]:
            with self.subTest(value=value):
                result = self.run_checker(value, "--tsv")
                self.assertEqual(result.returncode, code)
                issue = "-" if status == "active" else "resource-not-selected"
                self.assertEqual(result.stdout, "example.app\t" + status + "\t" + issue + "\n")

    def test_failure_explanations_distinguish_inactive_from_unavailable_checks(self):
        cases = [({"state": "STATE_DISABLED"}, "inactive", "disabled"),
                 ({"state": "STATE_NO_IDMAP"}, "inactive", "mapping-missing"),
                 ({"mapping": False}, "inactive", "mapping-missing"),
                 ({"lookup_exit": 1}, "unknown", "check-unavailable"),
                 ({"dump_exit": 1}, "unknown", "check-unavailable")]
        for options, status, issue in cases:
            with self.subTest(options=options):
                result = self.run_checker("res/drawable-anydpi-v26/clean_icon.xml", "--tsv", **options)
                self.assertNotEqual(result.returncode, 0)
                self.assertEqual(result.stdout, "example.app\t"+status+"\t"+issue+"\n")


if __name__ == "__main__":
    unittest.main()
