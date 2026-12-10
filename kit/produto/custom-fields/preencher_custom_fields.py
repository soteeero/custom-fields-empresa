"""Preenche os custom fields das investigations do Splunk ES 8 a partir dos findings ligados.

O ES 8.8 não copia sozinho os valores do finding para os custom fields da investigation. Este
script faz isso: para cada investigation aberta com algum campo do mapa vazio, lê os findings
ligados no índice notable, valida o valor pelo tipo do custom field e grava na investigation.

Regras:
- só preenche campos VAZIOS: nunca sobrescreve o que um analista escolheu;
- valida pelo tipo do campo (opção da lista, número, IP, Alpha, Alphanumeric); valor que não
  serve é ignorado e registrado no log;
- campos fora do mapa (ex.: falso_positivo) ficam para o analista.

Configuração (variáveis de ambiente; nada de segredo em arquivo):
    SPLUNK_URL     obrigatória, ex.: https://<search head do ES>:8089
    SPLUNK_TOKEN   token do usuário de serviço (papel mínimo, ver README.md)
    SPLUNK_CA      opcional: arquivo .pem da CA que assina o certificado do Splunk
    SPLUNK_INSECURE=1  só em laboratório: não verifica o certificado

Uso:
    python preencher_custom_fields.py --mapa mapa.json            # uma passada
    python preencher_custom_fields.py --mapa mapa.json --listar   # só mostra o que faria
    python preencher_custom_fields.py --mapa mapa.json --continuo 60

Só usa a biblioteca padrão do Python 3.9+.
"""
import argparse
import ipaddress
import json
import logging
import os
import re
import ssl
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

VERSAO = "1.1.0"
MC = "/servicesNS/nobody/missioncontrol"
INVESTIGATIONS = MC + "/public/v2/investigations"     # API pública (leitura)
CUSTOMFIELDS = MC + "/v1/customfields"                # definição dos campos (tipo, opções)
INCIDENT = MC + "/v1/incidents/{guid}"                # gravação: a mesma chamada da tela do ES
EXPORT = "/servicesNS/nobody/SplunkEnterpriseSecuritySuite/search/jobs/export"
POR_PAGINA = 100                                      # máximo aceito pela API (MC_0217)
GUID = re.compile(r"[0-9a-fA-F-]{36}")
NOME_CAMPO = re.compile(r"[A-Za-z_][A-Za-z0-9_]{0,63}")
FECHADAS = ("closed", "resolved")

log = logging.getLogger("custom_fields")


class Splunk:
    def __init__(self, url, token, ca=None, inseguro=False, timeout=120, esquema="Bearer"):
        """esquema: "Bearer" para token de autenticação; "Splunk" para a chave de sessão que o
        Splunk entrega ao app (ação de alerta)."""
        if not url.startswith("https://"):
            raise SystemExit("SPLUNK_URL precisa começar com https://")
        self.url, self.token, self.timeout, self.esquema = url.rstrip("/"), token, timeout, esquema
        self.ctx = ssl.create_default_context(cafile=ca) if ca else ssl.create_default_context()
        if inseguro:
            self.ctx.check_hostname = False
            self.ctx.verify_mode = ssl.CERT_NONE

    def chamar(self, caminho, dados=None, metodo=None, corpo_json=None):
        cab = {"Authorization": f"{self.esquema} {self.token}"}
        corpo = None
        if corpo_json is not None:
            corpo = json.dumps(corpo_json).encode()
            cab["Content-Type"] = "application/json"
        elif dados is not None:
            corpo = urllib.parse.urlencode(dados).encode()
        req = urllib.request.Request(self.url + caminho, data=corpo, method=metodo, headers=cab)
        try:
            with urllib.request.urlopen(req, context=self.ctx, timeout=self.timeout) as r:
                return r.read().decode("utf-8", "replace")
        except urllib.error.HTTPError as e:
            detalhe = e.read().decode("utf-8", "replace")[:300]
            raise RuntimeError(f"HTTP {e.code} em {caminho.split('?')[0]}: {detalhe}") from None


