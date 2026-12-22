# Arquitetura Modular e Plano de Evolução

Este motor foi desenhado em camadas desacopladas para que você nunca precise
jogar código fora ao evoluir o sistema.

## Contratos entre camadas

```text
[Fase 2: Skills de Conteúdo]  -->  roteiro / hooks / clips.json / storyboard.json
                                              │
                                              ▼
[Fase 1: Motor Python + FFmpeg] -->  video_pipeline.py
                                      ├─ 02_no_silence.mp4
                                      ├─ transcript.json  (timestamps palavra por palavra)
                                      ├─ subtitles.ass    (render rápido local)
                                      └─ final.mp4
                                              │
                                              ▼ (opcional na Fase 3)
[Fase 3: Remotion (React)]     -->  Consome o MESMO `transcript.json` + `preset.json`
                                    para renderizar animações avançadas, B-roll
                                    dinâmico e cards de gancho com identidade visual.
```

## Por que `transcript.json` é a peça-chave?

1. **Edição sem retranscrever:** corrigiu uma palavra no JSON? Basta rodar
   `video_pipeline.py subtitles` em segundos.
2. **Ponte com a Fase 2 (Copy & Distribuição):** a skill de legendas/carrossel
   lê o `transcript.json` do vídeo que você acabou de editar e gera
   automaticamente a legenda do post, o carrossel e os Stories sem você precisar
   explicar o vídeo de novo.
3. **Ponte com a Fase 3 (Remotion):** o Remotion recebe `transcript.json` via
   `--props` diretamente, sem mudar nada na etapa de corte e transcrição.

## Como criar um novo preset para outro perfil ou cliente

1. Copie qualquer arquivo em `resources/presets/` (ex.: `tiktok-impacto.json`)
   para `resources/presets/meu-cliente.json`.
2. Ajuste `base_color`, `active_color`, `font_name`, `framing` e
   `max_words_per_chunk`.
3. Passe `-p meu-cliente` em qualquer comando do `video_pipeline.py`.
