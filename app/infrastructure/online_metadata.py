"""Explicit, read-only online metadata providers; never upload a local file or path."""
import html
import io
import json
import os
import re
import ssl
import sys
from pathlib import Path
from dataclasses import dataclass, field
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode, urlparse
from urllib.request import Request, build_opener, HTTPSHandler, HTTPRedirectHandler

from app.domain.metadata import episode_coordinates
from app.infrastructure.apple_movies import APPLE_MOVIES, movie_details, movie_reference, search_movies


@dataclass(frozen=True)
class Match:
    provider: str
    identifier: int
    title: str
    date: str
    overview: str
    image_url: str = ''
    fields: dict = field(default_factory=dict)


def _plain(value):
    return html.unescape(re.sub(r'<[^>]*>', '', value or '')).strip()


class _SameHostRedirect(HTTPRedirectHandler):
    def redirect_request(self, request, fp, code, message, headers, new_url):
        old, new = urlparse(request.full_url), urlparse(new_url)
        if new.scheme != 'https' or new.hostname != old.hostname:
            raise OSError('Metadata provider attempted an unexpected redirect.')
        return super().redirect_request(request, fp, code, message, headers, new_url)


def _request(url, token='', limit=3_000_000):
    parsed = urlparse(url)
    allowed = {'api.tvmaze.com', 'static.tvmaze.com', 'api.themoviedb.org', 'image.tmdb.org', 'itunes.apple.com'}
    if parsed.scheme != 'https' or parsed.hostname not in allowed:
        raise ValueError('Unrecognized metadata provider URL.')
    headers = {'User-Agent': 'DriveCatalog/1.0', 'Accept': '*/*'}
    if token and parsed.hostname == 'api.themoviedb.org':
        headers['Authorization'] = 'Bearer ' + token
    try:
        try:
            import certifi
            context = ssl.create_default_context(cafile=certifi.where())
        except ImportError:
            # python.org installs may lack their optional certificate symlink.
            # Use macOS's system CA bundle rather than disabling verification.
            system_certs = Path("/etc/ssl/cert.pem")
            context = ssl.create_default_context(cafile=str(system_certs)) if sys.platform == "darwin" and system_certs.is_file() else ssl.create_default_context()
        opener = build_opener(HTTPSHandler(context=context), _SameHostRedirect())
        with opener.open(Request(url, headers=headers), timeout=15) as response:
            data = response.read(limit + 1)
            if len(data) > limit:
                raise OSError('Metadata response was too large.')
            return data
    except HTTPError as error:
        if error.code in (401, 403):
            if parsed.hostname == 'api.themoviedb.org':
                raise OSError('The metadata service rejected access. Check your TMDB read access token.') from error
            raise OSError('The metadata service rejected access. Try another provider.') from error
        if error.code == 429:
            raise OSError('Too many requests. Wait a moment and try again.') from error
        if error.code == 404:
            raise FileNotFoundError('The requested title or episode was not found.') from error
        raise OSError(f'Metadata service returned HTTP {error.code}.') from error
    except URLError as error:
        if isinstance(error.reason, ssl.SSLCertVerificationError):
            raise OSError("The secure connection could not verify the provider certificate. Use the native bundle or update your Python certificates.") from error
        raise OSError('Could not reach the metadata service. Check your internet connection.') from error


def _json(url, token=''):
    return json.loads(_request(url, token))


def _poster(path):
    return 'https://image.tmdb.org/t/p/w342' + path if isinstance(path, str) and re.fullmatch(r'/[A-Za-z0-9_.-]+', path) else ''


def _tvmaze_image(item):
    return (item.get('image') or {}).get('medium') or ''


def search(provider, query, category, year='', token='', *, storefront='US'):
    query = query.strip()
    if not query:
        raise ValueError('Enter a movie or TV-show title.')
    if provider == APPLE_MOVIES:
        if category != "Movies & videos":
            raise ValueError("Apple movie lookup does not search TV shows.")
        reference = movie_reference(query, storefront)
        if reference:
            identifier, storefront = reference
            results = [(identifier, movie_details(_json, identifier, storefront))]
        else:
            results = search_movies(_json, query, year, storefront)
        return [Match(provider, identifier, fields["Title"], fields.get("Date", ""), "",
                      fields={**fields, "Storefront": storefront})
                for identifier, fields in results[:20]]
    if provider == 'TVmaze':
        if category != 'TV shows':
            raise ValueError('TVmaze only supports TV shows. Choose Apple or TMDB for movies.')
        data = _json('https://api.tvmaze.com/search/shows?' + urlencode({'q': query}))
        results = []
        for row in data[:20]:
            show = row['show']
            date = show.get('premiered') or ''
            results.append(Match(provider, int(show['id']), show['name'], date, _plain(show.get('summary')), _tvmaze_image(show),
                                 {'Genre': ', '.join(show.get('genres') or []), 'Source URL': show.get('url') or ''}))
        if year:
            results.sort(key=lambda result: not result.date.startswith(year))
        return results
    if provider != 'TMDB':
        raise ValueError('Unknown metadata provider.')
    token = token.strip() or os.environ.get('TMDB_READ_TOKEN', '').strip()
    if not token:
        raise ValueError('Enter your TMDB API Read Access Token for this session.')
    tv = category == 'TV shows'
    kind = 'tv' if tv else 'movie'
    params = {'query': query, 'include_adult': 'false', 'language': 'en-US'}
    if year:
        params['first_air_date_year' if tv else 'year'] = year
    data = _json('https://api.themoviedb.org/3/search/' + kind + '?' + urlencode(params), token)
    return [Match(provider, int(row['id']), row.get('name' if tv else 'title') or '', row.get('first_air_date' if tv else 'release_date') or '', row.get('overview') or '', _poster(row.get('poster_path'))) for row in data.get('results', [])[:20]]


