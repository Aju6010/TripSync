"""Download and verify the pinned local place-ranking model."""

import sys
from pathlib import Path
from tempfile import NamedTemporaryFile
from urllib.request import urlopen

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.place_model import MODEL_FILES, MODEL_REPOSITORY, MODEL_REVISION, model_directory, verified_artifact


def main() -> None:
    load_dotenv(ROOT / ".env")
    directory = model_directory()
    directory.mkdir(parents=True, exist_ok=True)
    for remote_path, (size, digest) in MODEL_FILES.items():
        target = directory / Path(remote_path).name
        if verified_artifact(target, size, digest):
            continue
        url = f"https://huggingface.co/{MODEL_REPOSITORY}/resolve/{MODEL_REVISION}/{remote_path}?download=true"
        print(f"Downloading {target.name}…", flush=True)
        with NamedTemporaryFile(dir=directory, delete=False) as output:
            staged = Path(output.name)
        try:
            with urlopen(url, timeout=60) as response, staged.open("wb") as output:
                remaining = size
                while chunk := response.read(min(256 * 1024, remaining + 1)):
                    remaining -= len(chunk)
                    if remaining < 0:
                        raise ValueError("Model download exceeded the expected size.")
                    output.write(chunk)
            if not verified_artifact(staged, size, digest):
                raise ValueError(f"Model download failed verification: {target.name}")
            staged.replace(target)
        finally:
            staged.unlink(missing_ok=True)
    print(f"Local place model is ready: {directory}")


if __name__ == "__main__":
    main()
