"""Input rules used by operators at the exhibit desk."""
import re

from .store import RequestError


def fields(body, *names):
    if not isinstance(body, dict) or set(names) != body.keys():
        raise RequestError('form needs fields ' + ', '.join(names))


def label(value):
    if not isinstance(value, str) or not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_-]{0,47}', value):
        raise RequestError('invalid desk label')
    return value


def title(value):
    if not isinstance(value, str) or not value.strip() or len(value) > 100:
        raise RequestError('provide a title up to 100 characters')
    return value.strip()


def number(value, low, high):
    if type(value) is not int or not low <= value <= high:
        raise RequestError(f'expected an integer between {low} and {high}')
    return value


def lookup(value, options):
    if not isinstance(value, str) or value not in options:
        raise RequestError(f'unsupported value {value!r}')
    return value


def sequence(value, minimum, maximum):
    if not isinstance(value, list) or not minimum <= len(value) <= maximum:
        raise RequestError(f'expected a list of {minimum} to {maximum} values')
    return value
