"""Retrieve the two pinned original GitHub ZIPs into an explicitly chosen directory."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
from tempfile import NamedTemporaryFile

MANIFEST = Path(__file__).resolve().parents[1] / "config/early-output-archives.json"


def verify(path, artifact):
    if path.stat().st_size != artifact["size_in_bytes"]:
        raise ValueError(f"Size mismatch for {artifact['name']}")
    with path.open("rb") as stream:
        digest = hashlib.sha256()
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    if "sha256:" + digest.hexdigest() != artifact["digest"]:
        raise ValueError(f"SHA-256 mismatch for {artifact['name']}")


def preserve(destination, verify_only):
    manifest = json.loads(MANIFEST.read_text())
    if not verify_only:
        destination.mkdir(parents=True, exist_ok=True)
    for artifact in manifest["artifacts"]:
        target = destination / f"{artifact['id']}-{artifact['name']}.zip"
        if not verify_only and not target.exists():
            endpoint = f"repos/{manifest['repository']}/actions/artifacts/{artifact['id']}/zip"
            with NamedTemporaryFile(dir=destination) as temp:
                # A failed redirect can include a signed URL in gh stderr.
                result = subprocess.run(["gh", "api", endpoint], stdout=temp, stderr=subprocess.DEVNULL)
                if result.returncode:
                    raise RuntimeError(f"Download failed for {artifact['id']} (gh exit {result.returncode}). "
                                       "Check Actions read access, expiry and artifact host connectivity.")
                temp.flush()
                verify(Path(temp.name), artifact)
                try:
                    os.link(temp.name, target)
                except FileExistsError:
                    pass  # A concurrent copy must also pass the read-back below.
        verify(target, artifact)
        print(f"Verified {target} {artifact['digest']}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination", type=Path)
    parser.add_argument("--verify-only", action="store_true", help="verify existing ZIPs offline")
    args = parser.parse_args()
    try:
        preserve(args.destination, args.verify_only)
    except (OSError, ValueError, RuntimeError) as exc:
        parser.exit(1, f"{exc}\n")