def carregar_mapa(caminho):
    """{custom field: campo do finding}, validado."""
    with open(caminho, encoding="utf-8") as f:
        return validar_mapa(json.load(f))


def validar_mapa(mapa):
    """Confere o mapa já carregado (do arquivo ou da configuração do app)."""
    if not isinstance(mapa, dict) or not mapa:
        raise SystemExit("O mapa precisa ser um objeto JSON {custom_field: campo_do_finding}.")
    for k, v in mapa.items():
        if k.startswith("_"):
            continue
        if not (isinstance(v, str) and NOME_CAMPO.fullmatch(k) and NOME_CAMPO.fullmatch(v)):
            raise SystemExit(f"Entrada inválida no mapa: {k!r}: {v!r}")
    return {k: v for k, v in mapa.items() if not k.startswith("_")}


def valor_valido(definicao, v):
    """Converte e valida o valor conforme o tipo do custom field. Devolve None se não servir."""
    if v is None or str(v).strip() == "":
        return None
    if isinstance(v, list):          # campo multivalorado no finding: usa o primeiro valor
        v = v[0] if v else ""
    v = str(v).strip()
    opcoes = definicao.get("selection_values") or []
    if opcoes:                       # Selection, Yes/No, True/False
        return next((o for o in opcoes if o.lower() == v.lower()), None)
    if definicao.get("field_type") == "Numeric" or definicao.get("data_type") == "Numeric":
        try:
            n = float(v)
        except ValueError:
            return None
        if n != n or n in (float("inf"), float("-inf")):
            return None
        return str(int(n)) if n.is_integer() else str(n)
    if definicao.get("data_type") == "IP Address":
        try:
            return str(ipaddress.ip_address(v))
        except ValueError:
            return None
    if definicao.get("data_type") == "Alpha" and not re.fullmatch(r"[A-Za-zÀ-ÿ ]+", v):
        return None
    if definicao.get("data_type") == "Alphanumeric" and not re.fullmatch(r"[A-Za-z0-9À-ÿ _.:@-]+", v):
        return None
    return v[:200]


def definicoes(sp, mapa):
    itens = json.loads(sp.chamar(CUSTOMFIELDS))["items"]
    defs = {c["name"]: c for c in itens if c["name"] in mapa}
    faltando = sorted(set(mapa) - set(defs))
    if faltando:
        log.warning("custom fields do mapa que não existem no ES: %s", ", ".join(faltando))
    return defs


def investigations_abertas(sp, campos):
    """Todas as investigations abertas com algum campo do mapa vazio (pagina de 100 em 100)."""
    abertas, offset = [], 0
    while True:
        pagina = json.loads(sp.chamar(f"{INVESTIGATIONS}?limit={POR_PAGINA}&offset={offset}"))
        for i in pagina:
            status = (i.get("status_name") or "").lower()
            atuais = i.get("custom_fields") or {}
            if status not in FECHADAS and any(not atuais.get(c) for c in campos):
                abertas.append(i)
        if len(pagina) < POR_PAGINA:
            return abertas
        offset += POR_PAGINA


def valores_dos_findings(sp, investigations, campos_finding, janela):
    """{guid do finding: {campo: valor}} lido do índice notable (a API de findings não traz esses campos)."""
    guids = sorted({g for i in investigations for g in (i.get("findings") or {}).get("incident_ids", [])
                    if GUID.fullmatch(g)})
    por_guid = {}
    for k in range(0, len(guids), 200):          # buscas de até 200 findings
        filtro = " OR ".join(f'guid="{g}"' for g in guids[k:k + 200])
        spl = (f"search index=notable earliest={janela} | `get_event_id` "
               '| eval guid=mvindex(split(event_id, "@@"), 0) '
               f"| search {filtro} | dedup guid | table guid " + " ".join(campos_finding))
        texto = sp.chamar(EXPORT, {"search": spl, "output_mode": "json"})
        for linha in texto.splitlines():
            try:
                r = json.loads(linha).get("result")
            except json.JSONDecodeError:
                continue
            if r and r.get("guid"):
                por_guid[r["guid"]] = {c: r[c] for c in campos_finding if r.get(c)}
    return por_guid


