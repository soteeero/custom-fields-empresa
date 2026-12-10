"""Alert action: one pass of the custom fields autofill, inside Splunk.

Splunk runs it as `custom_fields_autofill.py --execute` with a JSON payload on stdin. The session key in
the payload belongs to the owner of the scheduled search (the service user), so the pass has exactly the
permissions of the custom_fields_autofill role. No token or password is stored by the app.
"""
import json
import logging
import os
import re
import sys
from urllib.parse import urlparse

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import preencher_custom_fields as pcf  # noqa: E402

LOCAL = {"127.0.0.1", "localhost", "::1"}


def configurar_log():
    destino = os.path.join(os.environ.get("SPLUNK_HOME", "."), "var", "log", "splunk", "custom_fields_autofill.log")
    erros = logging.StreamHandler(sys.stderr)   # Splunk logs every stderr line as ERROR: send only problems
    erros.setLevel(logging.WARNING)
    handlers = [erros]
    try:
        handlers.append(logging.FileHandler(destino, encoding="utf-8"))
    except OSError:
        pass
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s", handlers=handlers)


def main():
    if len(sys.argv) < 2 or sys.argv[1] != "--execute":
        sys.exit("Run by Splunk as an alert action (--execute).")
    configurar_log()
    log = logging.getLogger("custom_fields")
    payload = json.loads(sys.stdin.read())
    cfg = payload.get("configuration") or {}
    try:
        mapa = pcf.validar_mapa(json.loads(cfg.get("mapa") or "{}"))
    except (ValueError, SystemExit) as e:
        log.error("invalid map in the alert action configuration: %s", e)
        sys.exit(2)
    janela = cfg.get("janela") or "-30d"
    if not re.fullmatch(r"-\d{1,4}[mhd]", janela):
        log.error("invalid janela %r (use -30d, -12h or -90m)", janela)
        sys.exit(2)
    uri = payload.get("server_uri") or "https://127.0.0.1:8089"
    # The connection goes to the local splunkd that started this script. Its certificate is usually the
    # default one, without the hostname 127.0.0.1, so it is not verified on the loopback address only.
    local = (urlparse(uri).hostname or "") in LOCAL
    sp = pcf.Splunk(uri, payload["session_key"], inseguro=local, esquema="Splunk")
    try:
        quem = json.loads(sp.chamar("/services/authentication/current-context?output_mode=json"))
        usuario = quem["entry"][0]["content"]["username"]
    except (RuntimeError, OSError, KeyError, ValueError):
        usuario = "?"
    log.info("custom_fields_autofill %s running as %s; fields: %s", pcf.VERSAO, usuario, ", ".join(mapa))
    try:
        pcf.uma_passada(sp, mapa, False, janela)
    except (RuntimeError, OSError) as e:
        log.error("%s", e)
        sys.exit(3)


if __name__ == "__main__":
    main()
