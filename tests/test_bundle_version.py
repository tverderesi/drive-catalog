"""Release metadata survives the macOS spec and bundle verification stages."""
import ast
from pathlib import Path
import plistlib
from runpy import run_path
from tempfile import TemporaryDirectory
import unittest

build = run_path(str(Path(__file__).resolve().parents[1] / 'packaging' / 'build.py'))
macos_metadata = build['macos_metadata']
add_macos_metadata = build['add_macos_metadata']
verify_macos_metadata = build['verify_macos_metadata']

SPEC = """# Fixture shaped like the pinned PyInstaller template.
coll = COLLECT(exe)
app = BUNDLE(
    coll,
    name='Drive Catalog.app',
    bundle_identifier='com.tverderesi.drivecatalog',
)
"""


class BundleVersionTests(unittest.TestCase):
    def test_release_version_and_build_number_are_separate(self):
        self.assertEqual(macos_metadata('v0.5.0-preview.1', '203.2'), {
            'CFBundleShortVersionString': '0.5.0',
            'CFBundleVersion': '203.2',
            'DriveCatalogVersion': '0.5.0-preview.1',
        })
        self.assertEqual(macos_metadata('2.0.1', '1')['CFBundleShortVersionString'], '2.0.1')

    def test_unversioned_local_build_is_distinguishable(self):
        self.assertEqual(macos_metadata('0.0.0+local', '1')['DriveCatalogVersion'], '0.0.0+local')

    def test_reject_invalid_semver_or_build(self):
        for version, number in [('0.5', '1'), ('v01.2.3', '1'), ('v1.2.3-01', '1'),
                                ('v1.2.3', '0'), ('v1.2.3', '1.02'), ('v1.2.3', '1.2.3.4')]:
            with self.subTest(version=version, number=number), self.assertRaises(ValueError):
                macos_metadata(version, number)

    def test_metadata_reaches_bundle_spec_without_replacing_arguments(self):
        tree = ast.parse(add_macos_metadata(SPEC, macos_metadata('v0.5.0-preview.1', '203.2')))
        keywords = {keyword.arg: ast.literal_eval(keyword.value) for keyword in tree.body[-1].value.keywords}
        self.assertEqual(keywords['bundle_identifier'], 'com.tverderesi.drivecatalog')
        self.assertEqual(keywords['info_plist']['CFBundleShortVersionString'], '0.5.0')
        with self.assertRaises(ValueError):
            add_macos_metadata('coll = COLLECT(exe)', {})

    def test_bundle_verifier_rejects_missing_wrong_and_non_string_versions(self):
        expected = macos_metadata('v0.5.0-preview.1', '203.2')
        with TemporaryDirectory() as root:
            bundle = Path(root)
            path = bundle / 'Contents' / 'Info.plist'
            path.parent.mkdir()
            path.write_bytes(plistlib.dumps(expected))
            verify_macos_metadata(bundle, expected)
            for broken in [{}, dict(expected, CFBundleShortVersionString='0.0.0'),
                           dict(expected, CFBundleVersion=203)]:
                with self.subTest(broken=broken), self.assertRaises(RuntimeError):
                    path.write_bytes(plistlib.dumps(broken))
                    verify_macos_metadata(bundle, expected)
