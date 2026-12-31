"""Offline regression checks for get_cas.py (PubChem responses are mocked)."""

import io
import unittest
from contextlib import redirect_stdout
from unittest.mock import patch

import get_cas


class FakeResponse:
    def __init__(self, payload, status_code=200):
        self._payload = payload
        self.status_code = status_code

    def json(self):
        return self._payload


def fake_pubchem(cid, synonyms):
    def _get(url, timeout=None):
        if "/cids/JSON" in url:
            return FakeResponse({"IdentifierList": {"CID": [cid]}})
        if "/synonyms/JSON" in url:
            return FakeResponse({"InformationList": {"Information": [{"CID": cid, "Synonym": synonyms}]}})
        raise AssertionError(url)
    return _get


class CasChecks(unittest.TestCase):
    def test_checksum(self):
        for good in ("71-43-2", "67-64-1", "64-17-5", "50-00-0"):
            self.assertTrue(get_cas.is_valid_cas(good), good)
        for bad in ("71-43-3", "200-662-2", "benzene", "1234"):
            self.assertFalse(get_cas.is_valid_cas(bad), bad)

    def test_picks_parent_cas_not_related_registry_numbers(self):
        # Order as PubChem lists synonyms: the compound's own CAS comes first.
        cases = {
            "benzene": (241, ["benzene", "benzol", "71-43-2", "Cyclohexatriene", "54682-86-9"], "71-43-2"),
            "acetone": (180, ["acetone", "2-propanone", "propanone", "67-64-1"], "67-64-1"),
            "ethanol": (702, ["ethanol", "ethyl alcohol", "alcohol", "64-17-5", "42845-45-4"], "64-17-5"),
        }
        for name, (cid, synonyms, expected) in cases.items():
            with patch.object(get_cas.requests, "get", side_effect=fake_pubchem(cid, synonyms)):
                self.assertEqual(get_cas.get_cas_from_name(name), expected, name)

    def test_skips_ec_numbers_and_bad_checksums(self):
        synonyms = ["something", "200-753-7", "71-43-3", "71-43-2"]
        self.assertEqual(get_cas.pick_cas(synonyms), "71-43-2")
        self.assertIsNone(get_cas.pick_cas(["200-753-7", "no cas here"]))

    def test_not_found(self):
        with patch.object(get_cas.requests, "get", return_value=FakeResponse({}, 404)):
            self.assertEqual(get_cas.get_cas_from_name("not-a-compound"), "Not found")

    def test_help_does_not_query_pubchem(self):
        out = io.StringIO()
        with patch.object(get_cas.requests, "get", side_effect=AssertionError("no network")), \
                redirect_stdout(out), self.assertRaises(SystemExit) as cm:
            get_cas.main(["--help"])
        self.assertEqual(cm.exception.code, 0)
        self.assertIn("usage:", out.getvalue())

    def test_multiword_name_is_joined_and_encoded(self):
        seen = []

        def _get(url, timeout=None):
            seen.append(url)
            return fake_pubchem(5234, ["sodium chloride", "7647-14-5"])(url, timeout)

        with patch.object(get_cas.requests, "get", side_effect=_get), redirect_stdout(io.StringIO()):
            self.assertEqual(get_cas.main(["sodium", "chloride"]), 0)
        self.assertIn("sodium%20chloride", seen[0])


if __name__ == "__main__":
    unittest.main()
