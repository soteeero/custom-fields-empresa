# Histórico

Uma entrada por versão do kit trazida do projeto de homologação, a mais recente no topo.

## 2026-12-09 — Claude — vídeos no repositório

- **Mudou:** pedido do usuário: os dois vídeos de demonstração (`custom-fields-demo.mp4` e `custom-fields-uso-splunk.mp4`) passam a ficar também no Git, em `videos/`. Conferidos antes: só dados do laboratório, sem e-mail da licença nem dado corporativo.

## 2026-12-09 — Claude — vídeo de uso real no Splunk

- **Mudou:** o `.zip` do kit traz também `custom-fields-uso-splunk.mp4` (32 s), gravado na tela do Splunk ES do laboratório. O pacote foi gerado de novo (mesmo código; muda só o hash do `.tgz`, registrado no `kit/README.md`).
- **Testado (no laboratório):** o fluxo mostrado no vídeo rodou de verdade no laboratório em 9/12.

## 2026-12-09 — Claude — duas opções para comparar

- **Origem:** `kiro-inicio`, commit `e773242`.
- **Mudou:** o app (A) e o script num servidor (B) passam a ser duas opções do mesmo nível, para comparar na homologação. Documento técnico com a tabela "A × B"; slides e README atualizados.
- **Testado (no laboratório):** a opção B, com o token do usuário de serviço de papel mínimo, regravou um campo apagado da ES-00024 com o app pausado.

## 2026-12-09 — Claude — app dentro do Splunk (1.1.0)

- **Origem:** `kiro-inicio`, commit `df4ee40`.
- **Mudou:** o kit traz o app do Splunk `custom_fields_autofill` 1.1.0 (pacote em `kit/pacote/`): busca agendada a cada minuto e ação de alerta que roda com a sessão do usuário de serviço, sem token guardado. O documento técnico ganhou os cenários avaliados, o papel mínimo testado e o achado da compressão zstd do Splunk 10.4 com o ES 8.8. Slides atualizados.
- **Testado (no laboratório):** papel `custom_fields_autofill` capability por capability (testes negativos com HTTP 403); investigation nova ES-00024 com os 7 campos 36 s depois de criada; campo apagado regravado em 4 s; 20/20 testes unitários.
- **Não testado:** AppInspect, mais de 100 casos abertos, cluster, outras versões do ES. Nada na infraestrutura da empresa.

## 2026-12-09 — Claude — primeira versão do kit

- **Origem:** `kiro-inicio`, pasta `produto/custom-fields/` e `docs/custom-fields-documento-tecnico.md` commit `88c8a1a`.
- **Conteúdo:** `preencher_custom_fields.py` 1.0.0, `mapa-exemplo.json`, 20 testes unitários, README de uso, documento técnico e slides em PDF (9 páginas). 7 arquivos no kit; o `.zip` traz também o vídeo de demonstração (40 s).
- **Testado (no laboratório, ES 8.8.0):** 20/20 testes unitários; simulação (`--listar`) achou 18 investigations abertas com campo vazio; gravação real em ES-00021 e ES-00022 (6 campos cada, conferidos pela API). O script do kit conferiu os links e não achou segredos.
- **Não testado:** o papel mínimo do usuário de serviço, mais de 100 casos abertos, certificado da empresa, cluster de search heads, outras versões do ES. Nada na infraestrutura da empresa.
