# Kit para a empresa: Preenchimento automático dos custom fields do Splunk ES

Gerado em 2026-12-09 a partir do projeto de homologação (laboratório). Contém só o que serve no ambiente da empresa.

## Por onde começar

1. [Documento técnico](docs/custom-fields-documento-tecnico.md): problema, arquitetura, permissões, APIs, riscos, testes e decisões pedidas.
2. [README](produto/custom-fields/README.md): o app, o script e como instalar.
3. [README do app (inglês)](produto/custom-fields/app/custom_fields_autofill/README.md)
4. Apresentação: pasta `apresentacao/` (custom-fields-demo.mp4, custom-fields-uso-splunk.mp4, custom-fields-apresentacao.pdf).

## Conteúdo

| Caminho | O que é |
|---|---|
| `pacote/` | Pacote do app Custom Fields Autofill para instalar no Splunk |
| `produto/custom-fields/` | Código do app (`app/`), `build.py`, o script de linha de comando (`preencher_custom_fields.py`), mapa de exemplo e testes |
| `docs/` | Documento técnico |
| `apresentacao/` | Slides e vídeo de demonstração |

## Conferência dos arquivos (SHA-256)

| Arquivo | SHA-256 |
|---|---|
| `pacote/custom_fields_autofill-1.1.0.tgz` | `69b15c7598f6f56fe09e28b51f5a1a0818d88a435f8c432e19673486d80834d5` |
| `produto/custom-fields/preencher_custom_fields.py` | `05f0ee37da59b787867ac8b3d205b0d09695f25c777d5cec28aad31210cf8f42` |
| `produto/custom-fields/app/custom_fields_autofill/bin/custom_fields_autofill.py` | `ddaa292985382f541a3f5e020f0d14ad53e993e997af6a35cf43e2198e0ba31d` |
| `apresentacao/custom-fields-demo.mp4` | `46ec2b8c2f468c77560ec9979b06979fcc921bd5031ecc7fdd904945ec3825ed` |
| `apresentacao/custom-fields-uso-splunk.mp4` | `60f6bf447bd6f94760947005f222f3e723f4016383505edf315dfed3a711b4e6` |
| `apresentacao/custom-fields-apresentacao.pdf` | `961f664aa44a78444474564c45b9505dc9a48b338225ef895115f6531fcfc444` |

## O que não está aqui

Tudo o que é só do laboratório: scripts das VMs e do domínio de teste, simulador, instaladores do laboratório e o histórico de status. Nenhuma senha, token ou dado corporativo está no kit: as credenciais são criadas na empresa e digitadas na hora.
