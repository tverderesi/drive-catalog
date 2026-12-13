"""Bounded Wikidata facts for individual film items (not series or episodes)."""
from datetime import date
import re
from urllib.parse import urlencode

WIKIDATA = "Wikidata"
API = "https://www.wikidata.org/w/api.php"
PUBLIC = "https://www.wikidata.org/wiki/"
# Wikidata's movie project documents these direct P31 film classes.
FILMS = {"Q11424", "Q24862", "Q24869", "Q93204", "Q202866", "Q226730", "Q506240"}
TELEVISION = {"Q5398426", "Q21191270", "Q15416", "Q3464665"}
ID = re.compile(r"Q[1-9][0-9]{0,14}", re.ASCII)
LANGUAGES = {"en", "pt", "es"}
SEARCH_LIMIT = 18
RELATED_LIMIT = 16


def _call(request_json, **params):
    payload = request_json(API + "?" + urlencode({"format": "json", **params}))
    if not isinstance(payload, dict) or "error" in payload:
        raise ValueError("Wikidata did not return a valid movie response.")
    return payload


def _get(request_json, ids, language, props):
    result = _call(request_json, action="wbgetentities", ids="|".join(ids), props=props,
                   languages="|".join(dict.fromkeys((language, "en", "mul", "pt", "es"))))
    entities = result.get("entities")
    if not isinstance(entities, dict):
        raise ValueError("Wikidata did not return a valid movie response.")
    # Never follow response-side redirects or accept metadata for another ID.
    return {key: record for key in ids if isinstance((record := entities.get(key)), dict)
            and record.get("id") == key and "missing" not in record}


def _text(value):
    return " ".join("".join(c for c in value if c.isprintable() or c.isspace()).split())[:400] if isinstance(value, str) else ""


def _label(record, language):
    labels = record.get("labels")
    if not isinstance(labels, dict):
        return ""
    for key in dict.fromkeys((language, "en", "mul", "pt", "es")):
        row = labels.get(key)
        if isinstance(row, dict) and (label := _text(row.get("value"))):
            return label
    return ""


def _claims(record, property_id):
    properties = record.get("claims")
    rows = properties.get(property_id) if isinstance(properties, dict) else None
    if not isinstance(rows, list):
        return []
    values = []
    for row in rows[:60]:
        if not isinstance(row, dict) or row.get("rank") == "deprecated":
            continue
        snak = row.get("mainsnak")
        value = snak.get("datavalue") if isinstance(snak, dict) and snak.get("snaktype") == "value" else None
        if isinstance(value, dict):
            values.append(value.get("value"))
    return values


def _entities(values):
    return tuple(dict.fromkeys(item for row in values if isinstance(row, dict)
                               and isinstance(item := row.get("id"), str) and ID.fullmatch(item)))


def _film(record):
    classes = set(_entities(_claims(record, "P31")))
    return bool(classes & FILMS) and not bool(classes & TELEVISION)


def _released(record):
    values = []
    for item in _claims(record, "P577"):
        if not isinstance(item, dict) or type(item.get("precision")) is not int or item["precision"] < 9:
            continue
        value = item.get("time")
        match = re.match(r"\+([1-9][0-9]{3})-([0-9]{2})-([0-9]{2})T", value or "", re.ASCII) if isinstance(value, str) else None
        if not match:
            continue
        year, month, day = map(int, match.groups())
        if item["precision"] >= 11:
            try:
                exact = date(year, month, day).isoformat()
            except ValueError:
                continue
            values.append(exact)
        else:
            values.append(f"{year:04d}")
    return min(values, key=lambda value: (value[:4], len(value) == 4, value), default="")


def _search_ids(rows, field):
    return tuple(dict.fromkeys(key for row in rows[:SEARCH_LIMIT] if isinstance(row, dict)
                               and isinstance(key := row.get(field), str) and ID.fullmatch(key)))


def search_movies(request_json, title, year, language):
    if language not in LANGUAGES:
        raise ValueError("Choose English, Portuguese or Spanish for Wikidata movie lookup.")
    title = title.strip()
    if not title or len(title) > 180 or "/" in title or "\\" in title or ":" in title[:2] or any(not key.isprintable() for key in title):
        # A slash may occur in a real film title; ask for a QID for that case.
        raise ValueError("Enter a movie title or its Wikidata QID, not a local path or link.")
    if ID.fullmatch(title.upper()):
        ids = (title.upper(),)
    else:
        literal = " ".join(re.sub(r"[^\w\s-]", " ", title).split())
        if not literal:
            raise ValueError("Enter a movie title or Wikidata QID.")
        payload = _call(request_json, action="query", list="search", srnamespace=0,
                        srlimit=SEARCH_LIMIT, srprop="", uselang=language,
                        srsearch=f'"{literal}" haswbstatement:P31=Q11424')
        results = payload.get("query")
        rows = results.get("search") if isinstance(results, dict) else None
        if not isinstance(rows, list):
            raise ValueError("Wikidata did not return a valid movie response.")
        ids = _search_ids(rows, "title")
        if not ids:
            # The filter finds common films. A bounded alias search also gives
            # subclass-only short/documentary films a chance when it found none.
            alias = _call(request_json, action="wbsearchentities", search=title, language=language,
                          uselang=language, type="item", limit=SEARCH_LIMIT)
            rows = alias.get("search")
            if not isinstance(rows, list):
                raise ValueError("Wikidata did not return a valid movie response.")
            ids = _search_ids(rows, "id")
    entries = _get(request_json, ids, language, "labels|claims") if ids else {}
    results = [(key, title, _released(row)) for key, row in entries.items()
               if _film(row) and (title := _label(row, language))]
    return sorted(results, key=lambda result: not result[2].startswith(year)) if year else results


def movie_details(request_json, identifier, language):
    if not isinstance(identifier, str) or not ID.fullmatch(identifier) or language not in LANGUAGES:
        raise ValueError("Select a valid Wikidata movie result.")
    record = _get(request_json, (identifier,), language, "labels|claims").get(identifier)
    if not record or not _film(record) or not (title := _label(record, language)):
        raise ValueError("Wikidata no longer lists the selected item as a movie. Search again.")
    fields = {"Metadata source": WIKIDATA, "Title": title, "Source URL": PUBLIC + identifier}
    if released := _released(record):
        fields["Date"] = released
    director = _entities(_claims(record, "P57"))[:8]
    genre = _entities(_claims(record, "P136"))[:8]
    ids = tuple(dict.fromkeys((*director, *genre)))[:RELATED_LIMIT]
    names = _get(request_json, ids, language, "labels") if ids else {}
    for field, items in (("Director", director), ("Genre", genre)):
        if values := [_label(names.get(key, {}), language) for key in items]:
            if value := ", ".join(dict.fromkeys(name for name in values if name)):
                fields[field] = value[:4000]
    return fields
