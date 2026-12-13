from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory
import json
import tkinter as tk
from tkinter import ttk
from unittest.mock import patch
import time
import unittest
from urllib.parse import parse_qs, urlsplit

from app.application.service import CatalogService
from app.infrastructure import online_metadata
from app.infrastructure.apple_movies import APPLE_MOVIES
from app.infrastructure.database import initialize, open_db
from app.ui.online_lookup import open_lookup


MOVIE = {
    "kind": "feature-movie", "trackId": 42, "trackName": "Fixture Film",
    "releaseDate": "2022-01-10T00:00:00Z", "primaryGenreName": "Thriller",
    "trackViewUrl": "https://itunes.apple.com/br/movie/fixture/id42",
    "artworkUrl100": "https://is1-ssl.mzstatic.com/fixture.jpg",
    "previewUrl": "https://itunes.apple.com/promo.mp4", "longDescription": "Promotional text",
}


def nodes(widget):
    for child in widget.winfo_children():
        yield child
        yield from nodes(child)


class AppleMovieTests(unittest.TestCase):
    def test_no_key_search_relies_on_the_selected_storefront_and_factual_fields(self):
        with patch.object(online_metadata, "_json", side_effect=[
            {"results": [MOVIE, {**MOVIE, "trackId": 43, "releaseDate": "2020-05-18"}, {"kind": "tv-episode"}]},
            {"results": [MOVIE]},
        ]) as request, patch.object(online_metadata, "artwork_png") as artwork:
            matches = online_metadata.search(APPLE_MOVIES, "Fixture Film", "Movies & videos", "2022",
                                             token="unrelated-tmdb-secret", storefront="br")
            self.assertEqual([match.identifier for match in matches], [42])
            fields, picture = online_metadata.details(matches[0], "Movies & videos")
        self.assertIsNone(picture)
        artwork.assert_not_called()
        self.assertEqual(fields, {
            "Metadata source": APPLE_MOVIES, "Title": "Fixture Film",
            "Date": "2022-01-10", "Genre": "Thriller", "Source URL": MOVIE["trackViewUrl"],
        })
        search, lookup = [call.args for call in request.call_args_list]
        self.assertEqual(len(search), 1)
        self.assertEqual(len(lookup), 1)
        params = parse_qs(urlsplit(search[0]).query)
        self.assertEqual(params["country"], ["BR"])
        self.assertEqual(params["term"], ["Fixture Film"])
        self.assertEqual(params["media"], ["movie"])
        self.assertEqual(parse_qs(urlsplit(lookup[0]).query)["id"], ["42"])

    def test_year_mismatch_keeps_only_film_candidates_without_an_extra_request(self):
        with patch.object(online_metadata, "_json", return_value={
            "results": [MOVIE, {**MOVIE, "trackId": 43, "releaseDate": None},
                        {**MOVIE, "trackId": 44, "kind": "tv-episode"}, MOVIE],
        }) as request:
            matches = online_metadata.search(APPLE_MOVIES, "Fixture Film", "Movies & videos", "1999", storefront="BR")
        self.assertEqual([(match.identifier, match.date) for match in matches], [(42, "2022-01-10"), (43, "")])
        self.assertEqual(request.call_count, 1)

    def test_real_dialog_requires_explicit_selection_on_apple_year_mismatch(self):
        try:
            root = tk.Tk()
        except tk.TclError:
            self.skipTest("Apple movie popup fixture needs a Tk display")
        self.addCleanup(root.destroy)
        reviewed = []
        service = CatalogService(None)
        dialog = open_lookup(root, service, "Movies & videos", "Fixture Film.mkv", {"Date": "1999-01-01"},
                             lambda tags, art: reviewed.append((tags, art)), lambda: "", lambda _: None)
        root.update()
        widgets = list(nodes(dialog))
        buttons = {w["text"]: w for w in widgets if isinstance(w, ttk.Button)}
        results = next(w for w in widgets if isinstance(w, ttk.Treeview))

        def until(condition):
            deadline = time.monotonic() + 2
            while not condition() and time.monotonic() < deadline:
                root.update()
                time.sleep(.01)
            self.assertTrue(condition())

        with patch.object(online_metadata, "_json", return_value={"results": [MOVIE]}) as request:
            buttons["Search online"].invoke()
            until(lambda: bool(results.get_children()))
            self.assertEqual(request.call_count, 1)
            self.assertFalse(results.selection())
            self.assertTrue(buttons["Preview match"].instate(["disabled"]))
            self.assertTrue(buttons["Save to catalog"].instate(["disabled"]))
            self.assertTrue(any("No Apple release matched 1999" in str(w.cget("text"))
                                for w in widgets if isinstance(w, ttk.Label)))
            results.selection_set(results.get_children()[0])
            until(lambda: not buttons["Preview match"].instate(["disabled"]))
            buttons["Preview match"].invoke()
            until(lambda: not buttons["Save to catalog"].instate(["disabled"]))
            self.assertEqual(reviewed, [])
            self.assertEqual(parse_qs(urlsplit(request.call_args.args[0]).query)["id"], ["42"])
            with patch("app.ui.online_lookup.messagebox.askyesno", return_value=True):
                buttons["Save to catalog"].invoke()
        self.assertEqual(reviewed[0][0]["Title"], "Fixture Film")
        self.assertEqual(reviewed[0][0]["Date"], "2022-01-10")
        self.assertIsNone(reviewed[0][1])

    def test_rejects_wrong_lookup_id_unsafe_links_and_invalid_store(self):
        with patch.object(online_metadata, "_json", return_value={"results": [MOVIE]}) as request:
            with self.assertRaises(ValueError):
                online_metadata.search(APPLE_MOVIES, "Fixture Film", "Movies & videos", storefront="bad")
            request.assert_not_called()
        row = {**MOVIE, "trackViewUrl": "https://itunes.apple.com@evil.invalid/"}
        with patch.object(online_metadata, "_json", side_effect=[
            {"results": [row]}, {"results": [{**row, "trackId": 43}]}
        ]):
            result = online_metadata.search(APPLE_MOVIES, "Fixture Film", "Movies & videos")[0]
            self.assertNotIn("Source URL", result.fields)
            with self.assertRaisesRegex(ValueError, "no longer lists"):
                online_metadata.details(result, "Movies & videos")

    def test_pasted_iTunes_reference_uses_only_validated_id_and_store_country(self):
        with patch.object(online_metadata, "_json", return_value={"results": [MOVIE]}) as request:
            result, = online_metadata.search(APPLE_MOVIES,
                "https://itunes.apple.com/br/movie/fixture/id42?ignored=personal", "Movies & videos", storefront="US")
            call = request.call_args.args[0]
            url = urlsplit(call)
            self.assertEqual(url.hostname, "itunes.apple.com")
            self.assertEqual(url.path, "/lookup")
            self.assertEqual(parse_qs(url.query)["country"], ["BR"])
            self.assertEqual(parse_qs(url.query)["id"], ["42"])
            self.assertNotIn("personal", call)
            self.assertEqual(result.identifier, 42)
            with self.assertRaises(ValueError):
                online_metadata.search(APPLE_MOVIES, "https://elsewhere.invalid/us/movie/id42", "Movies & videos")
            self.assertEqual(request.call_count, 1)

    def test_mcp_lookup_is_disabled_by_default_and_never_reads_the_catalog(self):
        from app.mcp_catalog import RequestError, Server

        offline = Server(None)
        online = Server(None, enable_itunes_lookup=True)
        offline.phase = online.phase = "ready"
        self.assertNotIn("lookup_itunes_movie", [t["name"] for t in offline.dispatch("tools/list", {})["tools"]])
        self.assertIn("lookup_itunes_movie", [t["name"] for t in online.dispatch("tools/list", {})["tools"]])
        call = {"name": "lookup_itunes_movie", "arguments": {"id": 42, "country": "BR"}}
        with patch.object(online_metadata, "_json", return_value={"results": [MOVIE]}) as request:
            with self.assertRaises(RequestError):
                offline.dispatch("tools/call", call)
            with self.assertRaises(RequestError):
                online.dispatch("tools/call", {"name": "lookup_itunes_movie", "arguments": {"id": 42, "file": "secret"}})
            request.assert_not_called()
            response = online.dispatch("tools/call", call)
            self.assertEqual(response["structuredContent"]["metadata"]["Title"], "Fixture Film")
            self.assertEqual(request.call_count, 1)

    def test_real_dialog_defaults_to_apple_and_saves_reviewed_tags_without_touching_art(self):
        try:
            root = tk.Tk()
        except tk.TclError:
            self.skipTest("Apple movie popup fixture needs a Tk display")
        self.addCleanup(root.destroy)
        with TemporaryDirectory() as temp:
            path = Path(temp) / "fixture.sqlite3"
            initialize(path)
            with closing(open_db(path)) as db, db:
                db.execute("INSERT INTO drives VALUES ('Fixture', '/unmounted', 'test')")
                db.execute("INSERT INTO files VALUES ('Fixture', 'Fixture Film.mkv', 0, 'fixture', 0, '')")
                db.execute("INSERT INTO file_details VALUES ('Fixture', 'Fixture Film.mkv', '{}', X'4142')")
            service = CatalogService(path)
            ask = []
            def save(tags, art):
                service.save_online_metadata("Fixture", "Fixture Film.mkv", tags, art)
            dialog = open_lookup(root, service, "Movies & videos", "Fixture Film.mkv", {}, save,
                                 lambda: "", lambda _: self.fail("Apple lookup touched TMDB"),
                                 saved_credentials=lambda: self.fail("Apple lookup read the vault"))
            root.update()
            provider = next(w for w in nodes(dialog) if isinstance(w, ttk.Combobox))
            self.assertEqual(provider.get(), APPLE_MOVIES)
            buttons = {w["text"]: w for w in nodes(dialog) if isinstance(w, ttk.Button)}
            def until(condition):
                deadline = time.monotonic() + 2
                while not condition() and time.monotonic() < deadline:
                    root.update()
                    time.sleep(.01)
                self.assertTrue(condition())
            with patch.object(online_metadata, "_json", return_value={"results": [MOVIE]}) as request:
                buttons["Search online"].invoke()
                until(lambda: not buttons["Preview match"].instate(["disabled"]))
                self.assertEqual(request.call_count, 1)
                buttons["Preview match"].invoke()
                until(lambda: not buttons["Save to catalog"].instate(["disabled"]))
                with closing(open_db(path)) as db:
                    self.assertEqual(db.execute("SELECT fields FROM file_details").fetchone()[0], "{}")
                with patch("app.ui.online_lookup.messagebox.askyesno", side_effect=lambda *args, **_: ask.append(args) or True):
                    buttons["Save to catalog"].invoke()
                self.assertNotIn("poster", ask[0][1])
            with closing(open_db(path)) as db:
                row = db.execute("SELECT fields, artwork FROM file_details").fetchone()
                self.assertEqual(json.loads(row["fields"])["Title"], "Fixture Film")
                self.assertEqual(row["artwork"], b"AB")
