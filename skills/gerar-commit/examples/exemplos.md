# Exemplos de Mensagens de Commit

## Bons exemplos (use como modelo)

### Commit simples (1 linha)
```text
feat(skills): adiciona skill gerar-commit
```

```text
fix(gerar-commit): bloqueia inclusão de arquivos .env no stage
```

```text
docs: atualiza instruções de instalação no README
```

```text
chore: adiciona .gitignore padrão do repositório
```

### Commit com corpo explicativo
```text
refactor(gerar-commit): move tabela de tipos para arquivo de referência

Mantém o SKILL.md mais enxuto para aproveitar o carregamento sob demanda
(progressive disclosure) e reduzir o consumo de contexto.
```

### Commit com mudança incompatível (breaking change)
```text
feat(skills)!: reorganiza skills dentro da pasta skills/

BREAKING CHANGE: o caminho registrado em skills.json precisa apontar
para `minhas skills/skills` em vez da raiz do repositório.
```

---

## Maus exemplos (evite)

| Ruim | Problema | Como melhorar |
| :--- | :--- | :--- |
| `ajustes` | Não explica o que mudou nem o tipo | `fix(readme): corrige link da seção de instalação` |
| `Atualizei o arquivo SKILL.md.` | Sem tipo, maiúscula, passado, ponto final | `docs(gerar-commit): detalha etapa de validação` |
| `feat: adiciona skill, arruma gitignore e muda readme` | Mistura assuntos diferentes | Separar em commits menores (`feat`, `chore`, `docs`) |
