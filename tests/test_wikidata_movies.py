"""Synthetic Wikidata film identities and a real Tk review/save flow."""
from contextlib import closing
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import time
import tkinter as tk
from tkinter import ttk
import unittest
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit

from app.application.service import CatalogService
from app.infrastructure import online_metadata as online
from app.infrastructure.database import initialize, open_db
from app.infrastructure.wikidata_movies import WIKIDATA
from app.ui.online_lookup import open_lookup


def claim(value, rank="normal"):
    return {"rank": rank, "mainsnak": {"snaktype": "value", "datavalue": {"value": value}}}


def release(year, precision=11):
    return claim({"time": f"+{year}-01-02T00:00:00Z", "precision": precision})


FILM = {
    "id": "Q42", "labels": {"mul": {"value": "Fixture Film"}, "pt": {"value": "Filme de teste"}},
    "claims": {"P31": [claim({"id": "Q11424"})], "P577": [release(2025), release(2024)],
               "P57": [claim({"id": "Q100"}), claim({"id": "Q888"}, "deprecated")], "P136": [claim({"id": "Q101"})],
               "P18": [claim("copyrighted-poster.jpg")]},
}
OLD = {"id": "Q43", "labels": {"en": {"value": "Fixture Film"}},
       "claims": {"P31": [claim({"id": "Q24869"})], "P577": [release(1999, 9)]}}
TV = {"id": "Q44", "labels": {"en": {"value": "Fixture Film series"}},
      "claims": {"P31": [claim({"id": "Q5398426"}), claim({"id": "Q11424"})]}}
ENTITIES = {
    "Q42": FILM, "Q43": OLD, "Q44": TV,
    "Q100": {"id": "Q100", "labels": {"mul": {"value": "Fixture Director"}}},
    "Q101": {"id": "Q101", "labels": {"en": {"value": "Thriller"}, "pt": {"value": "Suspense"}}},
}


def json_fixture(url):
    parsed = urlsplit(url)
    assert parsed.hostname == "www.wikidata.org"
    params = parse_qs(parsed.query, keep_blank_values=True)
    if params["action"] == ["query"]:
        return {"query": {"search": [{"title": item} for item in ("Q44", "Q43", "Q42", "Q42", "not-item") ]}}
    assert params["action"] == ["wbgetentities"]
    return {"entities": {key: ENTITIES[key] for key in params["ids"][0].split("|") if key in ENTITIES}}


def children(widget):
    for child in widget.winfo_children():
        yield child
        yield from children(child)


