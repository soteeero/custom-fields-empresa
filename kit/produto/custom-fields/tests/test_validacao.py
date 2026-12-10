"""Testes da validação por tipo e do mapa (sem Splunk). Uso: python tests/test_validacao.py"""
import json
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import preencher_custom_fields as p  # noqa: E402

SEL = {"field_type": "Selection", "data_type": "Alpha", "selection_values": ["SOC Endpoint", "SOC Rede"]}
NUM = {"field_type": "Numeric", "data_type": "Numeric"}
IP = {"field_type": "Text", "data_type": "IP Address"}
ALPHA = {"field_type": "Text", "data_type": "Alpha"}
ALNUM = {"field_type": "Text", "data_type": "Alphanumeric"}
YESNO = {"field_type": "Yes/No", "data_type": "Alpha", "selection_values": ["Yes", "No"]}

CASOS = [
    (SEL, "soc endpoint", "SOC Endpoint"),
    (SEL, "SOC Inexistente", None),
    (YESNO, "yes", "Yes"),
    (NUM, "80", "80"),
    (NUM, "80.0", "80"),
    (NUM, "7.5", "7.5"),
    (NUM, "abc", None),
    (NUM, "nan", None),
    (IP, "10.0.0.5", "10.0.0.5"),
    (IP, "10.0.0.999", None),
    (IP, "::1", "::1"),
    (ALPHA, "Conta de usuario", "Conta de usuario"),
    (ALPHA, "lab-009", None),
    (ALNUM, "lab-009", "lab-009"),
    (ALNUM, "x;| delete", None),
    (SEL, "", None),
    (SEL, None, None),
    (NUM, ["90", "10"], "90"),
]


def main():
    falhas = 0
    for definicao, entrada, esperado in CASOS:
        obtido = p.valor_valido(definicao, entrada)
        if obtido != esperado:
            falhas += 1
            print(f"FALHOU {definicao['data_type']} {entrada!r}: {obtido!r} != {esperado!r}")
    with tempfile.TemporaryDirectory() as d:
        bom = Path(d, "bom.json")
        bom.write_text(json.dumps({"_comentario": "x", "team": "team", "id_alerta": "alert_id"}), encoding="utf-8")
        if p.carregar_mapa(bom) != {"team": "team", "id_alerta": "alert_id"}:
            falhas += 1
            print("FALHOU mapa válido")
        ruim = Path(d, "ruim.json")
        ruim.write_text(json.dumps({"team": "team | delete"}), encoding="utf-8")
        try:
            p.carregar_mapa(ruim)
            falhas += 1
            print("FALHOU mapa com injeção aceito")
        except SystemExit:
            pass
    total = len(CASOS) + 2
    print(f"{total - falhas} de {total} casos ok")
    sys.exit(1 if falhas else 0)


if __name__ == "__main__":
    main()
