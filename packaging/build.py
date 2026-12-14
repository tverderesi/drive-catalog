"""Build and smoke-test a standalone native application on the current OS."""
import argparse
import os
import platform
import plistlib
import re
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
APP_NAME = 'Drive Catalog'
NUMBER = r'(?:0|[1-9][0-9]*)'
IDENTIFIER = rf'(?:{NUMBER}|[0-9]*[A-Za-z-][0-9A-Za-z-]*)'
SEMVER = re.compile(
    rf'v?(?P<core>{NUMBER}\.{NUMBER}\.{NUMBER})'
    rf'(?:-{IDENTIFIER}(?:\.{IDENTIFIER})*)?(?:\+[0-9A-Za-z-]+(?:\.[0-9A-Za-z-]+)*)?',
)
BUILD_NUMBER = re.compile(rf'[1-9][0-9]*(?:\.{NUMBER}){{0,2}}')


def macos_metadata(version, build_number):
    match = SEMVER.fullmatch(version)
    if not match:
        raise ValueError('The package version must be a valid semantic version.')
    if not BUILD_NUMBER.fullmatch(build_number):
        raise ValueError('The macOS build number must contain one to three numeric components.')
    return {
        'CFBundleShortVersionString': match['core'],
        'CFBundleVersion': build_number,
        'DriveCatalogVersion': version.removeprefix('v'),
    }


def add_macos_metadata(spec, metadata):
    """Inject before PyInstaller builds and ad-hoc signs the app bundle."""
    marker = '\napp = BUNDLE(\n'
    if spec.count(marker) != 1:
        raise ValueError('Expected one PyInstaller app bundle in the generated spec.')
    first, end = spec.split(marker)
    bundle = end.rsplit('\n)', maxsplit=1)
    if len(bundle) != 2 or bundle[1].strip():
        raise ValueError('The generated PyInstaller app bundle must end the spec.')
    return first + marker + bundle[0] + f'\n    info_plist={metadata!r},\n)' + bundle[1]


def verify_macos_metadata(bundle, expected):
    with (bundle / 'Contents' / 'Info.plist').open('rb') as file:
        actual = plistlib.load(file)
    if any(actual.get(key) != value for key, value in expected.items()):
        raise RuntimeError('macOS bundle version metadata does not match the requested build.')


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--distpath", type=Path, default=ROOT / "dist", help="Output folder; use a separate folder when an existing app is running")
    parser.add_argument('--version', default=os.environ.get('DRIVE_CATALOG_BUILD_VERSION') or '0.0.0+local',
                        help='SemVer label for the macOS app (default: 0.0.0+local)')
    parser.add_argument('--build-number', default=os.environ.get('DRIVE_CATALOG_BUILD_NUMBER') or '1',
                        help='Numeric macOS build version (default: 1)')
    args = parser.parse_args()
    dist = args.distpath.resolve()
    assets = ROOT / 'app' / 'assets'
    if sys.platform == 'darwin':
        try:
            metadata = macos_metadata(args.version, args.build_number)
        except ValueError as error:
            parser.error(str(error))
        flags = ['--onedir', '--icon', str(assets / 'drive_catalog.icns'),
                 '--osx-bundle-identifier', 'com.tverderesi.drivecatalog']
    elif sys.platform == 'win32':
        flags = ['--onefile', '--icon', str(assets / 'drive_catalog.ico')]
    else:
        raise SystemExit('Build on macOS or Windows, not Linux.')
    spec_options = ['--windowed', '--name', APP_NAME,
                    '--copy-metadata', 'keyring',
                    '--add-data', f'{assets / "drive_catalog.png"}:app/assets',
                    '--add-data', f'{assets / "tmdb-logo.png"}:app/assets',
                    '--add-data', f'{assets / "library-icons.png"}:app/assets',
                    '--add-data', f'{assets / "lucide-LICENSE"}:app/assets',
                    *flags, str(ROOT / 'drive_catalog.py')]
    build = [sys.executable, '-m', 'PyInstaller', '--noconfirm', '--clean', '--distpath', str(dist)]
    if sys.platform == 'darwin':
        with TemporaryDirectory() as temporary:
            subprocess.run([sys.executable, '-m', 'PyInstaller.utils.cliutils.makespec',
                            '--specpath', temporary, *spec_options], cwd=ROOT, check=True)
            spec = Path(temporary) / f'{APP_NAME}.spec'
            spec.write_text(add_macos_metadata(spec.read_text(encoding='utf-8'), metadata), encoding='utf-8')
            subprocess.run([*build, str(spec)], cwd=ROOT, check=True)
        bundle = dist / f'{APP_NAME}.app'
        verify_macos_metadata(bundle, metadata)
        binary = bundle / 'Contents' / 'MacOS' / APP_NAME
        subprocess.run([str(binary), '--self-test'], check=True, timeout=90)
        subprocess.run([sys.executable, '-m', 'tests.mcp_bundle_smoke', str(binary), '--mcp'],
                       cwd=ROOT, check=True, timeout=100)
        archive = dist / f'Drive-Catalog-macOS-{platform.machine()}.zip'
        subprocess.run(['ditto', '-c', '-k', '--keepParent', str(bundle), str(archive)], check=True)
        print(archive)
    else:
        subprocess.run([*build, *spec_options], cwd=ROOT, check=True)
        binary = dist / f'{APP_NAME}.exe'
        subprocess.run([str(binary), '--self-test'], check=True, timeout=90)
        archive = dist / 'Drive-Catalog-Windows-x64.exe'
        binary.replace(archive)
        mcp_name = 'Drive-Catalog-MCP-Windows-x64'
        subprocess.run([sys.executable, '-m', 'PyInstaller', '--noconfirm', '--clean',
                        '--onefile', '--console', '--name', mcp_name, '--distpath', str(dist),
                        '--icon', str(assets / 'drive_catalog.ico'), str(ROOT / 'drive_catalog_mcp.py')],
                       cwd=ROOT, check=True)
        companion = dist / f'{mcp_name}.exe'
        subprocess.run([sys.executable, '-m', 'tests.mcp_bundle_smoke', str(companion)],
                       cwd=ROOT, check=True, timeout=100)
        print(archive)
        print(companion)


if __name__ == '__main__':
    main()
