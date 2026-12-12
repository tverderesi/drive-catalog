"""Regression checks for gallery sort and bounded offline artwork reads."""
from contextlib import closing
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from app.application.service import CatalogService
from app.infrastructure.database import initialize, open_db
from app.infrastructure.repository import CatalogRepository
from app.domain.cover_library import Cover, EPISODE_SORT, ShowGroup, collect_shows, episode_title, movie_caption, ordered_covers, release_year
from app.ui.cover_grid import ARTWORK_BATCH_SIZE, render_cover


class CoverGridTests(unittest.TestCase):
    def test_sort_uses_metadata_title_and_numeric_size_before_paging(self):
        covers = [Cover(str(i), "Archive" if i % 2 else "Travel",
                        f"{i}.mkv", f"Film {i:03}", i) for i in range(ARTWORK_BATCH_SIZE + 1)]
        self.assertEqual(ordered_covers(covers, "Title", False), covers)
        by_size = ordered_covers(covers, "File size", True)
        self.assertEqual(by_size[0].size, ARTWORK_BATCH_SIZE)
        self.assertEqual(by_size[ARTWORK_BATCH_SIZE].size, 0)
        self.assertEqual(ordered_covers(covers, "Drive", False)[0].drive, "Archive")
        self.assertEqual(ordered_covers(covers, "Drive", True)[0].drive, "Travel")
        self.assertEqual(covers[0].path, "0.mkv")

    def test_movie_caption_keeps_year_visible_and_only_uses_a_known_date(self):
        self.assertEqual(release_year("2024-01-01"), "2024")
        self.assertEqual(release_year("Y2K"), "")
        self.assertEqual(movie_caption("Y2K", "2024"), "Y2K (2024)")
        self.assertEqual(movie_caption("A long movie title with several words", "2024", 20)[-7:], " (2024)")
        self.assertEqual(movie_caption("Y2K (2024)", "2024"), "Y2K (2024)")

    def test_episode_display_name_omits_filename_release_tail_but_keeps_saved_title(self):
        path = "Show.S03E02.Alzado.1080p.10bit.AMZN.WEB-DL.DDP5.1.HEVC.mkv"
        self.assertEqual(episode_title(path, path[:-4], "2"), "Alzado")
        self.assertEqual(episode_title(path, "Saved title", "2"), "Saved title")
        short = "Show.S03E02.HEVC.mkv"
        self.assertEqual(episode_title(short, short[:-4], "2"), "Episode 2")
        parenthetic = "Show.S01E02.Pilot (1080p x265 10bit).mkv"
        self.assertEqual(episode_title(parenthetic, parenthetic[:-4], "2"), "Pilot")
        self.assertEqual(episode_title(parenthetic, "Pilot (1080p", "2"), "Pilot")

    def test_tv_grouping_uses_show_metadata_and_keeps_every_copy(self):
        items = [
            Cover("1", "One", "a.mkv", "Older", 25, "TV shows", "  A   Show  ", "1", "02"),
            Cover("2", "Two", "b.mkv", "Older HD", 90, "TV shows", "a show", "01", "2", True),
            Cover("3", "Two", "c.mkv", "Later", 45, "TV shows", "A Show", "1", "10"),
            Cover("4", "Two", "d.mkv", "Untitled", 12, "TV shows"),
            Cover("5", "One", "e.mkv", "Movie", 22, "Movies & videos", "A Show"),
            Cover("6", "One", "f.mkv", "Unknown episode", 15, "TV shows", "A Show"),
            Cover("7", "One", "g.mkv", "Other TV", 18, "TV shows", "A Show (2026)"),
        ]
        singles = collect_shows(items)
        self.assertEqual([cover.item for cover in singles if isinstance(cover, Cover)], ["4", "5"])
        show, reboot = [cover for cover in singles if isinstance(cover, ShowGroup)]
        self.assertEqual((show.title, show.episode_count, len(show.episodes)), ("A Show", 3, 4))
        self.assertEqual(reboot.title, "A Show (2026)")
        self.assertEqual(show.artwork.item, "2")
        self.assertEqual(show.drives, ["One", "Two"])
        self.assertEqual([cover.item for cover in ordered_covers(show.episodes, EPISODE_SORT, False)],
                         ["1", "2", "3", "6"])
        self.assertIs(ordered_covers(singles, "File size", True)[0], show)

    def test_season_count_counts_distinct_regular_seasons_in_the_catalog(self):
        episodes = tuple(Cover(str(i), "Alternate" if i % 2 else "Archive", f"{i}.mkv",
                               f"Episode {i}", 1, "TV shows", "Show", season, "1")
                         for i, season in enumerate(("1", "01", "3", "0", "", "unknown")))
        self.assertEqual(ShowGroup("show", "Show", episodes).season_count, 2)
        self.assertEqual(ShowGroup("show", "Show", episodes[-3:]).season_count, 0)

    def test_artwork_batch_matches_both_drive_and_path_and_refuses_oversized_input(self):
        with TemporaryDirectory() as directory:
            database = Path(directory) / 'fixture.sqlite3'
            initialize(database)
            with closing(open_db(database)) as db, db:
                db.executemany('INSERT INTO drives VALUES(?,?,?)',
                               [('A', '/unplugged/a', 'fixture'), ('B', '/unplugged/b', 'fixture')])
                for label, path, art in [('A', 'film.mkv', b'art-a'), ('B', 'film.mkv', b'art-b'),
                                         ('B', 'other.mkv', b'x' * 1048577), ('A', 'blank.mkv', None)]:
                    db.execute('INSERT INTO files VALUES(?,?,?,?,?,?)', (label, path, 1, path, 0, ''))
                    db.execute('INSERT INTO file_details VALUES(?,?,?,?)', (label, path, '{}', art))
            art = CatalogRepository(database).cover_artwork
            self.assertEqual(art([('B', 'film.mkv'), ('B', 'other.mkv'), ('A', 'blank.mkv')]),
                             {('B', 'film.mkv'): b'art-b'})
            self.assertEqual(art([]), {})
            with self.assertRaises(ValueError):
                art([('A', 'film.mkv')] * (ARTWORK_BATCH_SIZE + 1))

    def test_explicit_picture_scan_caches_a_small_upright_preview(self):
        try:
            from PIL import Image
        except ImportError:
            self.skipTest("Pillow is optional in source installs")
        with TemporaryDirectory() as directory:
            root = Path(directory) / 'photos'
            root.mkdir()
            image = Image.new("RGB", (480, 240), "#41526f")
            exif = image.getexif()
            exif[274] = 6
            picture = root / 'photo.jpg'
            image.save(picture, exif=exif)
            original = picture.read_bytes()
            database = Path(directory) / 'catalog.sqlite3'
            initialize(database)
            repo = CatalogRepository(database)
            CatalogService(database, repo).scan_drive('Photos', root, lambda *_: None)
            picture.unlink()  # Grid artwork must still load with the source disconnected.
            art = repo.cover_artwork([('Photos', 'photo.jpg')])
            with Image.open(BytesIO(art[('Photos', 'photo.jpg')])) as preview:
                self.assertEqual(preview.size, (56, 112))
                self.assertFalse(preview.getexif())
            self.assertNotEqual(art[('Photos', 'photo.jpg')], original)

    def test_invalid_artwork_rejected_without_a_tk_decoder(self):
        oversize_png = bytes.fromhex("89504e470d0a1a0a0000000d494844520000100000000020")
        self.assertIsNone(render_cover(None, b'not an image'))
        self.assertIsNone(render_cover(None, oversize_png))
