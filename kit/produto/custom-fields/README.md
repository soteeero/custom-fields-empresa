# Preenchimento automático dos custom fields (ES 8)

Copia valores dos **findings** para os **custom fields** da **investigation** no Splunk Enterprise Security 8, que não faz isso sozinho. Versão 1.1.0, em duas formas com o mesmo código:

- **App do Splunk `custom_fields_autofill` (recomendado):** roda dentro do search head, a cada minuto, como o usuário de serviço dono da busca agendada. Não guarda token nem senha.
- **Script de linha de comando `preencher_custom_fields.py`:** para rodar fora do Splunk (servidor de automação) ou para testes, com o token do usuário de serviço.

**Testado no laboratório em 9/12/2026** (ES 8.8.0, Splunk 10.4.4): 20 testes unitários; papel mínimo validado capability por capability; o app preencheu os 7 campos da investigation nova ES-00024 até 36 segundos depois de ela ser criada. O app está instalado e ligado no laboratório.

A explicação técnica completa (cenários avaliados, arquitetura, permissões, riscos, testes) está no [documento técnico](../../docs/custom-fields-documento-tecnico.md).

## Arquivos

| Arquivo | O que é |
|---|---|
| `app/custom_fields_autofill/` | O app: busca agendada **Custom fields autofill** (a cada minuto, desligada na instalação), ação de alerta `custom_fields_autofill` com o mapa em `param.mapa`, papel `custom_fields_autofill` e o [README do app](app/custom_fields_autofill/README.md) (inglês) |
| `build.py` | Gera o pacote `dist/custom_fields_autofill-<versão>.tgz` (fora do Git), pondo em `bin/` o mesmo `preencher_custom_fields.py` |
| `preencher_custom_fields.py` | A lógica (e o script de linha de comando): uma passada, `--listar` (simulação) ou `--continuo <segundos>` |
| `mapa-exemplo.json` | Mapa `custom field → campo do finding` do laboratório; copie e ajuste |
| `tests/test_validacao.py` | 20 testes da validação por tipo e do mapa (sem Splunk) |

## App: instalar

1. `python build.py` e instale o pacote (*Apps → Manage Apps → Install app from file*). Não precisa reiniciar.
2. Crie o usuário de serviço (no laboratório, `svc_custom_fields`) **só com o papel `custom_fields_autofill`**, com uma senha aleatória longa que ninguém guarda.
3. Na busca **Custom fields autofill** do app: *Edit permissions → Owner* = o usuário de serviço; depois ligue o agendamento.
4. Se os seus custom fields tiverem outros nomes, ajuste o `param.mapa` em `local/alert_actions.conf`.
5. Confira: `index=_internal source=*custom_fields_autofill.log` mostra `running as svc_custom_fields` a cada minuto.

Papel `custom_fields_autofill`: `search` (só o índice `notable`), `schedule_search`, `run_sendalert`, `mc_investigation_read`, `mc_investigation_write`, `edit_notable_events` e `mc_incident_settings_read`, sem herdar outro papel.

## Script: usar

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
