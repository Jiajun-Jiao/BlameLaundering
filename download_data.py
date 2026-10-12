"""Download the two public benchmarks into datasets/ and check their SHA-256.

  python download_data.py

The traces belong to their authors and are not part of this repository.
"""
import hashlib
from pathlib import Path
import urllib.request

HUB = "https://huggingface.co/datasets"
FILES = {
    # Who&When Pro, text split
    "whowhen_pro_text.jsonl": (
        f"{HUB}/Leoxx/whowhen_pro/resolve/0bd196c8a040841c4ae167ab33cc8151de246f1f/data/text.jsonl",
        "51403bfd1b6570d0a9f8e62d25a50aa62504cb1264c33a3627ead893b7e2dd51"),
    # Who&When, algorithm-generated systems
    "whowhen_algorithm_generated.parquet": (
        f"{HUB}/Kevin355/Who_and_When/resolve/59b9fcba1aaed7bbf206b5f4d3c68b8face2f49c/Algorithm-Generated.parquet",
        "1d1720f4a8416ee0ed64bc13fa3f75655891e760a917924a071deac443133cf8"),
}


def sha256(path):
    digest = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def main():
    folder = Path(__file__).resolve().parent / "datasets"
    folder.mkdir(exist_ok=True)
    for name, (url, expected) in FILES.items():
        path = folder / name
        if not path.exists():
            print(f"downloading {name}")
            part = path.with_name(name + ".part")
            try:
                urllib.request.urlretrieve(url, part)
            except OSError as error:
                raise SystemExit(f"Could not download {url}: {error}")
            part.rename(path)
        if sha256(path) != expected:
            raise SystemExit(f"{path} does not have the expected SHA-256. Delete it and run again.")
        print(f"{name}: ok")


if __name__ == "__main__":
    main()
