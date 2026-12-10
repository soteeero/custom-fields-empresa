# Histórico

Uma entrada por versão do kit trazida do projeto de homologação, a mais recente no topo.

## 2026-12-09 — Claude — primeira versão do kit

- **Origem:** `kiro-inicio`, pasta `produto/custom-fields/` e `docs/custom-fields-documento-tecnico.md` commit `88c8a1a`.
- **Conteúdo:** `preencher_custom_fields.py` 1.0.0, `mapa-exemplo.json`, 20 testes unitários, README de uso, documento técnico e slides em PDF (9 páginas). 7 arquivos no kit; o `.zip` traz também o vídeo de demonstração (40 s).
- **Testado (no laboratório, ES 8.8.0):** 20/20 testes unitários; simulação (`--listar`) achou 18 investigations abertas com campo vazio; gravação real em ES-00021 e ES-00022 (6 campos cada, conferidos pela API). O script do kit conferiu os links e não achou segredos.
- **Não testado:** o papel mínimo do usuário de serviço, mais de 100 casos abertos, certificado da empresa, cluster de search heads, outras versões do ES. Nada na infraestrutura da empresa.
