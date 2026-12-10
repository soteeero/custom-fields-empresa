# Preenchimento automático dos custom fields no Splunk ES: documento técnico

| | |
|---|---|
| **Para** | Arquitetos de Splunk e time do SOC |
| **Produto** | `preencher_custom_fields.py` 1.0.0 ([produto/custom-fields](../produto/custom-fields/README.md)) |
| **Estado** | Lógica validada no laboratório desde 11/2026 (ES 8.8.0). A versão 1.0.0, independente do laboratório, passou nos testes unitários e gravou de verdade no laboratório em 9/12/2026. O papel mínimo do usuário de serviço ainda **não foi testado** (ver a [seção 10](#10-o-que-ainda-não-foi-testado)) |
| **Pedido** | Revisão de arquitetura e de segurança, definição do catálogo de custom fields com o SOC e aprovação para a homologação na empresa |

## Sumário

1. [Resumo](#1-resumo)
2. [O problema](#2-o-problema)
3. [Arquitetura](#3-arquitetura)
4. [Fluxo de uma passada](#4-fluxo-de-uma-passada)
5. [O mapa e a validação por tipo](#5-o-mapa-e-a-validação-por-tipo)
6. [Identidade e permissões](#6-identidade-e-permissões)
7. [APIs usadas](#7-apis-usadas)
8. [Segurança](#8-segurança)
9. [Testes e evidências](#9-testes-e-evidências)
10. [O que ainda não foi testado](#10-o-que-ainda-não-foi-testado)
11. [Limitações e riscos](#11-limitações-e-riscos)
12. [Implantação e operação](#12-implantação-e-operação)
13. [Próxima versão](#13-próxima-versão)
14. [Decisões pedidas](#14-decisões-pedidas)
15. [Glossário](#15-glossário)

## 1. Resumo

As detecções do ES gravam no **finding** os dados que o analista precisa ver no caso: time responsável, tipo de IOC, máquina, ID do alerta, IP de origem, score e se o bloqueio é recomendado. O ES 8.8 **não leva esses valores para os custom fields da investigation**: o analista teria de copiar à mão, em cada caso.

O script faz essa cópia a cada minuto:
- lê as investigations abertas que têm algum custom field vazio;
- busca os valores nos findings ligados a elas (índice `notable`);
- confere se cada valor serve para o tipo do campo;
- grava só nos campos vazios, sem sobrescrever o analista.

Princípios:
- **Nunca sobrescreve.** O que o analista escolheu vale.
- **Só grava valor válido.** Uma opção que não existe na lista, um IP mal formado ou um texto com caracteres fora do tipo é ignorado e registrado.
- **Configuração fora do código.** O mapa campo → campo é um JSON; URL, token e CA vêm de variáveis de ambiente.
- **Sem dependências.** Só a biblioteca padrão do Python.

## 2. O problema

| No ES 8.8 | Consequência |
|---|---|
| Os custom fields pertencem à **investigation**; as detecções gravam no **finding** | Os valores ficam no finding e não aparecem nos campos do caso |
| A Investigation Aggregation cria a investigation, mas não copia campos | Toda investigation nova nasce com os custom fields vazios |
| A API pública de investigations não altera custom fields | É preciso usar a mesma chamada que a tela do ES usa (seção 7) |
| Response templates e automation rules não preenchem custom fields sem o Splunk SOAR | Não há caminho nativo sem SOAR |

Evidência no laboratório: as investigations **ES-00021** e **ES-00022**, criadas enquanto o script estava parado, nasceram com os 9 custom fields vazios, embora os findings delas trouxessem os valores (preenchidas depois pela versão 1.0.0, seção 9).

## 3. Arquitetura

```
  ┌──────────────────────────── SPLUNK ES (search head) ───────────────────────────┐
  │ Detecção ──► finding (índice notable): team, ioc, device, alert_id, src,       │
  │                                        score, bloqueio_recomendado             │
  │                │                                                               │
  │                └─► Investigation Aggregation ──► investigation (campos vazios) │
  └───────────────────────────▲───────────────────────────────▲────────────────────┘
        8089 HTTPS            │ 1. lê investigations,         │ 3. grava os campos vazios
                              │    definições e findings      │    (POST /v1/incidents/<guid>)
  ┌───────────────────────────┴───────────────────────────────┴────────────────────┐
  │ preencher_custom_fields.py  (a cada 60 s, usuário de serviço com token)        │
  │    2. valida cada valor pelo tipo do custom field e pelo mapa (JSON)           │
  └────────────────────────────────────────────────────────────────────────────────┘
```

| Componente | Onde fica | Função |
|---|---|---|
| Detecções | ES | Gravam no finding os campos do mapa (`eval team="SOC Endpoint"` etc.) |
| Custom fields | ES → *Configure → Findings and investigations → Custom fields* | Definem nome, tipo e opções de cada campo |
| `preencher_custom_fields.py` | Laboratório: o PC; empresa: um servidor de automação (ou o search head, na próxima versão) | Copia e valida os valores |
| `mapa.json` | Junto do script | `custom field → campo do finding` |
| Usuário de serviço | Splunk | Identidade própria do script, com um token |

## 4. Fluxo de uma passada

| # | O que faz | API | Detalhe |
|---|---|---|---|
| 1 | Lê a definição dos custom fields do mapa | `GET /servicesNS/nobody/missioncontrol/v1/customfields` | Tipo, dado e opções de cada campo. Campos do mapa que não existem no ES geram aviso |
| 2 | Lista as investigations | `GET .../missioncontrol/public/v2/investigations?limit=100&offset=N` | Páginas de 100 (o máximo; acima disso a API responde `MC_0217`). Fica só com as abertas (não `closed`/`resolved`) com algum campo do mapa vazio |
| 3 | Busca os valores nos findings | `POST .../SplunkEnterpriseSecuritySuite/search/jobs/export` | `index=notable`, janela `-30d` (ajustável), pelo GUID dos findings ligados, em lotes de 200 |
| 4 | Valida cada valor pelo tipo | Local | Seção 5 |
| 5 | Grava os campos vazios | `POST .../missioncontrol/v1/incidents/<guid>` com `{"summary": {...}}` | Envia os campos já preenchidos de volta, inalterados, mais os novos |
| 6 | Registra | Log | O que gravou, o que ignorou e por quê |

Se dois findings da mesma investigation trazem valores diferentes, vale o do primeiro finding da lista da investigation.

**Tempo típico:** o campo aparece no caso em até 1 minuto (o intervalo do modo contínuo).

## 5. O mapa e a validação por tipo

Mapa do laboratório ([mapa-exemplo.json](../produto/custom-fields/mapa-exemplo.json)):

| Custom field | Tipo no ES | Vem do campo do finding |
|---|---|---|
| `team` | Selection (Alpha) | `team` |
| `ioc` | Selection (Alpha) | `ioc` |
| `device` | Selection (Alphanumeric) | `device` |
| `id_alerta` | Text (Alphanumeric), somente leitura | `alert_id` |
| `ip_origem` | Text (IP Address) | `src` |
| `score` | Numeric | `score` |
| `bloqueio_recomendado` | Yes/No | `bloqueio_recomendado` |
| `falso_positivo` | True/False | **fora do mapa: o analista decide** |

| Tipo | Regra |
|---|---|
| Selection, Yes/No, True/False | Precisa ser uma das opções do campo (sem diferenciar maiúsculas); grava a opção como está no ES |
| Numeric | Número válido (inteiro sem `.0`); `NaN` e infinito recusados |
| IP Address | IPv4 ou IPv6 válido |
| Alpha | Só letras e espaço |
| Alphanumeric | Letras, números, espaço e `_ . : @ -` |
| Text sem tipo de dado | Até 200 caracteres |

O mapa também é validado: nomes de campo só com letras, números e `_`. Isso impede que um mapa alterado injete SPL na busca do passo 3.

## 6. Identidade e permissões

| Identidade | Onde | Pode | Não pode |
|---|---|---|---|
| **Usuário de serviço** `svc_custom_fields` (proposto), papel `custom_fields_filler` | Splunk | Ler investigations e definições de custom fields; atualizar investigations; buscar no índice `notable` | Outros índices; ações de resposta; editar detecções ou configurações do ES |
| **Token** do usuário de serviço | Variável de ambiente do servidor | Autenticar o script | Ficar em arquivo do projeto |

**Papel proposto** (ainda não testado, ver seção 10):

```
[role_custom_fields_filler]
importRoles =
search = enabled
mc_investigation_read = enabled
mc_investigation_write = enabled
mc_incident_settings_read = enabled
srchIndexesAllowed = notable
srchIndexesDefault = notable
srchJobsQuota = 2
rtSrchJobsQuota = 0
srchMaxTime = 300
edit_own_objects = disabled
list_all_objects = disabled
run_collect = disabled
run_mcollect = disabled
schedule_rtsearch = disabled
```

- **Hoje, no laboratório, o script roda com o token de administrador.** Isso não vai para a empresa.
- O teste do papel mínimo é chamar o script com o token do usuário de serviço e conferir as três coisas: lista as investigations, lê o `notable` e grava um campo. Se faltar permissão, a API responde 403 e o log mostra qual chamada falhou; a capability que faltar entra no papel, uma de cada vez.
- O `ess_analyst` já tem `mc_investigation_write`; o papel novo **não herda** o `ess_analyst`, para não levar as permissões de analista junto.

## 7. APIs usadas

| Chamada | Pública? | Uso |
|---|---|---|
| `public/v2/investigations` | Sim | Leitura das investigations |
| `v1/customfields` | Não documentada | Leitura das definições dos campos (a tela do ES usa a mesma) |
| `search/jobs/export` no `notable` | Sim | Leitura dos valores dos findings |
| `v1/incidents/<guid>` (`POST`, `summary`) | **Não documentada** | Gravação: é a mesma chamada que a tela do ES faz ao salvar os campos |

**Consequência:** a gravação depende de uma API interna do ES. Ela pode mudar numa atualização do ES. Por isso:
- o teste de aceite (seção 9) deve ser repetido a cada atualização do ES;
- o script para e registra o erro HTTP se a chamada mudar, sem gravar nada pela metade;
- vale abrir um pedido à Splunk por uma API pública para custom fields.

## 8. Segurança

| Controle | Como |
|---|---|
| Menor privilégio | Usuário de serviço próprio, papel sem herança, só o índice `notable` |
| Segredo | Token só em variável de ambiente do servidor; nunca no código, no mapa ou no log |
| Transporte | HTTPS com verificação do certificado (`SPLUNK_CA`); `SPLUNK_INSECURE=1` só em laboratório |
| Sem injeção | GUIDs conferidos por expressão regular antes da busca; nomes do mapa só `[A-Za-z0-9_]`; valores gravados só depois da validação por tipo |
| Não sobrescreve | Só campos vazios; os preenchidos são reenviados sem mudança |
| Rastreável | Log do script; o `_audit` do Splunk registra cada chamada do usuário de serviço |

**Atenção:** o script consegue gravar campos marcados como **somente leitura** (o bloqueio vale para a tela, não para a API). No laboratório isso é usado de propósito no `id_alerta`, para que só a automação o preencha. A mesma permissão vale para qualquer um com `mc_investigation_write` pela API.

## 9. Testes e evidências

| Teste | Onde | Resultado |
|---|---|---|
| Finding sintético `lab-008` → ES-00010 | Laboratório, 11/2026 | Campos preenchidos: SOC Endpoint, Hash de arquivo, DESKTOP-GH3QT99, lab-008, 80, Yes |
| Finding sintético `lab-009` → ES-00011 | Laboratório, 11/2026 | SOC Rede, Endereco IP, lab-win11, lab-009, 10.77.53.5, 50, No (o IP passou na validação) |
| Força bruta real no AD → ES-00020 | Laboratório, 14/11/2026 | Campos de identidade preenchidos (SOC Identidade, Conta de usuario) |
| 20 testes unitários: opção fora da lista, número, IP e texto inválidos, mapa com injeção | Versão 1.0.0, 9/12/2026 | 20 de 20 |
| Simulação (`--listar`) contra o laboratório | Versão 1.0.0, 9/12/2026 | 18 investigations abertas com campo vazio encontradas; ES-00021 e ES-00022 com 6 valores válidos prontos para gravar |
| Gravação real pela versão 1.0.0 | Laboratório, 9/12/2026, 21:24 | ES-00021 e ES-00022, que estavam com todos os campos vazios, ficaram com 6 campos cada (SOC Endpoint, Hash de arquivo, DESKTOP-GH3QT99, ID do alerta, 70, Yes), conferidos pela API logo depois. `ip_origem` ficou vazio porque esses findings não têm IP de origem. Passada inteira em 6 segundos |

## 10. O que ainda não foi testado

| Item | Por quê | Onde validar |
|---|---|---|
| Papel mínimo `custom_fields_filler` | O laboratório usa o token de administrador | Laboratório (próximo passo) e homologação |
| Mais de 100 investigations abertas (paginação) | O laboratório tem 22 | Homologação |
| Volume (centenas de findings por passada) | Idem | Piloto |
| Certificado da empresa (`SPLUNK_CA`) | Laboratório usa certificado autoassinado | Homologação |
| Cluster de search heads | Laboratório tem um só | Homologação |
| ES diferente do 8.8.0 | API interna (seção 7) | A cada atualização |

## 11. Limitações e riscos

- **API interna para gravar** (seção 7): o maior risco. Mitigação: teste a cada atualização e pedido de API pública.
- **Atraso de até 1 minuto** entre a investigation nascer e os campos aparecerem.
- **Valores dependem das detecções:** uma detecção que não grava o campo no finding deixa o custom field vazio. O catálogo de campos e as detecções precisam ser combinados com o SOC.
- **Depende da busca no Splunk:** se o Splunk recusar buscas (no laboratório, em 9/12, por falta de espaço em disco na VM: mínimo de 5 GB livres), a passada registra o erro HTTP 503 e não grava nada; a próxima passada tenta de novo.
- **Um servidor a mais** com um token, enquanto o script roda fora do Splunk (a próxima versão resolve, seção 13).
- **Campos somente leitura** podem ser gravados pela API por quem tem `mc_investigation_write` (seção 8).

## 12. Implantação e operação

| # | Passo | Responsável | Validação |
|---|---|---|---|
| 1 | Definir o catálogo de custom fields com o SOC e criar no ES | SOC e Splunk | Campos aparecem na investigation |
| 2 | Fazer as detecções gravarem os campos no finding | Splunk | `index=notable` mostra os campos |
| 3 | Criar o papel `custom_fields_filler`, o usuário de serviço e o token | Splunk | `\| rest /services/authorization/roles/custom_fields_filler` |
| 4 | Instalar o script e o `mapa.json` no servidor de automação (Python 3.9+) | Servidores | `--listar` mostra as investigations certas |
| 5 | Tarefa agendada (Windows) ou serviço (Linux) com `--continuo 60 --log ...` | Servidores | Log com "passada concluída" a cada minuto |
| 6 | Testes de aceite: campo vazio preenchido, campo do analista mantido, valor inválido ignorado | SOC | Os três passam |

**Operação:**
- **Parar:** desativar a tarefa ou o usuário de serviço. Os casos continuam funcionando, só sem o preenchimento.
- **Mudar o mapa:** editar o `mapa.json`; vale na próxima passada.
- **Trocar o token:** novo token no Splunk e na variável de ambiente; revogar o antigo.
- **Atualização do ES:** rodar `--listar` e um teste de gravação antes de liberar.

## 13. Próxima versão

Levar o script para **dentro do Splunk**, num app do search head:
- input agendado (ou alerta agendado) no lugar do servidor de automação;
- credencial no armazenamento de senhas do Splunk, sem token em servidor externo;
- mapa e intervalo numa página de configuração, como no app SOC Response Actions;
- os mesmos papéis mínimos, testes e documentação no padrão do Splunkbase.

Ele segue o mesmo contrato dos apps de resposta: identidade própria, menor privilégio, validação antes de gravar, registro de tudo.

## 14. Decisões pedidas

**SOC**
1. Catálogo de custom fields: nomes, tipos, opções e quem preenche (detecção ou analista).
2. Quais campos ficam somente leitura (só a automação preenche).

**Splunk**
1. Onde roda a versão 1.0.0 (servidor de automação) ou se já vamos direto para o app (seção 13).
2. Aprovar o papel `custom_fields_filler` e o usuário de serviço.
3. CA confiável para a porta 8089.
4. Aceitar o uso da API interna de gravação, com o teste a cada atualização do ES.

## 15. Glossário

| Termo | Significado |
|---|---|
| Finding | Alerta do ES 8 (antigo *notable event*), gravado no índice `notable` |
| Investigation | Caso do ES 8 que agrupa findings |
| Custom field | Campo do caso criado pelo SOC (Selection, Text, Numeric, Yes/No, True/False) |
| Investigation Aggregation | Regras do ES que criam ou juntam investigations a partir dos findings |
| Mapa | JSON que diz de qual campo do finding vem cada custom field |
