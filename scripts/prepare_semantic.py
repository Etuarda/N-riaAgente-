"""Download only pinned public model artifacts; verify SHA-256; never submit user data."""

from pathlib import Path
import argparse, urllib.request, os, tempfile
from app.collections import COLLECTIONS
from app.semantic import (
    MODEL_REVISION,
    MODEL_ID,
    MODEL_FILES,
    model_dir,
    sha256_file,
    build_local_index,
    build_pg_index,
    index_ready,
)


def prepare_model():
    target = model_dir()
    target.mkdir(parents=True, exist_ok=True)
    for name, (remote, expected) in MODEL_FILES.items():
        dest = target / name
        if dest.exists() and sha256_file(dest) == expected:
            continue
        url = f"https://huggingface.co/{MODEL_ID}/resolve/{MODEL_REVISION}/{remote}"
        fd, temp = tempfile.mkstemp(prefix=".download-", dir=target)
        os.close(fd)
        try:
            with (
                urllib.request.urlopen(url, timeout=120) as response,
                open(temp, "wb") as f,
            ):
                while block := response.read(1024 * 1024):
                    f.write(block)
            if sha256_file(temp) != expected:
                raise RuntimeError("Download checksum mismatch.")
            Path(temp).replace(dest)
        finally:
            if Path(temp).exists():
                Path(temp).unlink()
    return target


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--pg", action="store_true")
    p.add_argument("--collection", choices=[*COLLECTIONS, "all"], default="sales")
    p.add_argument("--force-index", action="store_true")
    args = p.parse_args()
    prepare_model()
    for collection in tuple(COLLECTIONS) if args.collection == "all" else (args.collection,):
        if args.force_index or not index_ready(collection):
            print(collection, "Local index:", build_local_index(collection))
        else:
            print(collection, "Local index: verified")
        if args.pg:
            print(collection, "PostgreSQL index:", build_pg_index(collection=collection))
