"""High-signal local scan for secrets and accidentally staged source data."""

from __future__ import annotations

import re
import subprocess
from pathlib import Path

PATTERNS = {
    "cloud_access_key": re.compile(r"AKIA[0-9A-Z]{16}"),
    "github_token": re.compile(r"gh[pousr]_[A-Za-z0-9]{20,}"),
    "private_key": re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----"),
    "populated_hmac_env": re.compile(r"CLINICALVAULT_HMAC_KEY=[A-Za-z0-9+/=_-]{32,}"),
}
FORBIDDEN_EXTENSIONS = {".csv", ".zip", ".sqlite", ".sqlite3", ".db"}


def repository_paths() -> list[Path]:
    output = subprocess.check_output(
        ["git", "ls-files", "--cached", "--others", "--exclude-standard", "-z"]
    )
    return [Path(item.decode()) for item in output.split(b"\0") if item]


def main() -> None:
    findings: list[str] = []
    paths = repository_paths()
    for path in paths:
        if path.suffix.lower() in FORBIDDEN_EXTENSIONS:
            findings.append(f"forbidden_data_asset:{path}")
            continue
        try:
            text = path.read_text(encoding="utf-8")
        except (UnicodeDecodeError, OSError):
            continue
        for label, pattern in PATTERNS.items():
            if pattern.search(text):
                findings.append(f"secret_pattern:{label}:{path}")
    print({"repository_files_scanned": len(paths), "security_findings": len(findings)})
    if findings:
        print({"finding_labels": findings})
        raise SystemExit(1)


if __name__ == "__main__":
    main()
