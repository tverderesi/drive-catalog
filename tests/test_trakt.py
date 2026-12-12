"""Mocked Trakt contract tests. No real credentials, HTTP, or catalog data."""

import json
import unittest
from unittest.mock import patch
from urllib.error import HTTPError, URLError
from urllib.parse import parse_qs, urlsplit

from app.domain.trakt_watch import WatchedEpisode, WatchedMovie, WatchedShow, WatchedSnapshot
from app.infrastructure import trakt


def movie(identity, title="Example", year=2001):
    return {"movie": {"title": title, "year": year, "ids": {"trakt": identity}}}


def show(identity, seasons):
    return {"show": {"title": "Example Show", "year": 2024, "ids": {"trakt": identity}},
            "seasons": seasons}


def season(number, *episodes):
    return {"number": number, "episodes": [{"number": number, "plays": plays} for number, plays in episodes]}


class Fixture:
    def __init__(self, pages):
        self.pages = pages
        self.calls = []

    def __call__(self, request, *, timeout, max_bytes):
        url = urlsplit(request.full_url)
        params = parse_qs(url.query)
        key = (url.path.rsplit("/", 1)[-1], int(params["page"][0]))
        self.calls.append((key, request, timeout, max_bytes))
        body = self.pages[key]
        if isinstance(body, Exception):
            raise body
        return body if isinstance(body, bytes) else json.dumps(body).encode()


class TraktWatchTests(unittest.TestCase):
    def test_explicit_bounded_paginated_get_and_tv_progress(self):
        fetch = Fixture({
            ("movies", 1): [movie(12)], ("movies", 2): [movie(14, "Second", None)], ("movies", 3): [],
            ("shows", 1): [show(12, [season(2, (8, 1), (9, 0), (2, 2), (2, 1)), season(0, (1, 1))])],
            ("shows", 2): [],
        })
        result = trakt.read_watched("fixture-app", "fixture-token", fetch=fetch)
        self.assertEqual(result, WatchedSnapshot(
            (WatchedMovie(12, "Example", 2001), WatchedMovie(14, "Second", None)),
            (WatchedShow(12, "Example Show", 2024,
                         (WatchedEpisode(0, 1), WatchedEpisode(2, 2), WatchedEpisode(2, 8))),),
        ))
        for (kind, page), request, timeout, max_bytes in fetch.calls:
            url = urlsplit(request.full_url)
            self.assertEqual((url.scheme, url.netloc, url.path), ("https", "api.trakt.tv", f"/sync/watched/{kind}"))
            expected = {"page": [str(page)], "limit": ["100"]}
            if kind == "shows":
                expected["extended"] = ["progress"]
            self.assertEqual(parse_qs(url.query), expected)
            self.assertEqual(request.get_method(), "GET")
            self.assertIsNone(request.data)
            self.assertEqual(request.get_header("Trakt-api-key"), "fixture-app")
            self.assertEqual(request.get_header("Trakt-api-version"), "2")
            self.assertEqual(request.get_header("Authorization"), "Bearer fixture-token")
            self.assertNotIn("fixture", request.full_url)
            self.assertGreater(timeout, 0)
            self.assertGreater(max_bytes, 0)

    def test_later_failure_does_not_return_a_partial_snapshot(self):
        fetch = Fixture({("movies", 1): [movie(2)], ("movies", 2): [],
                         ("shows", 1): [{"show": {"title": "No progress", "ids": {"trakt": 1}}}]})
        with self.assertRaises(trakt.TraktError):
            trakt.read_watched("fixture-app", "fixture-token", fetch=fetch)
        self.assertEqual(len(fetch.calls), 3)

    def test_bad_credentials_do_not_start_a_read(self):
        fetch = Fixture({})
        for token in ("", " '${ENV_VALUE}'", "two words", "x\r\nInjected: header"):
            with self.subTest(token=token), self.assertRaises(trakt.TraktAuthError):
                trakt.read_watched("fixture-app", token, fetch=fetch)
        self.assertEqual(fetch.calls, [])

    def test_provider_errors_are_sanitized_and_never_retried(self):
        for code, cls in ((401, trakt.TraktAuthError), (403, trakt.TraktAuthError),
                          (429, trakt.TraktRateLimitError), (302, trakt.TraktError), (503, trakt.TraktError)):
            error = HTTPError("https://example.invalid/DO-NOT-LEAK", code, "DO-NOT-LEAK", {}, None)
            fetch = Fixture({("movies", 1): error})
            with self.subTest(status=code), self.assertRaises(cls) as failure:
                trakt.read_watched("fixture-app", "fixture-token", fetch=fetch)
            self.assertNotIn("DO-NOT-LEAK", str(failure.exception))
            self.assertEqual(len(fetch.calls), 1)
        fetch = Fixture({("movies", 1): URLError("DO-NOT-LEAK")})
        with self.assertRaisesRegex(trakt.TraktError, "could not complete"):
            trakt.read_watched("fixture-app", "fixture-token", fetch=fetch)

    def test_malformed_oversized_repeated_or_excess_pages_fail_closed(self):
        for pages in (
            {("movies", 1): b"bad json"},
            {("movies", 1): {"not": "a list"}},
            {("movies", 1): [movie(True)]},
            {("movies", 1): [movie(4)], ("movies", 2): [movie(4)]},
            {("movies", 1): b" " * 513 * 1024},
            {("movies", 1): [movie(4)], ("movies", 2): [movie(5)]},
        ):
            with self.subTest(keys=pages.keys()), patch.object(trakt, "_MAX_PAGES", 2), \
                    patch.object(trakt, "_MAX_BYTES", 512 * 1024), self.assertRaises(trakt.TraktError):
                trakt.read_watched("fixture-app", "fixture-token", fetch=Fixture(pages))

    def test_default_transport_configures_redirect_rejection(self):
        with patch.object(trakt, "build_opener") as build:
            response = build.return_value.open.return_value.__enter__.return_value
            response.read.return_value = b"[]"
            result = trakt.read_watched("fixture-app", "fixture-token")
        self.assertEqual(result, WatchedSnapshot((), ()))
        handler = build.call_args.args[0]
        self.assertIsNone(handler.redirect_request(None, None, 302, "", None, "https://other.invalid"))
        self.assertEqual(response.read.call_args.args, (trakt._MAX_BYTES + 1,))


if __name__ == "__main__":
    unittest.main()
