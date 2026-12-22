# Minhas Skills (Antigravity)

Repositório pessoal de **Skills** para customizar e ensinar fluxos de trabalho ao agente Antigravity.

## Estrutura do repositório

```text
minhas skills/
├── .agents/
│   └── skills.json           # Registra a pasta skills/ neste workspace
├── skills/
│   └── gerar-commit/         # Primeira skill: gerador de commits
│       ├── SKILL.md
│       ├── examples/
│       └── references/
├── .gitignore
└── README.md
```

## Skills disponíveis

| Skill | Descrição |
| :--- | :--- |
| `gerar-commit` | Analisa o diff do Git e gera mensagens em português no padrão Conventional Commits com checagem de segurança. |

## Como adicionar uma nova skill

1. Crie uma pasta dentro de `skills/<nome-da-skill>/` (em minúsculas, separada por hífen).
2. Crie o arquivo `SKILL.md` com o frontmatter YAML (`name` e `description`) e as instruções passo a passo.
3. Opcionalmente, adicione `references/`, `examples/`, `scripts/` ou `resources/` e linke a partir do `SKILL.md`.

## Uso global em qualquer projeto

Para que todas as skills da pasta `skills/` fiquem disponíveis automaticamente em qualquer workspace da sua máquina, registre o diretório em `~/.gemini/config/skills.json`:

```json
{
  "entries": [
    {
      "path": "~/Documents/minhas skills/skills"
    }
  ]
}
```
