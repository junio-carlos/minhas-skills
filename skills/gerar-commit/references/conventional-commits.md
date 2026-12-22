# Referência: Conventional Commits

Padrão adotado para manter o histórico do Git legível, previsível e fácil de auditar.

## Estrutura

```text
<tipo>(<escopo opcional>)<! opcional>: <resumo curto>

[corpo opcional explicando o porquê da mudança]

[rodapé opcional, ex.: BREAKING CHANGE: ... ou Closes #12]
```

## Tipos permitidos

| Tipo | Quando usar |
| :--- | :--- |
| `feat` | Nova funcionalidade, nova skill ou novo recurso visível |
| `fix` | Correção de bug ou comportamento incorreto |
| `docs` | Alteração exclusiva em documentação (`README`, guias, comentários) |
| `refactor` | Reestruturação interna sem mudar comportamento externo |
| `style` | Formatação, espaços, indentação, sem alterar lógica |
| `test` | Adição ou ajuste de testes |
| `perf` | Melhoria de desempenho |
| `build` | Alterações em build ou dependências |
| `ci` | Alterações em pipelines de CI/CD (ex.: GitHub Actions) |
| `chore` | Manutenção geral, `.gitignore`, configurações, scripts auxiliares |
| `revert` | Reversão de um commit anterior |

## Regras rápidas

1. **Escopo:** opcional e curto (ex.: nome da skill, módulo ou componente). Use minúsculas e hífen se necessário (`gerar-commit`, `auth`, `ui`).
2. **Breaking change:** adicione `!` após o tipo/escopo (ex.: `feat(api)!: altera formato da resposta`) e explique o impacto no corpo/rodapé.
3. **Cabeçalho:** até 72 caracteres, minúscula após `:`, sem ponto final.
4. **Foco no porquê:** o diff já mostra *o que* mudou linha a linha; o corpo do commit deve explicar *por que* mudou quando necessário.