def uma_passada(sp, mapa, listar=False, janela="-30d"):
    defs = definicoes(sp, mapa)
    campos = tuple(defs)
    if not campos:
        log.error("nenhum custom field do mapa existe no ES; nada a fazer")
        return 0
    abertas = investigations_abertas(sp, campos)
    por_guid = valores_dos_findings(sp, abertas, sorted({mapa[c] for c in campos}), janela)
    alteradas = 0
    for i in abertas:
        atuais = i.get("custom_fields") or {}
        valores = {}
        for g in (i.get("findings") or {}).get("incident_ids", []):
            for c, v in por_guid.get(g, {}).items():
                valores.setdefault(c, v)          # o primeiro finding que traz o valor ganha
        novos = {}
        for c in campos:
            if atuais.get(c):
                continue
            v = valores.get(mapa[c])
            ok = valor_valido(defs[c], v)
            if ok is not None:
                novos[c] = ok
            elif v:
                log.info("%s: valor %r não serve para %s (%s/%s); ignorado", i["investigation_id"], v, c,
                         defs[c].get("field_type"), defs[c].get("data_type"))
        if not novos:
            continue
        resumo = {k: v for k, v in atuais.items() if v}
        resumo.update(novos)
        log.info("%s %s: %s", "(listar)" if listar else "gravando", i["investigation_id"], novos)
        if not listar:
            sp.chamar(INCIDENT.format(guid=i["investigation_guid"]), metodo="POST", corpo_json={"summary": resumo})
            alteradas += 1
    log.info("passada concluída: %d abertas com campo vazio, %d atualizadas%s", len(abertas), alteradas,
             " (só listagem)" if listar else "")
    return alteradas


def main():
    ap = argparse.ArgumentParser(description="Preenche os custom fields das investigations do ES.")
    ap.add_argument("--mapa", required=True, help="JSON {custom_field: campo_do_finding}")
    ap.add_argument("--listar", action="store_true", help="só mostra o que faria, sem gravar")
    ap.add_argument("--continuo", type=int, metavar="SEGUNDOS", help="repete (mínimo 30 s)")
    ap.add_argument("--janela", default="-30d", help="até quando buscar os findings no notable (padrão -30d)")
    ap.add_argument("--log", help="arquivo de log (padrão: só na tela)")
    a = ap.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s",
                        handlers=[logging.FileHandler(a.log, encoding="utf-8")] if a.log else None)
    if not re.fullmatch(r"-\d{1,4}[mhd]", a.janela):
        raise SystemExit("--janela no formato -30d, -12h ou -90m")
    url, token = os.environ.get("SPLUNK_URL", ""), os.environ.get("SPLUNK_TOKEN", "")
    if not url or not token:
        raise SystemExit("Defina SPLUNK_URL e SPLUNK_TOKEN.")
    sp = Splunk(url, token, os.environ.get("SPLUNK_CA") or None, os.environ.get("SPLUNK_INSECURE") == "1")
    mapa = carregar_mapa(a.mapa)
    log.info("preencher_custom_fields %s; campos do mapa: %s", VERSAO, ", ".join(mapa))
    while True:
        try:
            uma_passada(sp, mapa, a.listar, a.janela)
        except (RuntimeError, OSError) as e:
            log.error("%s", e)
            if not a.continuo:
                sys.exit(1)
        if not a.continuo:
            return
        time.sleep(max(a.continuo, 30))


if __name__ == "__main__":
    main()
