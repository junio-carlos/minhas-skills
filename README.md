# Minhas Skills (Antigravity)

Repositório pessoal de **Skills** e ferramentas modulares para ensinar fluxos de trabalho ao agente Antigravity.

## Estrutura do repositório

```text
minhas skills/
├── .agents/
│   └── skills.json                  # Registra a pasta skills/ neste workspace
├── skills/
│   ├── gerar-commit/                # Gera commits em português (Conventional Commits)
│   │   ├── SKILL.md
│   │   ├── examples/
│   │   └── references/
│   └── editar-video-curto/          # Motor + skill de edição automatizada 9:16 (TikTok/Reels)
│       ├── SKILL.md
│       ├── scripts/                 # Motor Python, gerador ASS, setup.ps1 e testes
│       ├── resources/presets/       # Presets visuais reutilizáveis (JSON)
│       ├── examples/                # Exemplos de clips.json e storyboard.json
│       └── references/              # Safe zones, specs e arquitetura evolutiva
├── .gitignore
└── README.md
```

## Skills disponíveis

| Skill | Descrição |
| :--- | :--- |
| `gerar-commit` | Analisa o diff do Git e gera mensagens em português no padrão Conventional Commits com checagem de segurança. |
| `editar-video-curto` | Pipeline automatizado para TikTok e Instagram Reels (talking head, cortes de vídeo longo e faceless) com corte de silêncio, enquadramento 9:16, normalização de áudio e legendas karaokê. |

## Como adicionar uma nova skill

1. Crie uma pasta dentro de `skills/<nome-da-skill>/` (em minúsculas, separada por hífen).
2. Crie o arquivo `SKILL.md` com o frontmatter YAML (`name` e `description`) e as instruções passo a passo.
3. Opcionalmente, adicione `scripts/`, `references/`, `examples/` ou `resources/` e linke a partir do `SKILL.md`.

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
