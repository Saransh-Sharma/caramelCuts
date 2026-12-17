"""Provision only locally scored, checksum-pinned inference dependencies."""
from pathlib import Path
import hashlib
import subprocess
import tarfile

ROOT = Path(__file__).resolve().parents[2]
CACHE = ROOT / ".cache/raters"
WHISPER = "https://huggingface.co/mlx-community/whisper-large-v3-turbo/resolve/a4aaeec0636e6fef84abdcbe3544cb2bf7e9f6fb/"
ECAPA = "https://huggingface.co/speechbrain/spkrec-ecapa-voxceleb/resolve/0f99f2d0ebe89ac095bcc5903c4dd8f72b367286/"
UTMOS = "ed25eacbfa42b99156c36ebec67a733b5dbb9b79"
ASSETS = {
    "whisper/config.json": (WHISPER + "config.json", "b34fc29e4e11e0a25e812775dd67f4dd16fc2c8eb43d28ae25ff7d660ecb6379"),
    "whisper/weights.safetensors": (WHISPER + "weights.safetensors", "951ed3fc1203e6a62467abb2144a96ce7eafca8fa77e3704fdb8635ff3e7f8a6"),
    "ecapa/embedding_model.ckpt": (ECAPA + "embedding_model.ckpt", "0575cb64845e6b9a10db9bcb74d5ac32b326b8dc90352671d345e2ee3d0126a2"),
    "utmos/src.tar.gz": ("https://codeload.github.com/tarepan/SpeechMOS/tar.gz/" + UTMOS, "00f5b55c4d2213639f6012aad6b212fc4aeba2e2aab5cbc6473eb0a09e229808"),
    "utmos/utmos22_strong_step7459_v1.pt": ("https://github.com/tarepan/SpeechMOS/releases/download/v1.0.0/utmos22_strong_step7459_v1.pt", "38aa51ab79e2a4e09a1449758a4b37e9cbb2e8235a49662a732d33a9ba1e9bff"),
}
GRADIUM = ("https://huggingface.co/datasets/hf-audio/gradium-hard-sentences-202610/resolve/2911a3d7e55a5b069ff279091ec9691e22aec9da/tts/en-00000-of-00001.parquet", "5a7da31c2ce82cc450bdfbaa718804b2b9dd7bf91c37d0d6c00d67e581bc60c3")


def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def fetch(name, url, sha):
    path = CACHE / name
    path.parent.mkdir(exist_ok=True, parents=True)
    if not path.is_file() or digest(path) != sha:
        tmp = path.with_suffix(path.suffix + ".part")
        subprocess.run(["curl", "-fsSL", "--retry", "4", "--retry-all-errors", "--max-time", "1200", url, "-o", str(tmp)], check=True)
        if digest(tmp) != sha:
            raise ValueError(f"Checksum mismatch on {name}")
        tmp.replace(path)
    print(f"Verified {name}")
    return path


if __name__ == "__main__":
    for filename, specs in ASSETS.items():
        fetch(filename, *specs)
    # Import the reviewed, pinned model implementation instead of executing Hub code.
    with tarfile.open(CACHE / "utmos/src.tar.gz") as src:
        for member in src:
            rel = Path(member.name).relative_to("SpeechMOS-" + UTMOS)
            if member.isfile() and (rel == Path("LICENSE") or rel.parts[0] == "speechmos" and rel.suffix == ".py"):
                dest = CACHE / "utmos" / rel
                dest.parent.mkdir(parents=True, exist_ok=True)
                dest.write_bytes(src.extractfile(member).read())
