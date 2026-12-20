"""Exercise fresh scanning and offline search in separate native CLI processes."""
import json
import sqlite3
import subprocess
import sys
import tempfile
from pathlib import Path


def verify(binary: Path) -> None:
    with tempfile.TemporaryDirectory(prefix="drive-catalog-fresh-") as tmp:
        base = Path(tmp)
        db = base / "inventory.sqlite3"
        movie_root = base / "fake-movie-drive"
        tv_root = base / "fake-episode-drive"
        movie_root.mkdir()
        tv_root.mkdir()
        movie = movie_root / "Paper.Moon.mp4"
        episode = tv_root / "Fictional.Show.S01E02.mkv"
        movie.write_bytes(b"fictional movie bytes")
        episode.write_bytes(b"fictional episode bytes")
        (tv_root / "ignored.flac").write_bytes(b"not a video")
        if sys.platform != "win32":
            (tv_root / "skip.mp4").symlink_to(movie)
            (tv_root / "skip-dir").symlink_to(movie_root, target_is_directory=True)

        def run(*args: object, failed: str | None = None):
            command = subprocess.run([str(binary), *(str(arg) for arg in args)],
                                     capture_output=True, text=True, timeout=30)
            if failed:
                assert (command.returncode, command.stderr.strip()) == (2, f"Fresh catalog request failed: {failed}"), command
                assert not command.stdout
                return None
            assert command.returncode == 0, command
            return json.loads(command.stdout)

        scan = "--scan-fresh-catalog"
        search = "--search-fresh-catalog"
        run(scan, db, base / "absent", "Missing", failed="scan_failed")
        assert not db.exists()
        inside = movie_root / "must-not-create.sqlite3"
        run(scan, inside, movie_root, "Refuse", failed="invalid_input")
        assert not inside.exists()
        other = base / "unrelated.sqlite3"
        with sqlite3.connect(other) as conn:
            conn.execute("create table unrelated (id integer)")
        before = other.read_bytes()
        run(scan, other, movie_root, "Refuse", failed="wrong_catalog")
        assert other.read_bytes() == before

        first = run(scan, db, movie_root, "Movie-only")
        second = run(scan, db, tv_root, "Episode-only")
        assert first["files"] == second["files"] == 1
        assert first["sourceId"] != second["sourceId"]
        saved = db.read_bytes()
        run(scan, db, tv_root, "Different label", failed="source_exists")
        assert db.read_bytes() == saved
        assert movie.read_bytes() == b"fictional movie bytes"
        assert episode.read_bytes() == b"fictional episode bytes"
        movie_root.rename(base / "offline-movies")
        tv_root.rename(base / "offline-tv")

        movie_rows = run(search, db, "paper moon", 0, 3)
        assert movie_rows == {"rows": [{
            "sourceId": first["sourceId"], "drive": "Movie-only",
            "relativePath": movie.name, "title": "Paper Moon", "kind": "video",
            "sizeBytes": len(b"fictional movie bytes"),
        }], "hasMore": False}
        by_drive = run(search, db, "episode-only", 0, 3)
        assert by_drive == run(search, db, "fictional show", 0, 3)
        assert by_drive == {"rows": [{
            "sourceId": second["sourceId"], "drive": "Episode-only",
            "relativePath": episode.name, "title": "Fictional Show", "kind": "episode",
            "sizeBytes": len(b"fictional episode bytes"),
        }], "hasMore": False}
        assert run(search, db, "", 0, 1) == {"rows": movie_rows["rows"], "hasMore": True}
        assert run(search, db, "", 1, 1) == by_drive
        assert run(search, db, "%", 0, 5) == {"rows": [], "hasMore": False}
        run(search, db, "", 0, 101, failed="invalid_input")
        assert db.read_bytes() == saved
        print("Fresh catalog: separate processes found saved movie and episode-only drive after roots went offline; source and search bytes unchanged.")


if __name__ == "__main__":
    verify(Path(sys.argv[1]).resolve(strict=True))