def artwork_png(url):
    if not url:
        return None
    try:
        from PIL import Image
        raw = _request(url, limit=5_000_000)
        with Image.open(io.BytesIO(raw)) as image:
            if image.width * image.height > 25_000_000:
                return None
            image.thumbnail((320, 480))
            output = io.BytesIO()
            image.convert('RGB').save(output, 'PNG', optimize=True)
            return output.getvalue() if output.tell() <= 600_000 else None
    except (ImportError, OSError, ValueError, SyntaxError):
        return None


def _check_episode(payload, keys, expected):
    actual = tuple(payload.get(key) for key in keys)
    if any(type(value) is not int for value in actual) or actual != expected:
        raise ValueError("The provider returned a different episode than the requested season and episode.")


def details(match, category, season='', episode='', token=''):
    if match.provider == APPLE_MOVIES:
        if category != "Movies & videos":
            raise ValueError("Apple movie lookup does not search TV shows.")
        return movie_details(_json, match.identifier, match.fields.get("Storefront", "")), None
    tv = category == 'TV shows'
    season, episode = str(season).strip(), str(episode).strip()
    coordinates = episode_coordinates(season, episode) if tv else None
    if tv and (season or episode) and coordinates is None:
        raise ValueError("Enter both numeric season and episode, or leave both blank.")
    episode_known = coordinates is not None
    fields = {'Metadata source': match.provider, 'Source URL': match.fields.get('Source URL', ''), 'Overview': match.overview, 'Date': match.date}
    image = match.image_url
    if match.provider == 'TVmaze':
        fields.update(match.fields)
        fields['Show'] = match.title
        if episode_known:
            data = _json(f'https://api.tvmaze.com/shows/{match.identifier}/episodebynumber?' + urlencode({'season': season, 'number': episode}))
            _check_episode(data, ("season", "number"), coordinates)
            fields.update({'Title': data.get('name'), 'Season': season, 'Episode': episode, 'Date': data.get('airdate'), 'Overview': _plain(data.get('summary')) or match.overview, 'Source URL': data.get('url') or fields['Source URL']})
    elif match.provider == 'TMDB':
        token = token.strip() or os.environ.get('TMDB_READ_TOKEN', '').strip()
        if not token:
            raise ValueError('Enter your TMDB API Read Access Token.')
        kind = 'tv' if tv else 'movie'
        base = f'https://api.themoviedb.org/3/{kind}/{match.identifier}'
        data = _json(base + ('?language=en-US' if tv else '?language=en-US&append_to_response=credits'), token)
        if type(data.get("id")) is not int or data["id"] != match.identifier:
            raise ValueError("The provider details do not match the selected result.")
        fields.update({'Source URL': f'https://www.themoviedb.org/{kind}/{match.identifier}', 'Genre': ', '.join(g['name'] for g in data.get('genres', [])), 'Overview': data.get('overview') or match.overview, 'Date': data.get('first_air_date' if tv else 'release_date') or match.date})
        image = _poster(data.get('poster_path')) or image
        if tv:
            fields['Show'] = match.title
            if episode_known:
                info = _json(f'{base}/season/{int(season)}/episode/{int(episode)}?language=en-US', token)
                _check_episode(info, ("season_number", "episode_number"), coordinates)
                fields.update({'Title': info.get('name'), 'Season': season, 'Episode': episode, 'Date': info.get('air_date'), 'Overview': info.get('overview') or fields['Overview']})
        else:
            fields['Title'] = data.get('title') or match.title
            fields['Original title'] = data.get('original_title') or ''
            crew = (data.get('credits') or {}).get('crew', [])
            directors = [person['name'].strip() for person in crew
                         if isinstance(person, dict) and person.get('job') == 'Director'
                         and isinstance(person.get('name'), str) and person['name'].strip()]
            fields['Director'] = ', '.join(dict.fromkeys(directors))
    else:
        raise ValueError("Unknown metadata provider.")
    return {key: str(value)[:4000] for key, value in fields.items() if value}, artwork_png(image)
