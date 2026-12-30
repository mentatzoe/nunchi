"""Load the checkout's JSON contracts once, without a network resolver."""

import json
import unittest
from datetime import datetime
from functools import cache
from pathlib import Path

from jsonschema import Draft202012Validator, FormatChecker
from referencing import Registry, Resource

API = Path(__file__).resolve().parents[1]
ROOT = API.parent
FORMATS = FormatChecker()


def unique_keys(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"Duplicate JSON key {key!r}")
        result[key] = value
    return result


def load(path):
    try:
        return json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=unique_keys)
    except ValueError as exc:
        raise ValueError(f"{path}: {exc}") from exc


def example(name):
    return load(API / "examples" / f"{name}.json")


def variant(name):
    return example(f"variants/{name}")


SCHEMAS = {p.as_uri(): load(p) for p in sorted(API.rglob("*.schema.json"))}
REGISTRY = Registry().with_resources(
    (uri, Resource.from_contents(schema)) for uri, schema in SCHEMAS.items()
)
METHODS = load(API / "types/rpc.schema.json")["$defs"]["Method"]["enum"]


@FORMATS.checks("nunchi-rpc-id")
def rpc_id(value):
    # json.loads distinguishes integer literals from decimal/exponent forms.
    # A numerical equality check would equate 2 with 2.0, and True with 1.
    return type(value) in (int, str)


@FORMATS.checks("date-time", raises=(ValueError, OverflowError))
def timestamp(value):
    # Timestamp's pattern checks syntax and precision. Check the calendar too.
    if not isinstance(value, str):
        return True
    return datetime.fromisoformat(value.upper()).tzinfo is not None


@cache
def validator(name):
    stem, _, fragment = name.partition("#")
    uri = (API / f"{stem}.schema.json").as_uri()
    if fragment:
        uri += "#" + fragment
    return Draft202012Validator(
        {"$ref": uri}, registry=REGISTRY, format_checker=FORMATS
    )


class ContractCase(unittest.TestCase):
    def check(self, name, instance, valid=True):
        schema = validator(name)
        if not valid:
            if schema.is_valid(instance):
                self.fail(f"{name} accepted invalid input {str(instance)[:280]}")
            return
        error = next(schema.iter_errors(instance), None)
        if error:
            # A union can produce a long report for every alternative.
            while error.context:
                error = max(error.context, key=lambda e: len(e.absolute_path))
            self.fail(f"{name} at {error.json_path}: {error.message[:360]}")

    def params(self, method, value, valid=True):
        self.check(f"requests/{method}#/$defs/params", value, valid)
