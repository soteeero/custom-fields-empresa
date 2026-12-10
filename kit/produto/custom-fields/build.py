"""Gera o pacote do app Custom Fields Autofill (dist/custom_fields_autofill-<versão>.tgz, fora do Git).

    python produto/custom-fields/build.py

Copia o app e põe em bin/ o mesmo preencher_custom_fields.py da versão de linha de comando (uma só
fonte). Confere versões, sintaxe e fins de linha; permissões Unix 644/755.
"""
import configparser
import io
import py_compile
import re
import sys
import tarfile
import tempfile
from pathlib import Path

BASE = Path(__file__).resolve().parent
APP = BASE / "app" / "custom_fields_autofill"
NUCLEO = BASE / "preencher_custom_fields.py"
DIST = BASE / "dist"


def main():
    cp = configparser.RawConfigParser(strict=False)
    cp.read(APP / "default" / "app.conf", encoding="utf-8")
    versao = cp.get("id", "version")
    nucleo = NUCLEO.read_text(encoding="utf-8")
    v_nucleo = re.search(r'VERSAO = "([^"]+)"', nucleo).group(1)
    if len({versao, cp.get("launcher", "version"), v_nucleo}) != 1:
        sys.exit(f"Versões diferentes: app.conf {versao}, launcher {cp.get('launcher', 'version')}, script {v_nucleo}")
    arquivos = {p.relative_to(APP).as_posix(): p.read_bytes() for p in APP.rglob("*")
                if p.is_file() and "__pycache__" not in p.parts and p.parent.name != "local"}
    arquivos["bin/preencher_custom_fields.py"] = NUCLEO.read_bytes()
    for nome, dados in arquivos.items():
        if b"\r\n" in dados:
            sys.exit(f"CRLF em {nome} (use LF)")
        if nome.endswith(".py"):
            with tempfile.TemporaryDirectory() as tmp:
                f = Path(tmp) / "x.py"
                f.write_bytes(dados)
                py_compile.compile(str(f), doraise=True)
    DIST.mkdir(exist_ok=True)
    saida = DIST / f"custom_fields_autofill-{versao}.tgz"
    with tarfile.open(saida, "w:gz") as tar:
        pastas = sorted({"/".join(n.split("/")[:i]) for n in arquivos for i in range(1, n.count("/") + 1)})
        for d in ["", *pastas]:
            ti = tarfile.TarInfo(("custom_fields_autofill/" + d).rstrip("/"))
            ti.type, ti.mode = tarfile.DIRTYPE, 0o755
            tar.addfile(ti)
        for nome in sorted(arquivos):
            ti = tarfile.TarInfo("custom_fields_autofill/" + nome)
            ti.size, ti.mode = len(arquivos[nome]), 0o755 if nome.startswith("bin/") else 0o644
            tar.addfile(ti, io.BytesIO(arquivos[nome]))
    print(f"{saida} ({len(arquivos)} arquivos)")


if __name__ == "__main__":
    main()
