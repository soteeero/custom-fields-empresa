# Preenchimento automático dos custom fields para a empresa

## Em 1 minuto

Este repositório guarda **o que vai para o ambiente da empresa** do preenchimento automático dos custom fields do Splunk Enterprise Security 8: o app do Splunk `custom_fields_autofill` (pacote pronto para instalar), o mesmo código como script de linha de comando, o mapa de exemplo, os testes, o documento técnico para os arquitetos, a apresentação e os READMEs.

- **O que resolve:** o ES 8.8 não copia os valores do finding (time, tipo de IOC, máquina, ID do alerta, IP, score, bloqueio recomendado) para os custom fields da investigation. O app roda dentro do Splunk a cada minuto, com um usuário de serviço de papel mínimo: lê os findings, valida cada valor pelo tipo do campo e grava só nos campos vazios, sem sobrescrever o analista.
- **De onde vem:** do projeto de homologação [`kiro-inicio`](https://github.com/soteeero/kiro-inicio) (laboratório pessoal, privado). Lá se desenvolve e se testa; aqui fica só a versão pronta para levar.
- **Como é atualizado:** pelo script `scripts/gerar-kit-empresa.py --projeto custom-fields` do `kiro-inicio`, com `--destino` apontando para esta pasta. Ele copia o kit para `kit/` sem apagar nada daqui. Não edite os arquivos de `kit/` aqui: corrija no `kiro-inicio` e gere de novo.
- **Duas opções funcionais, para comparar:** A, o app dentro do Splunk; B, o mesmo código como script num servidor, com o token do mesmo usuário de serviço. A escolha fica para depois da comparação na homologação.
- **Estado (2026-12-09):** app 1.1.0 testado de ponta a ponta no laboratório: investigation nova com os 7 campos 36 segundos depois de criada, rodando como o usuário de serviço com o papel mínimo (testado capability por capability). Nada testado ainda na infraestrutura da empresa.
- **Próximo passo:** apresentar aos arquitetos de Splunk (documento técnico e slides), fechar o catálogo de custom fields com o SOC e pedir a homologação na empresa.

## Como usar

Para levar à empresa, use o `.zip` gerado no `kiro-inicio` (`work/kit-custom-fields-<data>.zip`, que também traz os vídeos: o resumo e o uso real na tela do Splunk, `custom-fields-uso-splunk.mp4`, 32 s) ou esta pasta `kit/`. Comece por [kit/README.md](kit/README.md), que traz a ordem de leitura e o SHA-256 do script.

Para atualizar este repositório depois de uma mudança no laboratório (na pasta do `kiro-inicio`):

```powershell
python scripts/gerar-kit-empresa.py --projeto custom-fields --destino C:\Users\STR\Projetos\custom-fields-empresa
```

Depois, aqui: conferir o `git diff`, registrar no `HISTORICO.md`, commit e push.

## Estrutura

| Caminho | O que é |
|---|---|
| `kit/README.md` | Porta de entrada do kit: ordem de leitura, conteúdo e SHA-256 |
| `kit/pacote/` | Pacote do app `custom_fields_autofill` para instalar no Splunk |
| `kit/produto/custom-fields/` | Código do app (`app/`), `build.py`, o script `preencher_custom_fields.py`, o `mapa-exemplo.json`, os testes e o README |
| `kit/docs/custom-fields-documento-tecnico.md` | Documento técnico para os arquitetos: arquitetura, permissões, APIs, riscos, testes e implantação |
| `kit/apresentacao/` | Slides em PDF para os arquitetos |
| `videos/` | Vídeos de demonstração: `custom-fields-demo.mp4` (resumo em telas) e `custom-fields-uso-splunk.mp4` (uso real na tela do Splunk do laboratório) |
| `AGENTS.md`, `CLAUDE.md` | Instruções para os agentes (Claude, Codex, Kiro) |
| `HISTORICO.md` | Registro de cada versão do kit trazida para cá |

Os vídeos de demonstração estão em `videos/` e também no `.zip`.

## Requisitos

Splunk Enterprise com ES 8.x (testado no 8.8.0, sobre Splunk 10.4.4) e Mission Control; um usuário de serviço só com o papel do app. O script de linha de comando precisa ainda de Python 3.9+ e acesso HTTPS à porta 8089. Detalhes em [kit/docs/custom-fields-documento-tecnico.md](kit/docs/custom-fields-documento-tecnico.md).

## Fora do Git

Nada de senha, token, chave ou dado corporativo, nunca, nem neste repositório privado: o app não guarda token nem senha, e o script de linha de comando lê o token de variável de ambiente. Os dois vídeos curtos de demonstração ficam em `videos/` (exceção no `.gitignore` só para essa pasta); outros vídeos e o `IDEIAS.md` (se existir) ficam só no PC.

## GitHub

Repositório **privado**: https://github.com/soteeero/custom-fields-empresa (Git local desde 2026-12-09, branch `main`).
