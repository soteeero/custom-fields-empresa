# Preenchimento automático dos custom fields no Splunk ES: documento técnico

| | |
|---|---|
| **Para** | Arquitetos de Splunk e time do SOC |
| **Produto** | Duas opções funcionais, com o mesmo código, para comparar: **A**, o app **Custom Fields Autofill** `custom_fields_autofill` 1.1.0, dentro do Splunk; **B**, o script `preencher_custom_fields.py` num servidor ([produto/custom-fields](../produto/custom-fields/README.md)) |
| **Estado** | **Testado no laboratório em 9/12/2026 (ES 8.8.0 sobre Splunk 10.4.4):** o app rodou dentro do Splunk com o usuário de serviço e o papel mínimo, e preencheu os 7 campos de uma investigation nova até 36 segundos depois de ela ser criada. Nada testado ainda na infraestrutura da empresa (ver a [seção 10](#10-o-que-ainda-não-foi-testado)) |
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
13. [Próximos passos](#13-próximos-passos)
14. [Decisões pedidas](#14-decisões-pedidas)
15. [Glossário](#15-glossário)

## 1. Resumo

As detecções do ES gravam no **finding** os dados que o analista precisa ver no caso: time responsável, tipo de IOC, máquina, ID do alerta, IP de origem, score e se o bloqueio é recomendado. O ES 8.8 **não leva esses valores para os custom fields da investigation**: o analista teria de copiar à mão, em cada caso.

O app faz essa cópia **dentro do Splunk, a cada minuto**:
- lê as investigations abertas que têm algum custom field vazio;
- busca os valores nos findings ligados a elas (índice `notable`);
- confere se cada valor serve para o tipo do campo;
- grava só nos campos vazios, sem sobrescrever o analista.

Para o analista, a investigation aparece com os campos preenchidos em menos de um minuto. No teste, foram 36 segundos.

Princípios:
- **Nunca sobrescreve.** O que o analista escolheu vale.
- **Só grava valor válido.** Uma opção que não existe na lista, um IP mal formado ou um texto com caracteres fora do tipo é ignorado e registrado.
- **Nenhuma credencial guardada.** O Splunk entrega ao app a sessão do usuário de serviço dono da busca agendada. Não há token nem senha em arquivo ou em servidor externo.
- **Sem dependências.** Só a biblioteca padrão do Python, que já vem com o Splunk.

## 2. O problema

| No ES 8.8 | Consequência |
|---|---|
| Os custom fields pertencem à **investigation**; as detecções gravam no **finding** | Os valores ficam no finding e não aparecem nos campos do caso |
| A Investigation Aggregation cria a investigation, mas não copia campos | Toda investigation nova nasce com os custom fields vazios |
| A API pública de investigations não altera custom fields | É preciso usar a mesma chamada que a tela do ES usa (seção 7) |
| Response templates e automation rules não preenchem custom fields sem o Splunk SOAR | Não há caminho nativo sem SOAR |
| Não existe gatilho "investigation criada" que um app possa usar | O preenchimento é por varredura: logo depois da criação, não no mesmo instante |

Evidência no laboratório: as investigations **ES-00021** e **ES-00022**, criadas enquanto não havia automação ligada, nasceram com os 9 custom fields vazios, embora os findings delas trouxessem os valores.

## 3. Arquitetura

### Cenários avaliados

| Cenário | Latência | Credencial | Avaliação |
|---|---|---|---|
| **A. App no search head: busca agendada a cada minuto + ação de alerta** | Até ~1 min | Nenhuma guardada: a sessão é do dono da busca | **Mantido e funcional.** Sem servidor nem token a mais |
| **B. Script num servidor de automação (`--continuo 60`)** | Até ~1 min | Token do usuário de serviço no servidor | **Mantido e funcional.** Nada muda no Splunk; um servidor e um token a mais para proteger |
| C. Input modular no search head | Segundos | Roda como o sistema do Splunk (privilégio de administrador) | Descartado: fere o menor privilégio |
| D. Ação na própria detecção, ao criar o finding | Imediata | Sessão do dono da detecção | Descartado: a investigation ainda não existe quando a ação roda (a agregação vem depois) e exigiria mudar cada detecção |
| E. Splunk SOAR (playbook na criação do caso) | Segundos | SOAR | Fora do escopo: não há SOAR |

### A × B: o que comparar na homologação

As duas opções usam o mesmo código, o mesmo mapa, o mesmo usuário de serviço e o mesmo papel. A diferença é onde rodam e como se autenticam.

| Critério | A: app no Splunk | B: script num servidor |
|---|---|---|
| Credencial | Nenhuma guardada | Token em variável de ambiente; trocar periodicamente |
| Infraestrutura | Nada novo; mudança no search head (time de Splunk) | Um servidor e uma tarefa agendada (time de servidores) |
| Rede | Só o splunkd local | HTTPS até a porta 8089, com a CA da empresa |
| Latência | Até ~1 min (menor intervalo do agendador) | Até o intervalo escolhido |
| Operação e log | `_internal`; ligar e desligar pelo agendamento | Arquivo de log; ligar e desligar pela tarefa |
| Cluster de search heads | Roda no capitão | Independe do cluster |
| Atualização do ES | Mesmo risco de API interna nas duas | Idem |

Rodar só uma de cada vez: as duas juntas não estragam nada (só gravam campos vazios), mas atrapalham a medição.

### Como o app funciona

```
  ┌─────────────────────────────── SPLUNK ES (search head) ───────────────────────────────┐
  │ Detecção ──► finding (índice notable): team, ioc, device, alert_id, src,              │
  │                                        score, bloqueio_recomendado                    │
  │                │                                                                      │
  │                └─► Investigation Aggregation ──► investigation (campos vazios)        │
  │                                                        ▲                              │
  │ App custom_fields_autofill                             │ 3. grava os campos vazios    │
  │   busca agendada "Custom fields autofill" (* * * * *)  │    (POST /v1/incidents/guid) │
  │      └─► ação de alerta custom_fields_autofill ────────┘                              │
  │          com a sessão do dono da busca: svc_custom_fields (papel mínimo)              │
  │          1. lê investigations, definições e findings                                  │
  │          2. valida cada valor pelo tipo do custom field e pelo mapa                   │
  └───────────────────────────────────────────────────────────────────────────────────────┘
```

| Componente | Onde fica | Função |
|---|---|---|
| Detecções | ES | Gravam no finding os campos do mapa (`eval team="SOC Endpoint"` etc.) |
| Custom fields | ES → *Configure → Findings and investigations → Custom fields* | Definem nome, tipo e opções de cada campo |
| App `custom_fields_autofill` | Search head do ES | Busca agendada, ação de alerta, papel `custom_fields_autofill` |
| Mapa | `param.mapa` em `alert_actions.conf` do app (JSON) | `custom field → campo do finding` |
| Usuário de serviço | Splunk | Dono da busca agendada; ninguém entra com ele |
| `preencher_custom_fields.py` | Dentro do app (`bin/`) e como script avulso | A mesma lógica nos dois: uma só fonte de código |

## 4. Fluxo de uma passada

| # | O que faz | API | Detalhe |
|---|---|---|---|
| 0 | O agendador roda a busca e chama a ação | — | Uma vez por minuto; nunca duas ao mesmo tempo |
| 1 | Lê a definição dos custom fields do mapa | `GET /servicesNS/nobody/missioncontrol/v1/customfields` | Tipo, dado e opções de cada campo. Campos do mapa que não existem no ES geram aviso |
| 2 | Lista as investigations | `GET .../missioncontrol/public/v2/investigations?limit=100&offset=N` | Páginas de 100 (o máximo; acima disso a API responde `MC_0217`). Fica só com as abertas (não `closed`/`resolved`) com algum campo do mapa vazio |
| 3 | Busca os valores nos findings | `POST .../SplunkEnterpriseSecuritySuite/search/jobs/export` | `index=notable`, janela `-30d` (ajustável), pelo GUID dos findings ligados, em lotes de 200 |
| 4 | Valida cada valor pelo tipo | Local | Seção 5 |
| 5 | Grava os campos vazios | `POST .../missioncontrol/v1/incidents/<guid>` com `{"summary": {...}}` | Envia os campos já preenchidos de volta, inalterados, mais os novos |
| 6 | Registra | `var/log/splunk/custom_fields_autofill.log` (`index=_internal`) | Com qual usuário rodou, o que gravou, o que ignorou e por quê |

Se dois findings da mesma investigation trazem valores diferentes, vale o do primeiro finding da lista da investigation.

**Tempo típico:** passada de 2 a 4 segundos no laboratório; o campo aparece no caso em até 1 minuto depois de a investigation ser criada.

## 5. O mapa e a validação por tipo

Mapa do laboratório (o mesmo do [mapa-exemplo.json](../produto/custom-fields/mapa-exemplo.json) e do `param.mapa` do app):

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
| **Usuário de serviço** `svc_custom_fields`, só com o papel `custom_fields_autofill` | Splunk | Ser dono da busca agendada; ler investigations e definições de custom fields; atualizar investigations; buscar só no índice `notable` | Outros índices; criar papéis, usuários ou tokens; ler a configuração do servidor; instalar apps; ver o HEC; ações de resposta |
| Senha do usuário de serviço | — | Nada: é aleatória, longa e descartada na criação | Ser usada por alguém: ninguém entra com esse usuário |

**Papel `custom_fields_autofill`** (criado pelo app, `default/authorize.conf`; **testado no laboratório em 9/12**):

```
[role_custom_fields_autofill]
importRoles =
search = enabled
schedule_search = enabled
run_sendalert = enabled
mc_investigation_read = enabled
mc_investigation_write = enabled
mc_incident_settings_read = enabled
edit_notable_events = enabled
srchIndexesAllowed = notable
srchIndexesDefault = notable
srchJobsQuota = 2
rtSrchJobsQuota = 0
edit_own_objects = disabled
list_all_objects = disabled
run_collect = disabled
run_mcollect = disabled
schedule_rtsearch = disabled
```

Como cada capability foi descoberta (uma de cada vez, pelo erro):

| Capability | Por quê | Como se viu |
|---|---|---|
| `search` + `srchIndexesAllowed = notable` | Ler os valores dos findings | Busca nos índices `kiro_win`, `kiro_ad`, `approved_response` e `_internal` devolveu 0 eventos; no `notable`, 14 |
| `mc_investigation_read`, `mc_incident_settings_read` | Listar investigations e ler as definições dos campos | Leitura funcionou |
| `mc_investigation_write` **e** `edit_notable_events` | A API de gravação exige as duas juntas (`restmap.conf` do Mission Control) | Sem `edit_notable_events`: HTTP 403 ao gravar |
| `schedule_search` | Ser dono de busca agendada | — |
| `run_sendalert` | Deixar a busca agendada disparar a ação de alerta | Sem ela: "You do not have a role with the capability='run_sendalert'" |
| As 5 `disabled` | O Splunk 10 dá essas capabilities a todo papel novo; este não precisa | Apareceram no papel criado sem pedir |

- O papel **não herda** o `ess_analyst`, para não levar as permissões de analista junto.
- A conta consegue listar os **nomes** dos índices (não os dados). É o comportamento padrão do Splunk.
- No modo de linha de comando (cenário B), o mesmo usuário é usado com um token; o app não precisa de token.

## 7. APIs usadas

| Chamada | Pública? | Uso |
|---|---|---|
| `public/v2/investigations` | Sim | Leitura das investigations |
| `v1/customfields` | Não documentada | Leitura das definições dos campos (a tela do ES usa a mesma) |
| `search/jobs/export` no `notable` | Sim | Leitura dos valores dos findings |
| `v1/incidents/<guid>` (`POST`, `summary`) | **Não documentada** | Gravação: é a mesma chamada que a tela do ES faz ao salvar os campos |

**Consequência:** a gravação depende de uma API interna do ES. Ela pode mudar numa atualização do ES. Por isso:
- o teste de aceite (seção 9) deve ser repetido a cada atualização do ES;
- a passada para e registra o erro HTTP se a chamada mudar, sem gravar nada pela metade;
- vale abrir um pedido à Splunk por uma API pública para custom fields.

## 8. Segurança

| Controle | Como |
|---|---|
| Menor privilégio | Usuário de serviço próprio, papel sem herança, só o índice `notable`; a ação roda com a sessão desse usuário, nunca com a do sistema |
| Segredo | Nenhum guardado pelo app. A senha do usuário de serviço é descartada na criação |
| Transporte | A ação fala só com o splunkd local (`127.0.0.1:8089`) que a iniciou; no modo de linha de comando, HTTPS com verificação do certificado (`SPLUNK_CA`) |
| Sem injeção | GUIDs conferidos por expressão regular antes da busca; nomes do mapa só `[A-Za-z0-9_]`; valores gravados só depois da validação por tipo |
| Não sobrescreve | Só campos vazios; os preenchidos são reenviados sem mudança |
| Rastreável | Log do app no `_internal`, com o usuário de cada passada; o `_audit` registra cada chamada do usuário de serviço |

**Atenção:**
- O app consegue gravar campos marcados como **somente leitura** (o bloqueio vale para a tela, não para a API). No laboratório isso é usado de propósito no `id_alerta`, para que só a automação o preencha.
- `mc_investigation_write` com `edit_notable_events` permite **outras mudanças** em investigations e findings (status, dono). Não há capability mais estreita no ES 8.8. Por isso o usuário de serviço é exclusivo do app, e ninguém entra com ele.
- A ação fala com o splunkd local sem verificar o certificado, porque o certificado padrão do Splunk não tem o nome `127.0.0.1`. A conexão não sai da máquina.

## 9. Testes e evidências

| Teste | Onde | Resultado |
|---|---|---|
| Finding sintético `lab-008` → ES-00010 | Laboratório, 11/2026 | Campos preenchidos: SOC Endpoint, Hash de arquivo, DESKTOP-GH3QT99, lab-008, 80, Yes |
| Finding sintético `lab-009` → ES-00011 | Laboratório, 11/2026 | SOC Rede, Endereco IP, lab-win11, lab-009, 10.77.53.5, 50, No (o IP passou na validação) |
| Força bruta real no AD → ES-00020 | Laboratório, 14/11/2026 | Campos de identidade preenchidos (SOC Identidade, Conta de usuario) |
| 20 testes unitários: opção fora da lista, número, IP e texto inválidos, mapa com injeção | 9/12/2026 | 20 de 20 |
| Gravação real pela linha de comando (administrador) | Laboratório, 9/12, 21:24 | ES-00021 e ES-00022 ficaram com 6 campos cada, conferidos pela API |
| Papel mínimo pela linha de comando | Laboratório, 9/12, 21:42 | Gravou o `team` da ES-00022 (apagado de propósito); a segunda passada não regravou nada; ações administrativas negadas com HTTP 403 |
| **App dentro do Splunk, campo apagado** | Laboratório, 9/12, 21:50 | A busca agendada rodou como `svc_custom_fields`, e a ação regravou o `team` da ES-00022 em 4 segundos |
| **Opção B, script com o token do usuário de serviço** | Laboratório, 9/12, 22:32 | Com o app pausado, o `team` da ES-00024 apagado foi regravado pelo script; o app foi religado em seguida |
| **App dentro do Splunk, investigation nova** | Laboratório, 9/12, 22:15 | Finding sintético `lab-011` (varredura de portas) → **ES-00024** criada às 22:15:27; às 22:16:03 tinha os 7 campos: SOC Rede, Endereco IP, lab-win11, lab-011, 10.77.53.5, 50, No |

## 10. O que ainda não foi testado

| Item | Por quê | Onde validar |
|---|---|---|
| Mais de 100 investigations abertas (paginação) | O laboratório tem 24 | Homologação |
| Volume (centenas de findings por passada) | Idem | Piloto |
| Cluster de search heads | Laboratório tem um só (a busca agendada roda no capitão) | Homologação |
| ES diferente do 8.8.0 | API interna (seção 7) | A cada atualização |
| Certificado da empresa no modo de linha de comando (`SPLUNK_CA`) | Laboratório usa certificado autoassinado | Homologação, se o cenário B for usado |
| AppInspect do app | Ainda não rodado | Antes da homologação |

## 11. Limitações e riscos

- **API interna para gravar** (seção 7): o maior risco. Mitigação: teste a cada atualização e pedido de API pública.
- **Atraso de até 1 minuto** entre a investigation nascer e os campos aparecerem (o menor intervalo do agendador do Splunk).
- **Cada passada lê todas as investigations abertas.** Com milhares de casos abertos, o custo cresce; a melhoria prevista é olhar só as criadas ou alteradas recentemente (seção 13).
- **Valores dependem das detecções:** uma detecção que não grava o campo no finding deixa o custom field vazio. O catálogo de campos e as detecções precisam ser combinados com o SOC.
- **Depende da busca no Splunk:** se o Splunk recusar buscas, a passada registra o erro e não grava nada; a seguinte tenta de novo. No laboratório, em 9/12, isso aconteceu por falta de espaço em disco na VM (o padrão do Splunk recusa buscas com menos de 5 GB livres).
- **Permissões largas da API de gravação** (seção 8).
- **Compatibilidade Splunk 10.4 × ES 8.8 (achado do laboratório, afeta o ES inteiro):** o Splunk 10.4 comprime os resultados das buscas em zstd, e a ação que cria findings no ES 8.8 só lê gzip ("Not a gzipped file"). Com isso, **nenhuma detecção criava finding** desde a troca de versão. A correção no laboratório foi `limits.conf [search] results_compression_algorithm = gzip`, com reinício. Na empresa: conferir a matriz de compatibilidade Splunk × ES antes de qualquer atualização.

## 12. Implantação e operação

| # | Passo | Responsável | Validação |
|---|---|---|---|
| 1 | Definir o catálogo de custom fields com o SOC e criar no ES | SOC e Splunk | Campos aparecem na investigation |
| 2 | Fazer as detecções gravarem os campos no finding | Splunk | `index=notable` mostra os campos |
| 3 | Instalar o app (*Install app from file*; não precisa reiniciar) | Splunk | Papel `custom_fields_autofill` e busca **Custom fields autofill** aparecem |
| 4 | Criar o usuário de serviço só com o papel `custom_fields_autofill`, com senha aleatória que ninguém guarda | Splunk | `\| rest /services/authentication/users/svc_custom_fields` |
| 5 | Ajustar o mapa em `local/alert_actions.conf`, se os nomes dos campos forem outros | Splunk | — |
| 6 | Passar a busca para o usuário de serviço (*Edit permissions → Owner*) e ligar o agendamento | Splunk | `index=_internal source=*custom_fields_autofill.log` mostra "running as svc_custom_fields" a cada minuto |
| 7 | Testes de aceite: investigation nova preenchida, campo do analista mantido, valor inválido ignorado | SOC | Os três passam |

**Operação:**
- **Parar:** desligar o agendamento da busca. Os casos continuam funcionando, só sem o preenchimento.
- **Mudar o mapa:** editar `local/alert_actions.conf`; vale na próxima passada.
- **Atualização do ES:** antes de liberar, apagar um campo de uma investigation de teste e ver o app preenchê-lo.
- **Acompanhar:** `index=_internal source=*custom_fields_autofill.log` e `index=_internal sourcetype=scheduler savedsearch_name="Custom fields autofill"`.

## 13. Próximos passos

- **AppInspect** e pacote no padrão do Splunkbase, como o SOC Response Actions.
- **Varredura incremental:** olhar só as investigations criadas ou alteradas desde a última passada, para volumes grandes.
- **Página de configuração** para o mapa, no lugar de editar o `local/alert_actions.conf`.
- O app segue o mesmo contrato dos apps de resposta: identidade própria, menor privilégio, validação antes de gravar e registro de tudo.

## 14. Decisões pedidas

**SOC**
1. Catálogo de custom fields: nomes, tipos, opções e quem preenche (detecção ou analista).
2. Quais campos ficam somente leitura (só a automação preenche).

**Splunk**
1. Escolher entre A (app no search head) e B (script num servidor) depois da comparação na homologação; as duas estão prontas.
2. Aprovar o papel `custom_fields_autofill` e o usuário de serviço, ciente da largura de `mc_investigation_write` com `edit_notable_events`.
3. Aceitar o uso da API interna de gravação, com o teste a cada atualização do ES.
4. Conferir a compatibilidade da versão do Splunk com a do ES (achado da compressão zstd).

## 15. Glossário

| Termo | Significado |
|---|---|
| Finding | Alerta do ES 8 (antigo *notable event*), gravado no índice `notable` |
| Investigation | Caso do ES 8 que agrupa findings |
| Custom field | Campo do caso criado pelo SOC (Selection, Text, Numeric, Yes/No, True/False) |
| Investigation Aggregation | Regras do ES que criam ou juntam investigations a partir dos findings |
| Mapa | JSON que diz de qual campo do finding vem cada custom field |
| Ação de alerta | Script que o Splunk roda quando uma busca agendada dispara; recebe a sessão do dono da busca |