class WikidataMovieTests(unittest.TestCase):
    def test_only_film_entities_rank_year_locally_and_refetch_exact_id(self):
        with patch.object(online, "_json", side_effect=json_fixture) as request, patch.object(online, "artwork_png") as art:
            matches = online.search(WIKIDATA, "Fixture Film", "Movies & videos", "2024", token="unrelated-token")
            self.assertEqual([(match.identifier, match.title, match.date) for match in matches],
                             [("Q42", "Fixture Film", "2024-01-02"), ("Q43", "Fixture Film", "1999")])
            fields, artwork = online.details(matches[0], "Movies & videos")
        self.assertEqual(fields, {"Metadata source": "Wikidata", "Title": "Fixture Film", "Date": "2024-01-02",
                                  "Director": "Fixture Director", "Genre": "Thriller",
                                  "Source URL": "https://www.wikidata.org/wiki/Q42"})
        self.assertIsNone(artwork)
        art.assert_not_called()
        self.assertTrue(all(len(event.args) == 1 for event in request.call_args_list))
        params = [parse_qs(urlsplit(event.args[0]).query) for event in request.call_args_list]
        self.assertEqual(params[0]["srsearch"], ['"Fixture Film" haswbstatement:P31=Q11424'])
        self.assertNotIn("2024", request.call_args_list[0].args[0])
        self.assertEqual([p["ids"][0] for p in params[1:]], ["Q44|Q43|Q42", "Q42", "Q100|Q101"])

    def test_stale_or_wrong_entities_fail_closed_and_old_providers_are_not_contacted(self):
        with patch.object(online, "_json") as mock:
            for provider in ("Apple Movies", "TMDB", "TVmaze"):
                with self.assertRaisesRegex(ValueError, "only movie"):
                    online.search(provider, "Fixture Film", "Movies & videos")
                with self.assertRaisesRegex(ValueError, "only movie"):
                    online.details(online.Match(provider, 42, "Fixture Film", "", ""), "Movies & videos")
            with self.assertRaisesRegex(ValueError, "local path"):
                online.search(WIKIDATA, "/secret-parent/video.mkv", "Movies & videos")
            mock.assert_not_called()
            mock.return_value = {"entities": {"Q42": {**FILM, "id": "Q43"}}}
            match = online.Match(WIKIDATA, "Q42", "Fixture Film", "", "", fields={"Language": "en"})
            with self.assertRaisesRegex(ValueError, "no longer lists"):
                online.details(match, "Movies & videos")
            mock.return_value = {"entities": {"Q42": {**TV, "id": "Q42"}}}
            with self.assertRaisesRegex(ValueError, "no longer lists"):
                online.details(match, "Movies & videos")

    def test_exact_qid_and_localized_alias_fallback_use_only_wikidata(self):
        with patch.object(online, "_json", side_effect=json_fixture) as req:
            match, = online.search(WIKIDATA, "q42", "Movies & videos", language="pt")
            self.assertEqual((match.identifier, match.title), ("Q42", "Filme de teste"))
            self.assertEqual(req.call_count, 1)
        with patch.object(online, "_json", side_effect=[
            {"query": {"search": []}}, {"search": [{"id": "Q43"}]}, {"entities": {"Q43": OLD}}
        ]) as req:
            match, = online.search(WIKIDATA, "Alternate title", "Movies & videos", language="pt")
            self.assertEqual(match.identifier, "Q43")
            alias = parse_qs(urlsplit(req.call_args_list[1].args[0]).query)
            self.assertEqual((alias["language"], alias["type"]), (["pt"], ["item"]))

    def test_catalog_dialog_needs_explicit_preview_and_keeps_existing_art_and_notes(self):
        try:
            root = tk.Tk()
        except tk.TclError:
            self.skipTest("Wikidata popup fixture needs a Tk display")
        self.addCleanup(root.destroy)

        def until(condition):
            deadline = time.monotonic() + 3
            while not condition() and time.monotonic() < deadline:
                root.update()
                time.sleep(.01)
            self.assertTrue(condition())

        with TemporaryDirectory() as temp:
            path = Path(temp) / "fixture.sqlite3"
            initialize(path)
            with closing(open_db(path)) as db, db:
                db.execute("INSERT INTO drives VALUES ('Fixture', '/unmounted', 'test')")
                db.execute("INSERT INTO files VALUES ('Fixture', 'Fixture Film.mkv', 0, 'fixture', 0, '')")
                db.execute("INSERT INTO file_details VALUES ('Fixture', 'Fixture Film.mkv', ?, X'4142')",
                           (json.dumps({"Notes": "ours"}),))
            service = CatalogService(path)
            dialog = open_lookup(root, service, "Movies & videos", "Fixture Film.mkv", {},
                                 lambda tags, art: service.save_online_metadata("Fixture", "Fixture Film.mkv", tags, art),
                                 lambda: self.fail("Wikidata read a token"), lambda _: self.fail("Wikidata wrote a token"),
                                 saved_credentials=lambda: self.fail("Wikidata accessed the vault"))
            root.update()
            widgets = list(children(dialog))
            buttons = {item["text"]: item for item in widgets if isinstance(item, ttk.Button)}
            results = next(item for item in widgets if isinstance(item, ttk.Treeview))
            chooser = next(item for item in widgets if isinstance(item, ttk.Combobox))
            self.assertEqual(chooser.cget("values"), ("Wikidata",))
            with patch.object(online, "_json", side_effect=json_fixture), patch(
                "app.ui.online_lookup.messagebox.askyesno", return_value=True
            ):
                buttons["Search online"].invoke()
                until(lambda: bool(results.get_children()))
                self.assertFalse(results.selection())
                self.assertTrue(buttons["Save to catalog"].instate(["disabled"]))
                results.selection_set(results.get_children()[1])
                until(lambda: not buttons["Preview match"].instate(["disabled"]))
                buttons["Preview match"].invoke()
                until(lambda: not buttons["Save to catalog"].instate(["disabled"]))
                with closing(open_db(path)) as db:
                    self.assertEqual(json.loads(db.execute("SELECT fields FROM file_details").fetchone()[0]), {"Notes": "ours"})
                buttons["Save to catalog"].invoke()
            with closing(open_db(path)) as db:
                row = db.execute("SELECT fields, artwork FROM file_details").fetchone()
                self.assertEqual(json.loads(row["fields"])["Director"], "Fixture Director")
                self.assertEqual(json.loads(row["fields"])["Notes"], "ours")
                self.assertEqual(row["artwork"], b"AB")
