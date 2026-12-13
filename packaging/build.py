"""Build and smoke-test a standalone native application on the current OS."""
import argparse
import platform
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
APP_NAME = 'Drive Catalog'


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--distpath", type=Path, default=ROOT / "dist", help="Output folder; use a separate folder when an existing app is running")
    args = parser.parse_args()
    dist = args.distpath.resolve()
    assets = ROOT / 'app' / 'assets'
    if sys.platform == 'darwin':
        flags = ['--onedir', '--icon', str(assets / 'drive_catalog.icns'),
                 '--osx-bundle-identifier', 'com.tverderesi.drivecatalog']
    elif sys.platform == 'win32':
        flags = ['--onefile', '--icon', str(assets / 'drive_catalog.ico')]
    else:
        raise SystemExit('Build on macOS or Windows, not Linux.')
    subprocess.run([sys.executable, '-m', 'PyInstaller', '--noconfirm', '--clean',
                    '--windowed', '--name', APP_NAME, '--distpath', str(dist),
                    '--copy-metadata', 'keyring',
                    '--add-data', f'{assets / "drive_catalog.png"}:app/assets',
                    '--add-data', f'{assets / "tmdb-logo.png"}:app/assets',
                    '--add-data', f'{assets / "library-icons.png"}:app/assets',
                    '--add-data', f'{assets / "lucide-LICENSE"}:app/assets',
                    *flags, str(ROOT / 'drive_catalog.py')], cwd=ROOT, check=True)
    if sys.platform == 'darwin':
        bundle = dist / f'{APP_NAME}.app'
        binary = bundle / 'Contents' / 'MacOS' / APP_NAME
        subprocess.run([str(binary), '--self-test'], check=True, timeout=90)
        subprocess.run([sys.executable, '-m', 'tests.mcp_bundle_smoke', str(binary), '--mcp'],
                       cwd=ROOT, check=True, timeout=100)
        archive = dist / f'Drive-Catalog-macOS-{platform.machine()}.zip'
        subprocess.run(['ditto', '-c', '-k', '--keepParent', str(bundle), str(archive)], check=True)
        print(archive)
    else:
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
