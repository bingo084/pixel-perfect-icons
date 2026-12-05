import os
from pathlib import Path
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]


class NumericLauncherCheckTests(unittest.TestCase):
    def run_check(self, activity_icon, application_icon, device="komodo", mode="check", version=42,
                  sdk=37, named_icon=None, named_owner="local.pixelperfecticons.example_app.launcher_aliases",
                  auto_mapping=None):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            module = folder / 'module'
            commands = folder / 'bin'
            cache = folder / 'cache'
            overlay = folder / 'overlay'
            apps = folder / 'apps/example'
            for path in (module, commands, cache, overlay, apps):
                path.mkdir(parents=True)
            script = (ROOT / 'module/numeric.sh').read_text()
            script = script.replace('/data/resource-cache', str(cache)).replace('/system_ext/overlay', str(overlay))
            script = script.replace('/data/app/', str(folder / 'apps') + '/')
            script = script.replace('STATEDIR=/data/adb/pixel-perfect-icons', f'STATEDIR={folder / "state"}')
            (module / 'numeric.sh').write_text(script)
            (module / 'numeric-icons.jar').touch()
            (module / 'numeric-targets.tsv').write_text(
                'example.app\t*\tlocal.pixelperfecticons.example_app\tdrawable/logo\t-\t-\t0x7f010004\t0x7f010004\n'
                if auto_mapping is not None else
                'example.app\t42\tlocal.pixelperfecticons.example_app\t0x7f080001\t0x7f080002\t12345678\t0x7f010005\t0x7f010004\n'
                'example.app\t41\tlocal.pixelperfecticons.example_app\t0x7f080010\t0x7f080002\tabcdef12\t0x7f010005\t0x7f010004\n')
            if named_icon:
                (module / 'maps.tsv').write_text(
                    "local.pixelperfecticons.example_app.launcher_aliases\tdrawable/alias_icon\n")
            (cache / 'system_ext@overlay@local.pixelperfecticons.example_app.apk@idmap').touch()
            (overlay / 'local.pixelperfecticons.example_app.apk').touch()
            (apps / 'base.apk').touch()
            bodies = {
                'id': 'echo 0',
                'getprop': f'case "$1" in ro.product.device) echo {device};; *) echo {sdk};; esac',
                'dumpsys': f'echo versionCode={version}',
                'pm': f'echo package:{apps}/base.apk',
                'cmd': f'''if [ "$1 $2" = 'overlay dump' ]; then
    if [ -n "{auto_mapping or ''}" ]; then
        echo "{auto_mapping or ''}"
        exit 0
    fi
    echo "{named_icon} -> 0x7f010004 (drawable/alias_icon -> drawable/clean_icon)"
    exit 0
fi
if [ "$1 $2" = 'overlay lookup' ]; then
cat <<'LOOKUP'
Resolution for 0x12010004
Best matching is from xxhdpi-v33 configuration of {named_owner}
res/drawable-xxhdpi-v33/clean_icon.xml
LOOKUP
exit 0
fi
cat <<'OUT'
ActivityInfo:
  labelRes=0x0 icon={activity_icon} banner=0x0
  ApplicationInfo:
    labelRes=0x0 icon={application_icon} banner=0x0
OUT''',
                'app_process': 'shift 3; printf "%s\\n" "$@" > "$NUMERIC_ARGS"',
            }
            for name, body in bodies.items():
                path = commands / name
                path.write_text('#!/bin/sh\n' + body + '\n')
                path.chmod(0o755)
            output = folder / 'helper-args'
            env = dict(os.environ, PATH=str(commands) + os.pathsep + os.environ['PATH'], NUMERIC_ARGS=str(output))
            result = subprocess.run(['sh', str(module / 'numeric.sh'), mode], capture_output=True, text=True, env=env)
            return result, output.read_text().splitlines() if output.exists() else []

    def test_inherited_application_icon_and_explicit_activity_icon_are_checked(self):
        for activity, application in [('0x0', '0x7f080002'), ('0x00000000', '0x7F080002'), ('0x7f080002', '0x7f080099')]:
            with self.subTest(activity=activity, application=application):
                result, args = self.run_check(activity, application)
                self.assertEqual(result.returncode, 0, result.stdout)
                self.assertEqual(args[0], 'check')
                self.assertEqual(args[2:4], ['0x7f080001', '0x7f080002'])
                self.assertEqual(args[-3:], ['12345678', '0x7f010005', '0x7f010004'])

    def test_an_uncovered_activity_icon_or_missing_icons_never_reaches_the_helper(self):
        for activity, application in [('0x7f080099', '0x7f080002'), ('0x0', '0x0')]:
            with self.subTest(activity=activity, application=application):
                result, args = self.run_check(activity, application)
                self.assertNotEqual(result.returncode, 0)
                self.assertIn('Launcher entry is not covered', result.stdout)
                self.assertEqual(args, [])

    def test_apk_and_launcher_checks_are_independent_of_device_model_and_sdk(self):
        for device, sdk in (("komodo", 37), ("pudding", 37), ("other", 36), ("other", 38)):
            for mode in ("apply", "check"):
                with self.subTest(device=device, mode=mode, sdk=sdk):
                    result, args = self.run_check("0x7f080002", "0x7f080002", device=device, mode=mode, sdk=sdk)
                    self.assertEqual(result.returncode, 0, result.stdout)
                    self.assertEqual(args[2:4], ["0x7f080001", "0x7f080002"])

    def test_uses_the_reviewed_row_for_the_installed_apk(self):
        result, args = self.run_check("0x7f080002", "0x7f080002", device="pudding", version=41)
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertEqual(args[2:4], ["0x7f080010", "0x7f080002"])
        self.assertEqual(args[-3:], ["abcdef12", "0x7f010005", "0x7f010004"])

    def test_automatic_mapping_uses_the_current_entry_and_system_mapping(self):
        for seed, name in (("0x7f080031", "drawable/logo"), ("0x7f0d0041", "mipmap/pdd")):
            with self.subTest(seed=seed):
                result, args = self.run_check("0x7f0d0041", "0x0", version=999,
                                              auto_mapping=f"{seed} -> 0x7f010004 ({name} -> drawable/clean_icon)")
                self.assertEqual(result.returncode, 0, result.stdout)
                self.assertEqual(args[2:4], [seed, "0x7f0d0041"])
                self.assertEqual(args[-3:], ["-", "0x7f010004", "0x7f010004"])

    def test_automatic_mapping_rejects_an_unrecognized_seed(self):
        result, args = self.run_check("0x7f0d0041", "0x0", version=999, mode="apply",
                                      auto_mapping="0x7f080031 -> 0x7f010004 (drawable/unrelated -> drawable/clean_icon)")
        self.assertEqual(result.returncode, 1, result.stdout)
        self.assertIn("Launcher mapping is not recognized", result.stdout)
        self.assertEqual(args, [])

    def test_named_launcher_entry_resolves_independently_of_numeric_variant(self):
        for version in (42, 43):
            with self.subTest(version=version):
                result, args = self.run_check("0x7f080003", "0x7f080002", version=version,
                                              named_icon="0x7f080003")
                self.assertEqual(result.returncode, 0, result.stdout)
                self.assertIn("Selected adaptive icon for named launcher entry", result.stdout)
                self.assertEqual(args, [])

    def test_named_launcher_entry_requires_correct_id_and_overlay_owner(self):
        for icon, owner in (("0x7f080004", "local.pixelperfecticons.example_app.launcher_aliases"),
                            ("0x7f080003", "example.app")):
            with self.subTest(icon=icon, owner=owner):
                result, args = self.run_check("0x7f080003", "0x7f080002", named_icon=icon, named_owner=owner)
                self.assertEqual(result.returncode, 1, result.stdout)
                self.assertEqual(args, [])

    def test_apply_still_checks_the_ordinary_icon_when_the_named_alias_is_active(self):
        result, args = self.run_check("0x7f080003", "0x7f080002", named_icon="0x7f080003", mode="apply")
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertEqual(args[0], "check")
        self.assertEqual(args[2:4], ["0x7f080001", "0x7f080002"])

    def test_unreviewed_version_and_alternative_launcher_are_never_patched(self):
        for version, activity_icon, message in (
            (43, "0x7f080002", "No reviewed numeric mapping"),
            (42, "0x7f080003", "Launcher entry is not covered"),
        ):
            with self.subTest(version=version, activity_icon=activity_icon):
                result, args = self.run_check(activity_icon, "0x7f080002", device="pudding",
                                              mode="apply", version=version)
                self.assertEqual(result.returncode, 1, result.stdout)
                self.assertIn(message, result.stdout)
                self.assertEqual(args, [])


if __name__ == '__main__':
    unittest.main()
