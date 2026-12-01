"""Data dictionary driven Silver transforms."""

import re
from datetime import date, datetime
from functools import lru_cache

import pyarrow as pa
import pyarrow.compute as pc



POSITIVE_ID = r"^0*[1-9][0-9]*$"
US_DATE = re.compile(r"\d{1,2}/\d{1,2}/\d{4}\Z")
TRANSFORM_TYPES = {
    "trim": "string", "upper": "string", "positive_id": "string",
    "inspection_license": "string", "calendar_date": "date",
}
ARROW_TYPES = {"string": pa.string(), "date": pa.date32()}


@lru_cache(maxsize=65_536)
def calendar_date(value):
    if not value:
        return None
    try:
        if US_DATE.fullmatch(value):
            month, day, year = map(int, value.split("/"))
            return date(year, month, day)
        if "T" in value or " " in value:
            return datetime.fromisoformat(value).date()
        return date.fromisoformat(value)
    except ValueError:
        return None


def trimmed(values):
    text = pc.utf8_trim_whitespace(values)
    return pc.if_else(pc.equal(text, ""), pa.scalar(None, pa.string()), text)


def valid_identifier(text, inspection=False):
    valid = pc.match_substring_regex(text, POSITIVE_ID)
    if inspection:
        valid = pc.and_kleene(valid, pc.not_equal(text, "9999999"))
    return valid


def typed_dates(text):
    encoded = pc.dictionary_encode(text)
    if isinstance(encoded, pa.ChunkedArray):
        encoded = encoded.combine_chunks()
    dictionary = pa.array([calendar_date(value) for value in encoded.dictionary.to_pylist()],
                          type=pa.date32())
    return pc.take(dictionary, encoded.indices)


def transform(values, mode):
    text = trimmed(values)
    if mode == "trim":
        return text
    if mode == "upper":
        return pc.utf8_upper(text)
    if mode == "calendar_date":
        return typed_dates(text)
    valid = valid_identifier(text, inspection=(mode == "inspection_license"))
    return pc.if_else(valid, text, pa.scalar(None, pa.string()))


