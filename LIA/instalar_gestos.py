"""Instala uma vez os recursos locais usados pelo painel de gestos."""
import base64
import hashlib
import io
import json
from pathlib import Path
import shutil
import tarfile
import tempfile
from urllib.request import urlopen

VERSION = "0.10.22-rc.20250304"
MODEL_URL = "https://storage.googleapis.com/mediapipe-models/hand_landmarker/hand_landmarker/float16/1/hand_landmarker.task"
TARGET = Path(__file__).resolve().parent / "static" / "gesture-assets"


def install():
    if (TARGET / "ready").is_file():
        print("Recursos de gestos já instalados.")
        return
    with tempfile.TemporaryDirectory(dir=TARGET.parent) as temp:
        stage = Path(temp) / "gesture-assets"
        stage.mkdir()
        with urlopen("https://registry.npmjs.org/@mediapipe/tasks-vision/" + VERSION, timeout=30) as reply:
            dist = json.load(reply)["dist"]
        with urlopen(dist["tarball"], timeout=90) as reply:
            data = reply.read()
        digest = "sha512-" + base64.b64encode(hashlib.sha512(data).digest()).decode()
        if digest != dist["integrity"]:
            raise ValueError("Pacote recebido com assinatura de integridade divergente.")
        with tarfile.open(fileobj=io.BytesIO(data), mode="r:gz") as archive:
            for member in archive:
                path = Path(member.name)
                if not member.isfile() or path.parent not in (Path("package"), Path("package/wasm")):
                    continue
                if path.name != "vision_bundle.mjs" and not (path.parent.name == "wasm" and path.suffix in (".js",".wasm")):
                    continue
                target = stage / path.relative_to("package")
                target.parent.mkdir(exist_ok=True)
                with archive.extractfile(member) as source, target.open("wb") as dest:
                    shutil.copyfileobj(source, dest)
        for name in ("vision_bundle.mjs","wasm/vision_wasm_internal.js","wasm/vision_wasm_internal.wasm"):
            if not (stage / name).is_file():
                raise ValueError("Recurso ausente: " + name)
        with urlopen(MODEL_URL, timeout=90) as source, (stage/"hand_landmarker.task").open("wb") as dest:
            shutil.copyfileobj(source, dest)
        (stage/"ready").write_text(VERSION)
        stage.rename(TARGET)
    print("Gestos instalados. Abra a câmera na LIA.")


if __name__ == "__main__":
    try:
        install()
    except (OSError, ValueError, tarfile.TarError) as exc:
        raise SystemExit(f"Não foi possível instalar os gestos. Confira a conexão e tente novamente. {exc}")
