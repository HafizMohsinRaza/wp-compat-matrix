"""Compare site inventories with two sets of WordPress plugin requirements."""

import argparse
import csv
import io
import json
import re
import sys
from collections import Counter
from pathlib import Path
from unicodedata import normalize

DEMO = """site,wordpress,php
store,6.6,8.2
journal,6.4,8.1
archive,5.9,7.4
docs,6.10,8.3
"""
FIELDS = ("site", "wordpress", "php")
STATES = ("lost", "below", "gained", "kept")


def version(value):
    """Compare release numbers as integers, padding an omitted patch with zero."""
    if not re.fullmatch(r"[0-9]{1,6}\.[0-9]{1,6}(?:\.[0-9]{1,6})?", value):
        raise ValueError(f"expected a numeric version like 6.5 or 8.2.1, got {value!r}")
    parts = tuple(map(int, value.split(".")))
    return parts + (0,) * (3 - len(parts))


def inventory(stream):
    reader = csv.reader(stream, strict=True)
    header = [cell.strip().lower() for cell in next(reader, [])]
    if len(header) != len(FIELDS) or set(header) != set(FIELDS):
        raise ValueError("expected CSV columns site,wordpress,php")
    seen = set()
    for row in reader:
        if not row:
            continue
        if len(row) != len(header):
            raise ValueError(f"line {reader.line_num}: expected three fields")
        record = dict(zip(header, (cell.strip() for cell in row)))
        site = record["site"]
        # Canonical caseless matching applies only to the key, never to the report.
        key = normalize("NFD", normalize("NFD", site).casefold())
        if not site or not site.isprintable() or key in seen:
            raise ValueError(f"line {reader.line_num}: site must be printable, unique and nonempty")
        seen.add(key)
        for field in FIELDS[1:]:
            try:
                version(record[field])
            except ValueError as exc:
                raise ValueError(f"line {reader.line_num} ({field}): {exc}") from exc
        yield record
    if not seen:
        raise ValueError("inventory has no sites")


def gaps(site, minimum):
    return [
        field for field in FIELDS[1:]
        if version(site[field]) < version(minimum[field])
    ]


def compare(stream, current, proposed):
    transitions = {
        (True, False): "lost",
        (False, False): "below",
        (False, True): "gained",
        (True, True): "kept",
    }
    rows = []
    for site in inventory(stream):
        before = gaps(site, current)
        after = gaps(site, proposed)
        status = transitions[not before, not after]
        rows.append({**site, "status": status, "below_current": before, "below_proposed": after})
    counts = Counter(row["status"] for row in rows)
    return {
        "current": current,
        "proposed": proposed,
        "counts": {key: counts[key] for key in STATES},
        "sites": rows,
    }


def report(result):
    target = result["proposed"]
    print("  ".join(f"{key.upper()} {value}" for key, value in result["counts"].items()))
    labels = {"wordpress": "WordPress", "php": "PHP"}
    for site in result["sites"]:
        needs = ", ".join(
            f"{labels[key]} {site[key]} < {target[key]}" for key in site["below_proposed"]
        )
        print(f"{site['status'].upper():6} {site['site']}  {needs or 'Meets proposed minimums'}")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--csv", type=Path, help="UTF-8 file with site,wordpress,php columns")
    source.add_argument("--demo", action="store_true", help="use four fictional sites")
    for name in ("current", "proposed"):
        parser.add_argument("--" + name, nargs=2, required=True, metavar=("WORDPRESS", "PHP"))
    parser.add_argument("--json", action="store_true", help="write the complete matrix as JSON")
    parser.add_argument("--fail-on-loss", action="store_true", help="exit 1 if any site loses support")
    args = parser.parse_args(argv)
    try:
        for item in args.current + args.proposed:
            version(item)
        current = dict(zip(FIELDS[1:], args.current))
        proposed = dict(zip(FIELDS[1:], args.proposed))
        with (io.StringIO(DEMO) if args.demo else args.csv.open(encoding="utf-8-sig", newline="")) as stream:
            result = compare(stream, current, proposed)
    except (csv.Error, OSError, ValueError) as exc:
        parser.error(str(exc))
    if args.json:
        print(json.dumps(result, indent=2))
    else:
        report(result)
    return 1 if args.fail_on_loss and result["counts"]["lost"] else 0


if __name__ == "__main__":
    # Keep redirected reports complete on consoles that cannot encode a site name.
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="backslashreplace")
    sys.exit(main())
