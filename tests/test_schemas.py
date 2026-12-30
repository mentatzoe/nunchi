"""Compare the registry's types with the published schemas, on accepted and rejected input."""

import copy
import unittest

from jsonschema import Draft202012Validator
from pydantic import ValidationError
from support import Case, validator, variant

from nunchi.contract import ConfigureParams, ConfigureResult
from nunchi.operations import OPERATIONS

JUNK = [None, True, 0, 1, 1.5, "", "text", "responses", [], ["a"], ["a", "a"], [1], {}, {"a": 1}]
URLS = {
    "http://localhost:11434/v1": True,
    "HTTPS://gateway.example": True,
    "https://gateway.example/": True,
    "https://gateway.example/@scope/a%20b;c=1": True,
    "http://[::1]:8080/v1": True,
    "http://127.0.0.1/v1": True,
    "https://name:secret@gateway.example/v1": False,
    "https://name@gateway.example": False,
    "https://gateway.example/v1?key=secret": False,
    "https://gateway.example?": False,
    "https://gateway.example/v1#part": False,
    "https:///v1": False,
    "https://": False,
    "//gateway.example/v1": False,
    "ftp://gateway.example/v1": False,
    "file:///etc/passwd": False,
    " https://gateway.example/v1": False,
    "https://gateway.example/a b": False,
}
# The published pattern alone allows these. Its "uri" format rules out most of them. HTTP also
# needs a host and a port that exists.
NOT_URIS = [
    "https://gateway.example:port/v1", "https://gateway.example:70000/v1", "https://:443/v1",
    "http://[::1/v1", "http://[::g]/v1", "https://gateway.example/%zz", "https://a\\b.example/v1",
    "https://gateway.example/<v1>", "https://b\u00fccher.example/v1",
]


def mutations(value):
    """Yield copies with each part replaced by junk, removed or given an unknown member."""
    yield from copy.deepcopy(JUNK)
    if isinstance(value, dict):
        yield value | {"unknown": 1}
        for name, child in value.items():
            yield {key: item for key, item in value.items() if key != name}
            for changed in mutations(child):
                yield value | {name: changed}
    elif isinstance(value, list):
        for index, child in enumerate(value):
            for changed in mutations(child):
                yield [*value[:index], changed, *value[index + 1:]]


def accepts(model, value):
    try:
        model.model_validate(value)
    except ValidationError:
        return False
    return True


class Schemas(Case):
    def agree(self, model, contract, values):
        published = validator(contract)
        generated = Draft202012Validator(model.model_json_schema())
        Draft202012Validator.check_schema(generated.schema)
        outcomes = set()
        for value in values:
            expected = published.is_valid(value)
            outcomes.add(expected)
            self.assertEqual(generated.is_valid(value), expected, f"generated schema: {value}")
            self.assertEqual(accepts(model, value), expected, f"model: {value}")
        self.assertEqual(outcomes, {True, False}, "Exercise both outcomes")

    def test_parameters(self):
        full = variant("connection-protocols")["request"]["params"]
        full = full | {"store_path": "a.sqlite", "save": True}
        full["connections"]["analysis"]["schema_models"] = ["first", "second"]
        self.agree(ConfigureParams, "requests/configure#/$defs/params", mutations(full))

    def test_results(self):
        for name in ("connections", "connection-protocols"):
            result = variant(name)["response"]["result"]
            self.agree(ConfigureResult, "responses/configure#/$defs/result", mutations(result))

    def test_urls_in_both_fields(self):
        for url, valid in URLS.items():
            for params in ({"connections": {"a": {"url": url}}},
                           {"provider": {"endpoint": url, "model": "m"}}):
                with self.subTest(params=params):
                    self.agree_on(params, valid)

    def agree_on(self, params, valid):
        self.params("configure", params, valid)
        self.assertEqual(accepts(ConfigureParams, params), valid)
        generated = Draft202012Validator(ConfigureParams.model_json_schema())
        self.assertEqual(generated.is_valid(params), valid)

    def test_a_base_url_must_be_a_uri(self):
        for url in NOT_URIS:
            with self.subTest(url=url):
                self.assertFalse(accepts(ConfigureParams, {"connections": {"a": {"url": url}}}))
                provider = {"endpoint": url, "model": "m"}
                self.assertFalse(accepts(ConfigureParams, {"provider": provider}))

    def test_connection_names_and_variable_names(self):
        entry = {"url": "https://gateway.example/v1"}
        for name, valid in {"work": True, "a/b~c": True, "caf\u00e9": True, "http:x": True,
                            "": False, "//host": False, "https://host": False,
                            " https://host": False, "x-y+1.z://": False}.items():
            with self.subTest(name=name):
                self.agree_on({"connections": {name: entry}}, valid)
                if name != "https://host":
                    self.agree_on({"provider": {"endpoint": name, "model": "m"}}, valid)
        for name, valid in {"KEY": True, "_k1": True, "1K": False, "A B": False,
                            "sk-secret": False}.items():
            with self.subTest(variable=name):
                self.agree_on({"connections": {"a": entry | {"key_env": name}}}, valid)
        # Python's "$" also matches before a final newline, so the reference checker cannot
        # reject this one. ECMA 262, which JSON Schema follows, does.
        self.assertFalse(
            accepts(ConfigureParams, {"connections": {"a": entry | {"key_env": "KEY\n"}}}))

    def test_only_published_methods_are_registered(self):
        published = validator("types/rpc#/$defs/Method")
        for name, operation in OPERATIONS.items():
            self.assertTrue(published.is_valid(name))
            self.assertEqual(operation.name, name)


if __name__ == "__main__":
    unittest.main()
