---
name: editar-video-curto
description: >-
  Automatiza a edição de vídeos verticais 9:16 para TikTok e Instagram Reels
  (talking head, cortes de vídeos longos e faceless com B-roll) usando Python,
  FFmpeg, auto-editor e faster-whisper com legendas karaokê em zonas seguras.
  Use esta skill quando o usuário pedir para editar vídeo curto, criar Reels ou
  TikTok automaticamente, remover silêncios, legendar vídeo palavra por palavra,
  recortar cortes de vídeo longo ou montar vídeo faceless.
---

# Edição Automatizada de Vídeos Curtos (TikTok & Reels)

Use o motor [video_pipeline.py](./scripts/video_pipeline.py) e os presets em
`resources/presets/` para transformar vídeos brutos, vídeos longos ou
storyboards em arquivos MP4 `1080x1920` prontos para publicação.

## 1. Preparação e diagnóstico do ambiente

Antes de rodar a edição pela primeira vez em uma máquina, execute o diagnóstico:

```powershell
# Prefira o Python do ambiente virtual se existir:
$py = if (Test-Path "./scripts/.venv/Scripts/python.exe") { "./scripts/.venv/Scripts/python.exe" } else { "python" }
& $py ./scripts/video_pipeline.py doctor
```

- Se `ffmpeg`, `auto-editor` ou `faster-whisper` estiverem ausentes, oriente ou
  execute [setup.ps1](./scripts/setup.ps1) (instala Python 3.12, FFmpeg e cria o
  `.venv` isolado).
- Para listar os estilos visuais disponíveis, rode `video_pipeline.py presets`.

## 2. Escolha o fluxo de acordo com o formato do vídeo

Consulte [references/safe-zones-e-specs.md](./references/safe-zones-e-specs.md)
se o usuário pedir ajustes finos de posição de legenda, áudio ou enquadramento.

### Fluxo A — Talking Head (vídeo único gravado falando para a câmera)
1. Inspecione o arquivo de entrada: `video_pipeline.py probe <video.mp4>`.
2. Escolha o preset (`tiktok-impacto` para retenção alta ou `reels-clean` para
   conteúdo educativo/autoridade).
3. Execute o pipeline completo:
   ```powershell
   & $py ./scripts/video_pipeline.py process -i <entrada.mp4> -o <saida.mp4> -p tiktok-impacto
   ```
4. **Revisão rápida de legenda (recomendado):** abra o `transcript.json` gerado
   na pasta `.work_<nome>/`, corrija nomes próprios, siglas ou gírias e re-queime
   sem retranscrever:
   ```powershell
   & $py ./scripts/video_pipeline.py subtitles -t <work/transcript.json> -a <work/subtitles.ass> -p tiktok-impacto -v <work/02_no_silence.mp4> -o <saida.mp4>
   ```

### Fluxo B — Cortes de vídeo longo (podcast, live, YouTube)
1. Se o usuário ainda não escolheu os minutos exatos, gere/leia a transcrição e
   proponha de 3 a 5 trechos com **gancho forte nos primeiros 3 segundos** e
   duração entre **25s e 60s**.
2. Salve os intervalos aprovados em um JSON no formato de
   [examples/clips-exemplo.json](./examples/clips-exemplo.json).
3. Execute em lote (use `--framing blur-bg` se o vídeo original for horizontal
   com gráficos/tela que não podem ser cortados):
   ```powershell
   & $py ./scripts/video_pipeline.py clips -i <video_longo.mp4> -c <clips.json> -o <pasta_cortes> -p tiktok-impacto
   ```

### Fluxo C — Faceless / B-roll (sem aparecer na câmera)
1. Monte um storyboard JSON baseado em
   [examples/storyboard-exemplo.json](./examples/storyboard-exemplo.json) com
   `narration_text` (voz neural em português via `edge-tts`) ou `narration_audio`
   + lista de cenas (`assets/*.jpg` ou `*.mp4`) + trilha sonora opcional.
2. Execute:
   ```powershell
   & $py ./scripts/video_pipeline.py faceless -s <storyboard.json> -o <saida.mp4> -p faceless-cinema
   ```

## 3. Regras de qualidade e validação obrigatória

Antes de entregar o vídeo final ao usuário:
1. Rode `video_pipeline.py probe <saida.mp4>` e verifique:
   - Resolução exata `1080x1920` (`pix_fmt: yuv420p`).
   - Duração coerente com o corte/roteiro (sem vídeo travado ou mudo).
   - Trilha de áudio presente (`aac`) e normalizada (`-14 LUFS`).
2. Nunca suba arquivos de vídeo brutos ou renderizados (`.mp4`, `.mov`, `.wav`)
   para o repositório Git.
3. Deixe o vídeo final para **revisão e publicação humana** — nunca automatize
   spam, curtidas ou comentários via bots.

## 4. Evolução futura

Para detalhes de como o contrato `transcript.json` + `presets/*.json` conecta
este motor às Skills de conteúdo (Fase 2) e ao Remotion (Fase 3), consulte
[references/arquitetura-e-evolucao.md](./references/arquitetura-e-evolucao.md).
