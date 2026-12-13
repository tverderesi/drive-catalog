"""Editable tag vocabulary and category-specific library columns."""
import re
from pathlib import PurePosixPath

EDITABLE_TAGS = ('Category', 'Title', 'Artist', 'Album', 'Album artist', 'Genre', 'Date', 'Track', 'Disc',
                 'Show', 'Season', 'Episode', 'Director', 'Notes')
BULK_TAGS = ("Genre", "Date", "Notes", "Show", "Category")

CATEGORY_COLUMNS = {
    'Movies & videos': [('Title', 220), ('Date', 90), ('Duration', 95), ('Video codec', 110)],
    'TV shows': [('Show', 210), ('Season', 70), ('Episode', 75), ('Title', 180), ('Duration', 95)],
    'Music': [('Title', 200), ('Artist', 160), ('Album', 190), ('Track', 65), ('Genre', 110), ('Duration', 95)],
    'Pictures': [('Dimensions', 105), ('Camera make', 120), ('Camera model', 150), ('Image date', 155)],
}


def visible_metadata(path, fields, category):
    """Use saved tags first; derive basic TV information from filename if missing."""
    values = dict(fields)
    values.setdefault('Category', category)
    name = PurePosixPath(path.replace('\\', '/')).stem
    values.setdefault('Title', name)
    if category == 'TV shows':
        match = re.search(r'(?i)(?:\b|_)(?:s(\d{1,2})[ ._-]*e(\d{1,3})|(\d{1,2})x(\d{1,3}))', name)
        if match:
            season, episode = (match.group(1), match.group(2)) if match.group(1) else (match.group(3), match.group(4))
            values.setdefault('Season', str(int(season)))
            values.setdefault('Episode', str(int(episode)))
            show = re.sub(r'[._]+', ' ', name[:match.start()]).strip(' -')
            if show:
                values.setdefault('Show', show)
        if not values.get('Show'):
            parts = PurePosixPath(path.replace('\\', '/')).parts[:-1]
            for folder in reversed(parts):
                if not re.match(r'(?i)^(season\s*\d+|tv shows?|television|series)$', folder):
                    values['Show'] = folder
                    break
    return values


ONLINE_TAGS = ('Metadata source', 'Source URL', 'Overview', 'Original title')


def lookup_defaults(path, fields, category):
    visible = visible_metadata(path, fields, category)
    value = visible.get('Show') if category == 'TV shows' else visible.get('Title')
    name = value or PurePosixPath(path.replace('\\', '/')).stem
    year_match = re.search(r'(?<!\d)((?:19|20)\d{2})(?!\d)', name)
    year = year_match.group(1) if year_match and year_match.start() > 0 else str(visible.get('Date', ''))[:4]
    if year_match and year_match.start() > 0:
        name = name[:year_match.start()]
    else:
        name = re.split(r'(?i)(?:[ ._\-\[(]+)(?:\d{3,4}p|4k|2160p|bluray|web[- .]?dl|webrip|hdtv|x26[45]|hevc)\b', name)[0]
    return re.sub(r'[._]+', ' ', name).strip(' -[]()'), year if year.isdigit() and len(year) == 4 else '', str(visible.get('Season', '')), str(visible.get('Episode', ''))


def episode_coordinates(season, episode):
    values = (str(season).strip(), str(episode).strip())
    if all(re.fullmatch(r"[0-9]{1,4}", value) for value in values):
        return tuple(int(value) for value in values)
    return None
