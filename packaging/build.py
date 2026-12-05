"""Build and smoke-test a standalone native application on the current OS."""
import platform
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
APP_NAME = 'Drive Catalog'


def main():
    assets = ROOT / 'app' / 'assets'
    if sys.platform == 'darwin':
        flags = ['--onedir', '--icon', str(assets / 'drive_catalog.icns'),
                 '--osx-bundle-identifier', 'com.tverderesi.drivecatalog']
    elif sys.platform == 'win32':
        flags = ['--onefile', '--icon', str(assets / 'drive_catalog.ico')]
    else:
        raise SystemExit('Build on macOS or Windows, not Linux.')
    subprocess.run([sys.executable, '-m', 'PyInstaller', '--noconfirm', '--clean',
                    '--windowed', '--name', APP_NAME,
                    '--add-data', f'{assets / "drive_catalog.png"}:app/assets',
                    *flags, str(ROOT / 'drive_catalog.py')], cwd=ROOT, check=True)
    dist = ROOT / 'dist'
    if sys.platform == 'darwin':
        bundle = dist / f'{APP_NAME}.app'
        binary = bundle / 'Contents' / 'MacOS' / APP_NAME
        subprocess.run([str(binary), '--self-test'], check=True, timeout=90)
        archive = dist / f'Drive-Catalog-macOS-{platform.machine()}.zip'
        subprocess.run(['ditto', '-c', '-k', '--keepParent', str(bundle), str(archive)], check=True)
        print(archive)
    else:
        binary = dist / f'{APP_NAME}.exe'
        subprocess.run([str(binary), '--self-test'], check=True, timeout=90)
        archive = dist / 'Drive-Catalog-Windows-x64.exe'
        binary.replace(archive)
        print(archive)


if __name__ == '__main__':
    main()
