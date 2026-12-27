"""Opt-in, operator-observed Linux GUI rehearsal with only fictional data."""

import argparse
from contextlib import closing
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile

IDENTIFIER = "dev.tverderesi.drivecatalog.prototype"
MEDIA = {"Paper Moon.mkv": b"fictional movie", "North Star S01E02.mp4": b"fictional episode"}


def make_profile(root, inherited):
    # Tauri resolves app_local_data_dir through XDG_DATA_HOME on Linux.
    paths = {
        "HOME": root / "home",
        "XDG_DATA_HOME": root / "data",
        "XDG_CONFIG_HOME": root / "config",
        "XDG_CACHE_HOME": root / "cache",
        "XDG_STATE_HOME": root / "state",
        "TMPDIR": root / "tmp",
    }
    for path in paths.values():
        path.mkdir(mode=0o700)
    env = {**inherited, **{name: str(path) for name, path in paths.items()}}
    if env.get("XAUTHORITY"):
        env["XAUTHORITY"] = str(Path(env["XAUTHORITY"]).expanduser().absolute())
    elif (authority := Path(inherited.get("HOME", "")) / ".Xauthority").is_file():
        env["XAUTHORITY"] = str(authority.absolute())
    # Keep the session connection (X11/Wayland) but not the usual user folders.
    env.pop("XDG_CONFIG_DIRS", None)
    env.pop("XDG_DATA_DIRS", None)
    env.pop("TAURI_CONFIG", None)
    return env, paths["XDG_DATA_HOME"] / IDENTIFIER / "fresh-catalog.sqlite3"


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def confirm(prompt):
    require(input(prompt + " Type yes to confirm: ").strip() == "yes", "UI step was not confirmed.")


def check_catalog(database, media):
    require(database.is_file() and database.resolve() == database,
            "The isolated catalog is missing or linked.")
    require(not any(os.path.lexists(str(database) + suffix)
                    for suffix in ("-wal", "-shm", "-journal")), "Unexpected SQLite sidecar.")
    with closing(sqlite3.connect(database.as_uri() + "?mode=ro&immutable=1", uri=True)) as conn:
        require(conn.execute("PRAGMA application_id").fetchone() == (0x44434154,),
                "Wrong SQLite application ID.")
        sources = conn.execute("SELECT root, label FROM source").fetchall()
        require(sources == [(str(media), media.name)], "Saved source is not the chosen fixture.")
        rows = conn.execute("SELECT relative_path, kind, size FROM video").fetchall()
    expected = {(name, "episode" if name.endswith(".mp4") else "video", len(data))
                for name, data in MEDIA.items()}
    require(set(rows) == expected, "Saved media do not match the two fixture files.")
    return database.read_bytes()


def rehearse(binary, root, inherited, observe=None):
    env, database = make_profile(root, inherited)
    # The native chooser can select this exact folder from its isolated Home.
    # Never confirm a partially typed path or select a parent directory.
    media = Path(env["HOME"]) / "Fictional Drive"
    media.mkdir()
    for name, data in MEDIA.items():
        (media / name).write_bytes(data)

    def launch(stage, instructions, prompt):
        print("\n" + instructions, flush=True)
        if observe is not None:
            observe(stage, binary, root, env, media)
        else:
            subprocess.run([str(binary)], cwd=root / "home", env=env, check=True, timeout=600)
            confirm(prompt)

    launch("cancel", "Check the empty start. Press Add Drive…, dismiss the native folder picker, "
           "check the empty state remains, then quit normally.",
           "Did the native picker open and cancel back to the empty catalog?")
    require(not os.path.lexists(database), "Opening or cancelling created a catalog.")

    launch("add", f"Choose only this fixture in Add Drive…: {media}\n"
           "Check the Saved 2 files message and browse both titles, then quit normally.",
           "Were both rows visible after using the native picker to add the fixture?")
    before = check_catalog(database, media)

    offline = root / "Disconnected Fixture"
    media.rename(offline)
    require(not os.path.lexists(media), "The original fixture path is still present.")
    launch("offline", "With the fixture offline, search for Paper Moon and then North Star. "
           "Check each matching saved row and its Fictional Drive label, then quit.",
           "Did both offline searches show their saved rows?")
    require(check_catalog(database, media) == before, "Offline browsing modified the catalog.")
    require(not os.path.lexists(media), "Offline browsing recreated the selected folder.")
    require({file.name for file in offline.iterdir()} == set(MEDIA), "Fixture entries changed.")
    for name, contents in MEDIA.items():
        file = offline / name
        require(file.is_file() and not file.is_symlink() and file.read_bytes() == contents,
                f"Fixture changed: {name}")
    print("Native picker and offline browsing observed; fixture and catalog bytes verified.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("binary", type=Path, help="Trusted, normal (not parity-capture) Linux build")
    args = parser.parse_args()
    binary = args.binary.resolve(strict=True)
    require(sys.platform == "linux", "This profile isolation is supported on Linux only.")
    require(os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY"),
            "A Linux desktop display is required.")
    require(sys.stdin.isatty(), "Run from an interactive terminal to confirm the GUI observations.")
    require(binary.is_file() and os.access(binary, os.X_OK), "Provide an executable Tauri binary.")
    with tempfile.TemporaryDirectory(prefix="drive-catalog-window-") as temporary:
        rehearse(binary, Path(temporary).resolve(), os.environ)


if __name__ == "__main__":
    try:
        main()
    except (OSError, EOFError, RuntimeError, sqlite3.Error, subprocess.SubprocessError) as error:
        sys.exit(f"Native window rehearsal stopped: {error}")
