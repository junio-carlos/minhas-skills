---
name: editar-video-curto
description: >-
  Automatiza a edição de vídeos verticais 9:16 para TikTok e Instagram Reels
  (talking head, cortes de vídeos longos e faceless com B-roll) usando Python,
  FFmpeg, auto-editor e faster-whisper (large-v3-turbo) com revisão humana de
  transcrição antes do render final e legendas modernas em zonas seguras. Use
  esta skill quando o usuário pedir para editar vídeo curto, criar Reels ou
  TikTok automaticamente, remover silêncios, legendar vídeo palavra por palavra,
  revisar transcrição, recortar cortes de vídeo longo ou montar vídeo faceless.
---

# Edição Automatizada de Vídeos Curtos (TikTok & Reels)

Use o motor [video_pipeline.py](./scripts/video_pipeline.py), os presets em
`resources/presets/` e as fontes embutidas em `resources/fonts/` (`Montserrat
ExtraBold` e `Poppins ExtraBold`) para produzir vídeos `1080×1920` prontos para
publicação.

## Princípios obrigatórios desta skill

1. **Sempre revise a transcrição ANTES do render final (fluxo em 2 etapas):**
   use `prepare` → mostre a transcrição numerada com alertas `[REVISAR]` ao
   usuário → aguarde confirmação ou correções → execute `finalize`. Só use
   `process` direto em 1 passo se o usuário pedir explicitamente sem revisão.
2. **Pasta de saída sempre limpa:** arquivos temporários ficam em
   `%TEMP%\editar-video-curto\` e são removidos automaticamente ao final do
   `finalize`. Nunca deixe cópias extras, cortes não pedidos ou pastas `.work_*`
   dentro da pasta de vídeos editados do usuário.
3. **Sem cortes não solicitados:** processe o vídeo inteiro por padrão; só gere
   cortes específicos quando o usuário pedir.

## 1. Preparação e diagnóstico do ambiente

```powershell
$py = if (Test-Path "./scripts/.venv/Scripts/python.exe") { "./scripts/.venv/Scripts/python.exe" } else { "python" }
& $py ./scripts/video_pipeline.py doctor
```

- Se faltar `ffmpeg`, `auto-editor` ou `faster-whisper`, execute [setup.ps1](./scripts/setup.ps1).
- Para listar os estilos visuais disponíveis, rode `video_pipeline.py presets`.

## 2. Fluxo padrão — Vídeo curto com revisão pré-render (Talking Head)

Consulte [references/safe-zones-e-specs.md](./references/safe-zones-e-specs.md)
se precisar ajustar posição de legenda, áudio ou enquadramento.

### Etapa 1 — Preparar e transcrever (`prepare`)
```powershell
& $py ./scripts/video_pipeline.py prepare -i <entrada.mp4> -o <saida.mp4> -p tiktok-impacto --job-id <id>
```
- Corta silêncios com `auto-editor` (use `--no-silence-cut` se o vídeo já estiver
  no ritmo final).
- Transcreve com `faster-whisper` (`large-v3-turbo`, `beam_size=5`) registrando
  confiança por palavra.
- Gera `revisao-legenda.txt` no `%TEMP%` com linhas numeradas e alertas
  `# [REVISAR: palavra (xx%)]` onde a confiança do Whisper foi baixa.

### Revisão humana (obrigatória antes do render)
1. Leia `revisao-legenda.txt` e apresente ao usuário **todas as linhas
   numeradas**, destacando os trechos marcados com `[REVISAR]` e eventuais
   palavras obviamente trocadas (gírias, nomes próprios, estrangeirismos).
2. Pergunte se há correções (ex.: *"linha 4: troca X por Y"*) e qual preset ele
   prefere (`tiktok-impacto` com Montserrat caixa alta + amarelo, ou
   `reels-clean` com Poppins natural + verde-menta).
3. **Aguarde a aprovação do usuário** antes de rodar a Etapa 2.

### Etapa 2 — Direção criativa + Render final (`finalize`)

Para vídeos com estética viral e dinâmica (especialmente canais femininos com o
preset `rosa-chique`), monte um `creative-plan.json` (modelo em
[examples/creative-plan-exemplo.json](./examples/creative-plan-exemplo.json))
a partir da transcrição revisada contendo:
- `hook_banner`: título gigante no topo nos primeiros 5–6s com o tema do vídeo.
- `emphasis_words`: palavras-chave que ganham tamanho extra e destaque de cor.
- `topic_badges`: pílulas com ícones vetoriais (`watch`, `sparkle`, `volume_low`,
  `heart`, `crown`, `check`) disparadas quando cada novo tema começa.
- `hero_callouts`: palavras de pausa/clímax que surgem gigantes no centro em
  tipografia editorial (`DM Serif Display Italic`), deslizando da esquerda para
  a direita com aura rosa e subtexto cursivo (`Pacifico`).

```powershell
& $py ./scripts/video_pipeline.py finalize --job <id> --preset rosa-chique --creative-plan <creative-plan.json>
```
- Sincroniza as palavras corrigidas de volta nos timestamps originais.
- Gera legendas modernas (2 camadas com sombra difusa + animação pop elástica +
  fonte embutida via `fontsdir`) e compõe todos os overlays animados.
- Renderiza **apenas** o MP4 final (`1080×1920`, `30fps`, `yuv420p`, AAC `48 kHz`
  `-14 LUFS`, `+faststart`) e limpa o `%TEMP%` automaticamente.

## 3. Outros modos (quando solicitado pelo usuário)

- **Cortes de vídeo longo (`clips`):** analise a transcrição, aprove os
  intervalos com o usuário no formato [examples/clips-exemplo.json](./examples/clips-exemplo.json)
  e execute `video_pipeline.py clips -i <longo.mp4> -c <clips.json> -o <pasta>`.
- **Faceless / B-roll (`faceless`):** monte o storyboard baseado em
  [examples/storyboard-exemplo.json](./examples/storyboard-exemplo.json) e rode
  `video_pipeline.py faceless -s <storyboard.json> -o <saida.mp4> -p faceless-cinema`.

## 4. Validação obrigatória antes de entregar

1. Confirme pelo JSON de retorno (`probe`) do `finalize`:
   - `width: 1080`, `height: 1920`, `pix_fmt: yuv420p`
   - `audio.codec: aac`, `audio.sample_rate: 48000`
   - `temp_cleaned: true` e apenas o MP4 esperado na pasta de destino.
2. Nunca versione arquivos de mídia (`.mp4`, `.wav`, `.mp3`, `.ass`) no Git.

Para detalhes da evolução para Fase 2 (Skills de conteúdo) e Fase 3 (Remotion),
veja [references/arquitetura-e-evolucao.md](./references/arquitetura-e-evolucao.md).
