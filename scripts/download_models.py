import json
from hashlib import sha256
from pathlib import Path
from urllib.request import urlretrieve

ROOT = Path(__file__).resolve().parent.parent
MANIFEST_PATH = ROOT / "models" / "manifest.json"
MODELS_DIR = ROOT / "models"


def file_sha256(path: Path) -> str:
    digest = sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65_536), b""):
            digest.update(chunk)
    return digest.hexdigest()


def main() -> None:
    manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    for category, entries in manifest.get("models", {}).items():
        for name, spec in entries.items():
            dest = MODELS_DIR / spec["filename"]
            dest.parent.mkdir(parents=True, exist_ok=True)
            if not dest.exists():
                print(f"[{category}] Descargando {name} -> {dest.relative_to(ROOT)}")
                urlretrieve(spec["url"], dest)
            else:
                print(f"[{category}] Ya existe: {dest.relative_to(ROOT)}")

            actual_hash = file_sha256(dest)
            expected_hash = spec.get("sha256")
            if expected_hash and actual_hash != expected_hash:
                raise RuntimeError(
                    f"Hash inválido para {name}: esperado {expected_hash}, real {actual_hash}"
                )
            print(f"  SHA-256: {actual_hash}")


if __name__ == "__main__":
    main()
