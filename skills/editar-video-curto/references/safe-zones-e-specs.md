# Zonas Seguras (Safe Zones) e Especificações — TikTok & Instagram Reels

Referência rápida para garantir que legendas, títulos e rostos nunca fiquem
cobertos pelos botões e descrições dos aplicativos.

## Especificações técnicas recomendadas

| Parâmetro | Valor padrão | Motivo |
| :--- | :--- | :--- |
| Resolução | `1080 × 1920` (9:16) | Padrão nativo Full HD vertical sem recompressão agressiva |
| Frame rate | `30 fps` (ou `60 fps` para movimento rápido) | Leveza e fluidez consistente |
| Codec de vídeo | `H.264 (libx264)` + `yuv420p` | Compatibilidade universal iOS/Android/Web |
| Áudio | `AAC 192 kbps`, `-14 LUFS`, True Peak `-1.5 dBTP` | Volume competitivo sem estourar no celular |
| Container | `.mp4` com `-movflags +faststart` | Início imediato de reprodução |

## Zonas seguras em 1080 × 1920

| Região da tela | Faixa bloqueada pela UI | Regra prática |
| :--- | :--- | :--- |
| **Topo** | Primeiros `220 px` (`y: 0..220`) | Barra de status, abas "Seguindo / Para Você" e busca |
| **Base** | Últimos `380–420 px` (`y: 1500..1920`) | Nome do perfil, descrição/legenda do post e áudio |
| **Lateral direita** | Últimos `140–160 px` (`x: 920..1080`) | Ícones de curtir, comentar, salvar e compartilhar |
| **Lateral esquerda** | Primeiros `60 px` (`x: 0..60`) | Margem mínima de respiro |

### Como os presets respeitam essas zonas
* **`tiktok-impacto`** e **`reels-clean`**: usam `alignment: 2` (inferior-centro) com `margin_v: 420–440` e `margin_h: 90–100`, posicionando o texto logo acima da área de descrição e longe dos botões laterais.
* **`faceless-cinema`**: usa `alignment: 5` (centro exato da tela), a zona mais segura e de maior foco visual para vídeos com B-roll.

## Escolha do modo de enquadramento (`framing`)

* **`crop`**: preenche 100% da tela 9:16 cortando laterais excedentes — ideal para vídeos gravados na vertical ou falando para a câmera centralizado.
* **`blur-bg`**: mantém o quadro horizontal inteiro sem cortar nada e preenche topo/base com o próprio vídeo desfocado — ideal para tutoriais de tela, slides ou podcasts com 2 pessoas.
* **`fit`**: mantém o quadro inteiro com barras pretas.
