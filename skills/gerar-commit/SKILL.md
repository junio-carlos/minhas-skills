---
name: gerar-commit
description: >-
  Analisa alterações do Git e cria mensagens de commit em português seguindo o
  padrão Conventional Commits, com checagem de segurança e confirmação antes de
  commitar. Use esta skill quando o usuário pedir para gerar mensagem de commit,
  fazer commit, preparar um commit ou revisar o diff antes de commitar.
---

# Gerador de Commits

Siga este fluxo sempre que o usuário pedir para preparar ou criar um commit.

## 1. Inspecionar as alterações

1. Execute `git status -s` para ver arquivos modificados, adicionados e não rastreados.
2. Execute `git diff --staged` para inspecionar o que já está na área de stage.
3. Se nada estiver em stage, inspecione `git diff` (e a lista de arquivos não rastreados) e sugira exatamente quais arquivos incluir com `git add` antes de commitar.

## 2. Checagem de segurança e foco

Antes de propor a mensagem, verifique:
- **Segredos e arquivos sensíveis:** alerte imediatamente se detectar `.env`, tokens, chaves de API, senhas, arquivos `.pem`/`.key` ou dumps grandes. Nunca inclua esses arquivos no commit.
- **Arquivos descartáveis:** avise se houver logs, caches ou arquivos temporários que deveriam estar no `.gitignore`.
- **Commit atômico:** se o diff misturar mudanças sem relação (ex.: correção de bug + nova documentação + refatoração), sugira dividir em commits separados.

## 3. Montar a mensagem de commit

Consulte [references/conventional-commits.md](./references/conventional-commits.md) para escolher o tipo correto e [examples/exemplos.md](./examples/exemplos.md) para referência de estilo.

Regras obrigatórias:
- **Idioma:** português do Brasil.
- **Formato do cabeçalho:** `<tipo>(<escopo opcional>): <descrição curta>`
- **Tamanho:** cabeçalho com no máximo **72 caracteres**.
- **Estilo:** verbo no imperativo ou presente direto, letra minúscula logo após os dois-pontos e **sem ponto final** (ex.: `feat(skills): adiciona skill gerar-commit`).
- **Corpo (opcional):** inclua uma linha em branco + explicação breve apenas quando o *porquê* da mudança ou o impacto não ficar óbvio pelo título.

## 4. Confirmar e executar

1. Mostre ao usuário:
   - Os arquivos que entrarão no commit.
   - A mensagem de commit sugerida em um bloco de código.
   - Qualquer alerta encontrado na etapa 2.
2. **Aguarde a confirmação do usuário** antes de executar `git add` / `git commit` (a menos que ele já tenha pedido explicitamente para commitar direto sem confirmação).
3. Após executar o commit, valide com `git log -1 --stat` e `git status -s` para confirmar que o commit foi gravado com a mensagem e os arquivos corretos.
