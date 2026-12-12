"""Check and optionally install media metadata dependencies."""
import importlib.util
import os
import shutil
import subprocess
import sys
import importlib
import site


def configure_path():
    if sys.platform == 'darwin':
        paths = ['/opt/homebrew/bin', '/usr/local/bin']
    elif sys.platform == 'win32':
        local = os.environ.get('LOCALAPPDATA', '')
        paths = [os.path.join(local, 'Microsoft', 'WinGet', 'Links'), os.path.join(local, 'Microsoft', 'WindowsApps')] if local else []
    else:
        paths = []
    current = os.environ.get('PATH', '').split(os.pathsep)
    os.environ['PATH'] = os.pathsep.join(dict.fromkeys(paths + current))


def missing_dependencies():
    configure_path()
    missing = []
    if not shutil.which('ffmpeg') or not shutil.which('ffprobe'):
        missing.append('FFmpeg')
    if importlib.util.find_spec('PIL') is None:
        missing.append('Pillow')
    trash_backend = 'Foundation' if sys.platform == 'darwin' else 'win32com' if sys.platform == 'win32' else None
    if importlib.util.find_spec('send2trash') is None or (trash_backend and importlib.util.find_spec(trash_backend) is None):
        missing.append('Send2Trash')
    return missing


def install_dependencies(report):
    missing = missing_dependencies()
    problems = []
    if 'FFmpeg' in missing:
        brew = shutil.which('brew')
        if sys.platform == 'darwin' and brew:
            report('Installing FFmpeg with Homebrew…')
            result = subprocess.run([brew, 'install', 'ffmpeg'], capture_output=True, text=True)
            if result.returncode:
                problems.append('FFmpeg: ' + (result.stderr or result.stdout)[-800:])
        elif sys.platform == 'win32' and shutil.which('winget'):
            report('Installing FFmpeg with Windows Package Manager…')
            result = subprocess.run(['winget', 'install', '--id', 'Gyan.FFmpeg', '--exact', '--disable-interactivity'], capture_output=True, text=True, errors='replace', creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
            if result.returncode:
                problems.append('Windows Package Manager could not install FFmpeg. Open Windows Terminal and run: winget install --id Gyan.FFmpeg')
        else:
            problems.append('Install FFmpeg with your system package manager and add it to PATH.')
    if 'Pillow' in missing and getattr(sys, 'frozen', False):
        problems.append('Pillow is included in the app bundle. Reinstall Drive Catalog if it is missing.')
    elif 'Pillow' in missing:
        report('Installing Pillow…')
        command = [sys.executable, '-m', 'pip', 'install']
        if sys.prefix == sys.base_prefix:
            command.append('--user')
        result = subprocess.run([*command, 'Pillow'], capture_output=True, text=True)
        if result.returncode:
            problems.append('Pillow: ' + (result.stderr or result.stdout)[-800:])
    if 'Send2Trash' in missing:
        if getattr(sys, 'frozen', False):
            problems.append('Trash support is included in the bundle. Reinstall Drive Catalog if it is missing.')
        else:
            report('Installing Trash support…')
            command = [sys.executable, '-m', 'pip', 'install']
            if sys.prefix == sys.base_prefix:
                command.append('--user')
            packages = ['Send2Trash']
            if sys.platform == 'darwin':
                packages.append('pyobjc-framework-Cocoa')
            elif sys.platform == 'win32':
                packages.append('pywin32')
            result = subprocess.run([*command, *packages], capture_output=True, text=True)
            if result.returncode:
                problems.append('Send2Trash: ' + (result.stderr or result.stdout)[-800:])
    if site.ENABLE_USER_SITE:
        site.addsitedir(site.getusersitepackages())
    importlib.invalidate_caches()
    return problems
