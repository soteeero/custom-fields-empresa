# Preenchimento automático dos custom fields para a empresa

## Em 1 minuto

Este repositório guarda **o que vai para o ambiente da empresa** do preenchimento automático dos custom fields do Splunk Enterprise Security 8: o script, o mapa de exemplo, os testes, o documento técnico para os arquitetos, a apresentação e o README de uso.

- **O que resolve:** o ES 8.8 não copia os valores do finding (time, tipo de IOC, máquina, ID do alerta, IP, score, bloqueio recomendado) para os custom fields da investigation. O script lê os findings, valida cada valor pelo tipo do campo e grava só nos campos vazios, sem sobrescrever o analista.
- **De onde vem:** do projeto de homologação [`kiro-inicio`](https://github.com/soteeero/kiro-inicio) (laboratório pessoal, privado). Lá se desenvolve e se testa; aqui fica só a versão pronta para levar.
- **Como é atualizado:** pelo script `scripts/gerar-kit-empresa.py --projeto custom-fields` do `kiro-inicio`, com `--destino` apontando para esta pasta. Ele copia o kit para `kit/` sem apagar nada daqui. Não edite os arquivos de `kit/` aqui: corrija no `kiro-inicio` e gere de novo.
- **Estado (2026-12-09):** script 1.0.0 testado no laboratório (20 testes unitários, simulação e gravação real em duas investigations). O papel mínimo do usuário de serviço está proposto, ainda não testado. Nada testado na infraestrutura da empresa.
- **Próximo passo:** apresentar aos arquitetos de Splunk (documento técnico e slides), fechar o catálogo de custom fields com o SOC e pedir a homologação na empresa.

## Como usar

Para levar à empresa, use o `.zip` gerado no `kiro-inicio` (`work/kit-custom-fields-<data>.zip`, que também traz o vídeo de demonstração) ou esta pasta `kit/`. Comece por [kit/README.md](kit/README.md), que traz a ordem de leitura e o SHA-256 do script.

Para atualizar este repositório depois de uma mudança no laboratório (na pasta do `kiro-inicio`):

```powershell
python scripts/gerar-kit-empresa.py --projeto custom-fields --destino C:\Users\STR\Projetos\custom-fields-empresa
```

Depois, aqui: conferir o `git diff`, registrar no `HISTORICO.md`, commit e push.

## Estrutura

| Caminho | O que é |
|---|---|
| `kit/README.md` | Porta de entrada do kit: ordem de leitura, conteúdo e SHA-256 |
| `kit/produto/custom-fields/` | O script `preencher_custom_fields.py`, o `mapa-exemplo.json`, os testes e o README de uso |
| `kit/docs/custom-fields-documento-tecnico.md` | Documento técnico para os arquitetos: arquitetura, permissões, APIs, riscos, testes e implantação |
| `kit/apresentacao/` | Slides em PDF para os arquitetos |
| `AGENTS.md`, `CLAUDE.md` | Instruções para os agentes (Claude, Codex, Kiro) |
| `HISTORICO.md` | Registro de cada versão do kit trazida para cá |

O vídeo de demonstração fica só no `.zip` e em `C:\Users\STR\Videos\kiro-demos`, fora do Git.

## Requisitos

Splunk Enterprise com ES 8.x (testado no 8.8.0) e Mission Control; Python 3.9+ só com a biblioteca padrão; acesso HTTPS à porta 8089 do search head; um usuário de serviço com token. Detalhes em [kit/docs/custom-fields-documento-tecnico.md](kit/docs/custom-fields-documento-tecnico.md).

## Fora do Git

Nada de senha, token, chave ou dado corporativo, nunca, nem neste repositório privado: o token vai em variável de ambiente na máquina que roda o script. Vídeos e o `IDEIAS.md` (se existir) ficam só no PC.

## GitHub

Repositório **privado**: https://github.com/soteeero/custom-fields-empresa (Git local desde 2026-12-09, branch `main`).
