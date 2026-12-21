"""Compare the local guides with a Work Vocabulary commit or import a reviewed revision."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from continuity_concentrator import vocabulary as vocab
from continuity_concentrator.guidance import check_rules


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("checkout", type=Path, help="Local Git checkout of mait2355n/work-vocabulary")
    parser.add_argument("--update", metavar="COMMIT", help="Replace the two guides and pin a full commit")
    args = parser.parse_args()
    directory = vocab.DIRECTORY
    commit = args.update if args.update is not None else vocab.load()[0]["commit"]
    if not re.fullmatch(r"[0-9a-f]{40}", commit):
        parser.error("Use a full lowercase Git commit ID.")

    def git(*cmd: str) -> bytes:
        return subprocess.check_output(["git", "--no-replace-objects", "-C", str(args.checkout), *cmd])

    if git("rev-parse", "--verify", commit + "^{commit}").decode().strip() != commit:
        raise SystemExit("Not a commit")
    blobs = {name: git("show", f"{commit}:guide/{name}") for name in vocab.FILES}
    version, entries, cases = vocab.decode(blobs)
    check_rules(entries, cases)
    lock = vocab.lock_for(commit, blobs, version)
    if args.update:
        # Publish the lock last. Readers reject an interrupted or mixed snapshot.
        with tempfile.TemporaryDirectory(dir=directory) as temp:
            stage = Path(temp)
            for name, data in blobs.items():
                (stage / name).write_bytes(data)
            (stage / "lock.json").write_bytes((json.dumps(lock, indent=2) + "\n").encode())
            for name in (*vocab.FILES, "lock.json"):
                (stage / name).replace(directory / name)
    if any((directory / name).read_bytes() != data for name, data in blobs.items()):
        raise SystemExit("Bundled guides differ from the pinned commit.")
    if vocab.load()[0]["commit"] != commit:
        raise SystemExit("Unexpected revision.")
    print(f"Work Vocabulary {version} at {commit}: {len(entries)} terms, {len(cases)} examples")


if __name__ == "__main__":
    main()
