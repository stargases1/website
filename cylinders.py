"""Cylinder data for the Track License page.

The data lives in data/cylinders.json. It is edited from the /admin page (which saves it
to GitHub) or by hand. Both the website build and the admin service check it with
validate() below, so bad data can never reach the live site.

Rules
- Each gas has ranges of serial numbers (both ends included) and/or single serial numbers.
- Ranges must not overlap, even between different gases.
- A single serial number wins over any range, so it can mark an exception
  (e.g. one nitrogen cylinder numbered inside an oxygen range).
- The same single number can't belong to two gases.
"""

import json
import re
from pathlib import Path

DATA_PATH = "data/cylinders.json"
LICENSE_DIR = "static/img/licenses"

ID_RE = re.compile(r"^[a-z0-9][a-z0-9-]{0,39}$")
FILE_RE = re.compile(r"^[a-z0-9][a-z0-9-]{0,39}\.(jpg|jpeg|png|webp)$")
MAX_SERIAL = 99_999_999
MAX_GASES = 50
MAX_RANGES = 300
MAX_SERIALS = 5000


class DataError(ValueError):
    """Raised with a message that can be shown to the admin as-is."""


def load(root: Path) -> dict:
    with open(Path(root) / DATA_PATH, encoding="utf-8") as f:
        return json.load(f)


def dumps(data: dict) -> str:
    """JSON text as stored in the repo: one gas per block, one range per line."""
    lines = ['{', '  "gases": [']
    gases = data["gases"]
    for i, g in enumerate(gases):
        ranges = ",\n".join(f"        [{lo}, {hi}]" for lo, hi in g["ranges"])
        lines += [
            "    {",
            f'      "id": {json.dumps(g["id"])},',
            f'      "name": {json.dumps(g["name"], ensure_ascii=False)},',
            '      "ranges": [' + ("\n" + ranges + "\n      ]," if ranges else "],"),
            f'      "serials": {json.dumps(g["serials"])},',
            f'      "license": {json.dumps(g["license"])}',
            "    }" + ("," if i < len(gases) - 1 else ""),
        ]
    lines += ["  ]", "}"]
    return "\n".join(lines) + "\n"


def _int(value, where: str) -> int:
    if isinstance(value, bool):
        raise DataError(f"{where}: enter a whole number.")
    if isinstance(value, str) and value.strip().isdigit():
        value = int(value.strip())
    if not isinstance(value, int):
        raise DataError(f"{where}: enter a whole number.")
    if not 1 <= value <= MAX_SERIAL:
        raise DataError(f"{where}: serial numbers must be between 1 and {MAX_SERIAL:,}.")
    return value


def validate(data, license_files=None) -> dict:
    """Return a cleaned copy of the data, or raise DataError explaining what to fix.

    license_files: names of the files in static/img/licenses, to check each gas's image exists.
    """
    if not isinstance(data, dict) or not isinstance(data.get("gases"), list):
        raise DataError("The data is not in the expected format.")
    gases_in = data["gases"]
    if not gases_in:
        raise DataError("Keep at least one gas.")
    if len(gases_in) > MAX_GASES:
        raise DataError(f"There can be at most {MAX_GASES} gases.")

    cleaned, seen_ids, all_ranges, single_owner = [], set(), [], {}
    for n, g in enumerate(gases_in, 1):
        if not isinstance(g, dict):
            raise DataError(f"Gas {n} is not in the expected format.")
        name = str(g.get("name", "")).strip()
        if not name:
            raise DataError(f"Gas {n} needs a name.")
        if len(name) > 60:
            raise DataError(f"{name[:30]}…: keep the name under 60 characters.")
        gas_id = str(g.get("id", "")).strip()
        if not ID_RE.match(gas_id):
            raise DataError(f"{name}: its id must use lowercase letters, numbers and dashes.")
        if gas_id in seen_ids:
            raise DataError(f"Two gases share the id '{gas_id}'. Give each gas a different name.")
        seen_ids.add(gas_id)

        ranges = []
        for r in g.get("ranges") or []:
            if not isinstance(r, (list, tuple)) or len(r) != 2:
                raise DataError(f"{name}: each range needs a 'from' and a 'to' number.")
            lo = _int(r[0], f"{name}, range start")
            hi = _int(r[1], f"{name}, range end")
            if lo > hi:
                raise DataError(f"{name}: range {lo}–{hi} is back to front. Put the smaller number first.")
            ranges.append([lo, hi])
        if len(ranges) > MAX_RANGES:
            raise DataError(f"{name}: at most {MAX_RANGES} ranges per gas.")
        ranges.sort()

        serials = sorted({_int(s, f"{name}, single serial") for s in (g.get("serials") or [])})
        if len(serials) > MAX_SERIALS:
            raise DataError(f"{name}: at most {MAX_SERIALS} single serial numbers per gas.")
        # A single number already inside the same gas's own range adds nothing: drop it.
        serials = [s for s in serials if not any(lo <= s <= hi for lo, hi in ranges)]
        for s in serials:
            if s in single_owner:
                raise DataError(f"Serial {s} is listed under both {single_owner[s]} and {name}.")
            single_owner[s] = name

        if not ranges and not serials:
            raise DataError(f"{name}: add at least one range or single serial number.")

        license_file = g.get("license") or None
        if license_file is not None:
            license_file = str(license_file)
            if not FILE_RE.match(license_file):
                raise DataError(f"{name}: the license image name '{license_file}' isn't valid.")
            if license_files is not None and license_file not in license_files:
                raise DataError(f"{name}: the license image '{license_file}' hasn't been uploaded.")

        all_ranges += [(lo, hi, name) for lo, hi in ranges]
        cleaned.append({"id": gas_id, "name": name, "ranges": ranges,
                        "serials": serials, "license": license_file})

    all_ranges.sort()
    for (lo1, hi1, n1), (lo2, hi2, n2) in zip(all_ranges, all_ranges[1:]):
        if lo2 <= hi1:
            raise DataError(f"{n1} {lo1}–{hi1} overlaps {n2} {lo2}–{hi2}. Ranges can't share numbers.")

    return {"gases": cleaned}


def find_gas(data: dict, serial: int):
    """The gas a serial number belongs to (single numbers first, then ranges), or None."""
    for g in data["gases"]:
        if serial in g["serials"]:
            return g
    for g in data["gases"]:
        if any(lo <= serial <= hi for lo, hi in g["ranges"]):
            return g
    return None
