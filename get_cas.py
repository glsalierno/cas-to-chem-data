"""Print the CAS Registry Number for a compound name, using PubChem.

Usage:
    python get_cas.py benzene
    python get_cas.py "sodium chloride"

The CAS is taken from the PubChem compound's synonym list, which lists the
compound's own CAS Registry Number before related registry numbers (salts,
isotopologues, mixtures). Only strings in CAS format (2-7 digits, 2 digits,
1 check digit) with a valid check digit are accepted, so EC numbers such as
200-662-2 are ignored. The older approach of taking the first entry of the
RN cross-reference list returned unrelated registry numbers, because that
list is sorted as text.
"""

import argparse
import re
import sys
from urllib.parse import quote

import requests

PUG = "https://pubchem.ncbi.nlm.nih.gov/rest/pug"
TIMEOUT = 10
CAS_RE = re.compile(r"^(\d{2,7})-(\d{2})-(\d)$")


def is_valid_cas(value):
    """True if value has CAS format and its check digit is correct."""
    match = CAS_RE.match(value.strip())
    if not match:
        return False
    digits = match.group(1) + match.group(2)
    check = sum(i * int(d) for i, d in enumerate(reversed(digits), start=1)) % 10
    return check == int(match.group(3))


def pick_cas(synonyms):
    """Return the first valid CAS-format synonym, or None."""
    for synonym in synonyms:
        candidate = str(synonym).strip()
        if is_valid_cas(candidate):
            return candidate
    return None


def _get_json(url):
    response = requests.get(url, timeout=TIMEOUT)
    if response.status_code != 200:
        return None
    return response.json()


def get_cas_from_name(name):
    try:
        data = _get_json(f"{PUG}/compound/name/{quote(name, safe='')}/cids/JSON")
        cids = (data or {}).get("IdentifierList", {}).get("CID", [])
        if not cids:
            return "Not found"
        # PubChem lists the best name match first.
        cid = cids[0]
        data = _get_json(f"{PUG}/compound/cid/{cid}/synonyms/JSON")
        infos = (data or {}).get("InformationList", {}).get("Information", [])
        synonyms = infos[0].get("Synonym", []) if infos else []
        cas = pick_cas(synonyms)
        if cas:
            return cas
    except (requests.RequestException, ValueError, KeyError, TypeError, IndexError):
        pass
    return "Not found"


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Print the CAS Registry Number for a compound name (PubChem)."
    )
    parser.add_argument("name", nargs="+", help="compound name, e.g. benzene")
    args = parser.parse_args(argv)
    cas = get_cas_from_name(" ".join(args.name))
    print(cas)
    return 0 if cas != "Not found" else 1


if __name__ == "__main__":
    sys.exit(main())
