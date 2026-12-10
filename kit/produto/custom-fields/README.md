# Preenchimento automático dos custom fields (ES 8)

Script que copia valores dos **findings** para os **custom fields** da **investigation** no Splunk Enterprise Security 8, que não faz isso sozinho. Versão 1.0.0, só com a biblioteca padrão do Python. Testada no laboratório em 9/12/2026: 20 testes unitários e gravação real em duas investigations.

A explicação técnica completa (arquitetura, permissões, riscos, testes) está no [documento técnico](../../docs/custom-fields-documento-tecnico.md).

## Arquivos

| Arquivo | O que é |
|---|---|
| `preencher_custom_fields.py` | O script: uma passada, `--listar` (simulação) ou `--continuo <segundos>` |
| `mapa-exemplo.json` | Mapa `custom field → campo do finding` do laboratório; copie e ajuste |
| `tests/test_validacao.py` | 20 testes da validação por tipo e do mapa (sem Splunk) |

## Como usar

Variáveis de ambiente (nunca em arquivo):

| Variável | Para quê |
|---|---|
| `SPLUNK_URL` | `https://<search head do ES>:8089` (obrigatória) |
| `SPLUNK_TOKEN` | Token do usuário de serviço com o papel mínimo (obrigatória) |
| `SPLUNK_CA` | Arquivo `.pem` da CA do certificado do Splunk (opcional) |
| `SPLUNK_INSECURE=1` | Só laboratório: não confere o certificado |

```powershell
python preencher_custom_fields.py --mapa mapa.json --listar                       # simula, não grava
python preencher_custom_fields.py --mapa mapa.json                                # uma passada
python preencher_custom_fields.py --mapa mapa.json --continuo 60 --log cf.log     # serviço
```

Testes: `python tests/test_validacao.py`.

## Regras do preenchimento

- Só preenche campos **vazios**; nunca sobrescreve o analista.
- Valida pelo tipo do custom field (opção da lista, número, IP, Alpha, Alphanumeric). Valor que não serve é ignorado e registrado.
- Campos fora do mapa (por exemplo `falso_positivo`) ficam para o analista.
- Lê todas as investigations abertas, em páginas de 100 (o máximo da API).
