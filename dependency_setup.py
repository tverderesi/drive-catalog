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
        os.environ['PATH'] = os.pathsep.join(['/opt/homebrew/bin', '/usr/local/bin', os.environ.get('PATH', '')])


def missing_dependencies():
    configure_path()
    missing = []
    if not shutil.which('ffmpeg') or not shutil.which('ffprobe'):
        missing.append('FFmpeg')
    if importlib.util.find_spec('PIL') is None:
        missing.append('Pillow')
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
        else:
            problems.append('Install FFmpeg with your system package manager and add it to PATH.')
    if 'Pillow' in missing:
        report('Installing Pillow…')
        command = [sys.executable, '-m', 'pip', 'install']
        if sys.prefix == sys.base_prefix:
            command.append('--user')
        result = subprocess.run([*command, 'Pillow'], capture_output=True, text=True)
        if result.returncode:
            problems.append('Pillow: ' + (result.stderr or result.stdout)[-800:])
    if site.ENABLE_USER_SITE:
        site.addsitedir(site.getusersitepackages())
    importlib.invalidate_caches()
    return problems
