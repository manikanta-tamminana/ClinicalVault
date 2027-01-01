"""Fail on unresolved Python dependency licenses and emit only package totals."""

from __future__ import annotations

import json
import subprocess
import sys


def main() -> None:
    output = subprocess.check_output(
        [sys.executable, "-m", "piplicenses", "--format=json"], text=True
    )
    packages = json.loads(output)
    unresolved = [
        package.get("Name", "unknown")
        for package in packages
        if not package.get("License")
        or any(
            token in package["License"].strip().upper()
            for token in ("UNKNOWN", "UNLICENSED", "NONE")
        )
    ]
    print(
        {"dependency_packages_checked": len(packages), "unresolved_license_count": len(unresolved)}
    )
    if unresolved:
        print({"packages_requiring_manual_review": unresolved})
        raise SystemExit(1)


if __name__ == "__main__":
    main()
