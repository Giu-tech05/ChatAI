from __future__ import annotations

import subprocess
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SENSITIVE_NAME_PARTS = (
    ".env",
    "credentials.json",
    "service-account",
    "id_rsa",
    "id_ed25519",
)
SENSITIVE_SUFFIXES = (
    ".db",
    ".db-shm",
    ".db-wal",
    ".sqlite",
    ".sqlite3",
    ".pem",
    ".key",
    ".p12",
    ".pfx",
)
SENSITIVE_DIRECTORIES = {
    "secrets",
    ".venv",
    "venv",
    "node_modules",
    "document_storage",
    "uploads",
    "__pycache__",
    ".pytest_cache",
}


def git(*arguments: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", *arguments],
        cwd=ROOT,
        check=False,
        capture_output=True,
        text=True,
    )


def is_sensitive_path(path: str) -> bool:
    normalized = path.replace("\\", "/").lower()
    parts = normalized.split("/")
    name = parts[-1]
    if name == ".env.example":
        return False
    if any(part in SENSITIVE_DIRECTORIES for part in parts):
        return True
    if any(part.startswith(token) for part in parts for token in SENSITIVE_NAME_PARTS):
        return True
    return name.endswith(SENSITIVE_SUFFIXES)


def main() -> int:
    root_result = git("rev-parse", "--show-toplevel")
    if root_result.returncode != 0:
        print("Run this check inside the ChatAI Git repository.", file=sys.stderr)
        return 2
    if Path(root_result.stdout.strip()).resolve() != ROOT:
        print("The Git repository root does not match the ChatAI project root.", file=sys.stderr)
        return 2

    tracked = git("ls-files", "-z")
    untracked = git("ls-files", "--others", "--exclude-standard", "-z")
    if tracked.returncode != 0 or untracked.returncode != 0:
        print("Could not inspect Git file paths.", file=sys.stderr)
        return 2

    paths = {
        entry
        for result in (tracked, untracked)
        for entry in result.stdout.split("\0")
        if entry
    }
    unsafe_paths = sorted(path for path in paths if is_sensitive_path(path))
    if unsafe_paths:
        print(
            "Sensitive or generated paths must not be tracked:\n"
            + "\n".join(f"  {path}" for path in unsafe_paths),
            file=sys.stderr,
        )
        return 1

    for path in (".env", "backend/.env", "frontend/.env.local"):
        result = git("check-ignore", "--no-index", "--quiet", "--", path)
        if result.returncode != 0:
            print(f"Required ignore rule is missing for {path}.", file=sys.stderr)
            return 1

    sample = git("check-ignore", "--no-index", "--quiet", "--", ".env.example")
    if sample.returncode == 0:
        print(".env.example must remain committable and contain placeholders only.", file=sys.stderr)
        return 1

    example_path = ROOT / ".env.example"
    secret_keys = {
        "CHATIA_POSTGRES_PASSWORD",
        "CHATIA_JWT_SECRET",
        "CHATIA_ADMIN_PASSWORD",
        "CHATIA_AI_API_KEY",
    }
    configured_secret_keys = {
        line.partition("=")[0].strip()
        for line in example_path.read_text(encoding="utf-8").splitlines()
        if "=" in line and line.partition("=")[0].strip() in secret_keys
        and line.partition("=")[2].strip()
    }
    if configured_secret_keys:
        print(
            ".env.example must not contain non-empty secret values.",
            file=sys.stderr,
        )
        return 1

    print("Repository file-path safety checks passed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
