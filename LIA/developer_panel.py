import hashlib
import json
import os
import tempfile
import threading
from pathlib import Path

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field


class Project(BaseModel):
    name: str = Field(min_length=1, max_length=100)


class Source(BaseModel):
    name: str = Field(min_length=1, max_length=240)
    content: str = Field(max_length=500000)


class Edit(Source):
    revision: str | None = Field(default=None, max_length=64)


def developer_routes(work):
    router = APIRouter(prefix="/api")
    lock = threading.Lock()

    def location(name):
        parts = name.split("/")
        if any(part in ("", ".", "..") for part in parts) or "\\" in name or "\0" in name:
            raise HTTPException(400, "Caminho inválido.")
        path = work.joinpath(*parts)
        if path.resolve() != path or not path.is_relative_to(work):
            raise HTTPException(400, "Caminho inválido.")
        return path

    def file_data(path):
        if not path.is_file():
            raise HTTPException(404, "Arquivo não encontrado.")
        if path.stat().st_size > 500000:
            raise HTTPException(413, "Arquivo maior que 500 KB.")
        return path.read_bytes()

    @router.get("/projects")
    def projects():
        return sorted(p.name for p in work.iterdir() if not p.is_symlink() and p.is_dir())

    @router.post("/projects")
    def create(project: Project):
        name = project.name.strip()
        if "/" in name:
            raise HTTPException(400, "Use um nome de pasta para o projeto.")
        try:
            location(name).mkdir()
        except FileExistsError:
            raise HTTPException(409, "Já existe uma pasta ou arquivo com esse nome.")
        return {"name": name}

    @router.get("/files")
    def files():
        return sorted(p.relative_to(work).as_posix() for p in work.rglob("*")
                      if not p.is_symlink() and p.is_file() and not p.name.startswith(".lia-save-"))

    @router.get("/file")
    def read(name: str):
        data = file_data(location(name))
        try:
            return {"content": data.decode("utf-8"), "revision": hashlib.sha256(data).hexdigest()}
        except UnicodeError:
            raise HTTPException(400, "O editor aceita arquivos de texto UTF-8.")

    @router.post("/file")
    def save(edit: Edit):
        path = location(edit.name)
        data = edit.content.encode()
        if len(data) > 500000:
            raise HTTPException(413, "Arquivo maior que 500 KB.")
        with lock:
            if path.is_dir() or any(p.is_file() for p in path.parents if p.is_relative_to(work)):
                raise HTTPException(409, "Esse caminho conflita com uma pasta ou arquivo.")
            if edit.revision is not None:
                current = hashlib.sha256(file_data(path)).hexdigest() if path.exists() else ""
                if current != edit.revision:
                    raise HTTPException(409, "O arquivo já existe ou mudou. Abra a versão salva antes de sobrescrever.")
            path.parent.mkdir(parents=True, exist_ok=True)
            tmp = tempfile.NamedTemporaryFile(dir=path.parent, prefix=".lia-save-", delete=False)
            try:
                with tmp:
                    tmp.write(data)
                os.replace(tmp.name, path)
            finally:
                Path(tmp.name).unlink(missing_ok=True)
        return {"ok": True, "revision": hashlib.sha256(data).hexdigest()}

    @router.post("/code/check")
    def check(source: Source):
        suffix = Path(source.name).suffix.lower()
        try:
            if suffix == ".py":
                compile(source.content, "<editor>", "exec", dont_inherit=True)
            elif suffix == ".json":
                json.loads(source.content)
            else:
                raise HTTPException(400, "A verificação local aceita arquivos .py e .json.")
        except (SyntaxError, json.JSONDecodeError) as error:
            return {"ok": False, "line": error.lineno, "message": error.msg}
        except (ValueError, RecursionError, OverflowError):
            return {"ok": False, "line": None, "message": "Conteúdo inválido ou complexo demais."}
        return {"ok": True}
    return router
