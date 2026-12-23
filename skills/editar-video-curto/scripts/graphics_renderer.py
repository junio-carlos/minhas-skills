"""Renderizador gráfico RGBA em alta definição (2x supersampling) para Reels/TikTok.

Gera overlays transparentes reutilizáveis a partir de um `creative-plan.json`:
1. `render_hook_banner`   - Banner editorial gigante no topo (ex.: COISAS QUE ACHO CHIQUE)
2. `render_topic_badge`   - Card pílula feminino com ícone vetorial desenhado em alta definição
3. `render_hero_callout`  - Palavra-impacto gigante editorial (ex.: Terapia) com brilho e
                            subtexto cursivo para deslizar da esquerda para a direita.
"""

from __future__ import annotations

import math
from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw, ImageFilter, ImageFont

from presets import FONTS_DIR


def _hex_to_rgba(hex_color: str, alpha: int = 255) -> tuple[int, int, int, int]:
    c = hex_color.strip().lstrip("#")
    return (int(c[0:2], 16), int(c[2:4], 16), int(c[4:6], 16), alpha)


def _load_font(filename: str, size: int) -> ImageFont.FreeTypeFont:
    path = FONTS_DIR / filename
    if path.exists():
        return ImageFont.truetype(str(path), size=size)
    # Fallback seguro caso rode fora da estrutura padrão
    for alt in ("Poppins-ExtraBold.ttf", "Montserrat-ExtraBold.ttf"):
        alt_p = FONTS_DIR / alt
        if alt_p.exists():
            return ImageFont.truetype(str(alt_p), size=size)
    return ImageFont.load_default()  # type: ignore[return-value]


def _draw_sparkle(
    draw: ImageDraw.ImageDraw,
    cx: float,
    cy: float,
    radius: float,
    color: tuple[int, int, int, int],
) -> None:
    """Desenha uma estrelinha editorial de 4 pontas (✦) bem afiada."""
    inner = radius * 0.24
    pts = [
        (cx, cy - radius),
        (cx + inner, cy - inner),
        (cx + radius, cy),
        (cx + inner, cy + inner),
        (cx, cy + radius),
        (cx - inner, cy + inner),
        (cx - radius, cy),
        (cx - inner, cy - inner),
    ]
    draw.polygon(pts, fill=color)


def _draw_heart(
    draw: ImageDraw.ImageDraw,
    cx: float,
    cy: float,
    r: float,
    color: tuple[int, int, int, int],
) -> None:
    """Desenha um coração suave de alta resolução usando curva paramétrica."""
    pts: list[tuple[float, float]] = []
    for deg in range(0, 360, 5):
        t = math.radians(deg)
        hx = 16 * (math.sin(t) ** 3)
        hy = -(13 * math.cos(t) - 5 * math.cos(2 * t) - 2 * math.cos(3 * t) - math.cos(4 * t))
        pts.append((cx + hx * (r / 17.5), cy + hy * (r / 17.5) + r * 0.08))
    draw.polygon(pts, fill=color)


def draw_vector_icon(
    draw: ImageDraw.ImageDraw,
    icon_name: str,
    cx: float,
    cy: float,
    r: float,
    color: tuple[int, int, int, int] = (255, 255, 255, 255),
) -> None:
    """Desenha ícones vetoriais nítidos dentro do medalhão do badge temático."""
    name = icon_name.strip().lower()
    lw = max(3, int(round(r * 0.16)))

    if name in {"watch", "clock", "relogio"}:
        # Mostrador de relógio analógico elegante
        draw.ellipse([cx - r, cy - r, cx + r, cy + r], outline=color, width=lw)
        # Marcadores 12, 3, 6, 9
        for angle_deg in (0, 90, 180, 270):
            a = math.radians(angle_deg)
            x1 = cx + math.cos(a) * r * 0.72
            y1 = cy + math.sin(a) * r * 0.72
            x2 = cx + math.cos(a) * r * 0.86
            y2 = cy + math.sin(a) * r * 0.86
            draw.line([(x1, y1), (x2, y2)], fill=color, width=max(2, lw - 1))
        # Ponteiros (10h10 - clássico de relojoaria de luxo!)
        draw.line([(cx, cy), (cx - r * 0.42, cy - r * 0.30)], fill=color, width=lw)
        draw.line([(cx, cy), (cx + r * 0.50, cy - r * 0.45)], fill=color, width=max(2, lw - 1))
        dot_r = lw * 0.7
        draw.ellipse([cx - dot_r, cy - dot_r, cx + dot_r, cy + dot_r], fill=color)
        return

    if name in {"sparkle", "sparkles", "brilho", "educacao"}:
        _draw_sparkle(draw, cx - r * 0.18, cy + r * 0.08, r * 0.78, color)
        _draw_sparkle(draw, cx + r * 0.56, cy - r * 0.48, r * 0.38, color)
        _draw_sparkle(draw, cx + r * 0.50, cy + r * 0.52, r * 0.24, color)
        return

    if name in {"volume_low", "quiet", "silencio", "falar_baixo"}:
        # Alto-falante minimalista + 1 onda sonora delicada
        poly = [
            (cx - r * 0.78, cy - r * 0.28),
            (cx - r * 0.38, cy - r * 0.28),
            (cx + r * 0.05, cy - r * 0.66),
            (cx + r * 0.05, cy + r * 0.66),
            (cx - r * 0.38, cy + r * 0.28),
            (cx - r * 0.78, cy + r * 0.28),
        ]
        draw.polygon(poly, fill=color)
        # Onda suave pequena (som baixo/calmo)
        arc_r = r * 0.48
        draw.arc(
            [cx - arc_r * 0.1, cy - arc_r, cx + arc_r * 1.4, cy + arc_r],
            start=-48,
            end=48,
            fill=color,
            width=lw,
        )
        _draw_sparkle(draw, cx + r * 0.76, cy - r * 0.55, r * 0.26, color)
        return

    if name in {"heart", "heart_mind", "terapia", "autocuidado"}:
        _draw_heart(draw, cx, cy + r * 0.04, r * 0.86, color)
        _draw_sparkle(draw, cx + r * 0.68, cy - r * 0.62, r * 0.30, (255, 240, 247, 255))
        return

    if name in {"crown", "coroa", "chique"}:
        pts = [
            (cx - r * 0.82, cy + r * 0.52),
            (cx - r * 0.90, cy - r * 0.26),
            (cx - r * 0.34, cy + r * 0.08),
            (cx, cy - r * 0.62),
            (cx + r * 0.34, cy + r * 0.08),
            (cx + r * 0.90, cy - r * 0.26),
            (cx + r * 0.82, cy + r * 0.52),
        ]
        draw.polygon(pts, fill=color)
        return

    if name in {"check", "ok"}:
        draw.line(
            [
                (cx - r * 0.65, cy + r * 0.05),
                (cx - r * 0.15, cy + r * 0.55),
                (cx + r * 0.72, cy - r * 0.48),
            ],
            fill=color,
            width=lw + 2,
            joint="curve",
        )
        return

    # Padrão elegante: estrela editorial
    _draw_sparkle(draw, cx, cy, r * 0.85, color)


def _draw_vertical_gradient_rounded_rect(
    size: tuple[int, int],
    box: tuple[int, int, int, int],
    radius: int,
    top_rgba: tuple[int, int, int, int],
    bottom_rgba: tuple[int, int, int, int],
) -> Image.Image:
    """Cria um retângulo arredondado preenchido com gradiente vertical suave."""
    w, h = size
    x0, y0, x1, y1 = box
    grad = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    g_draw = ImageDraw.Draw(grad)
    span = max(1, y1 - y0)
    for y in range(y0, y1 + 1):
        t = (y - y0) / span
        r = int(top_rgba[0] + (bottom_rgba[0] - top_rgba[0]) * t)
        g = int(top_rgba[1] + (bottom_rgba[1] - top_rgba[1]) * t)
        b = int(top_rgba[2] + (bottom_rgba[2] - top_rgba[2]) * t)
        a = int(top_rgba[3] + (bottom_rgba[3] - top_rgba[3]) * t)
        g_draw.line([(x0, y), (x1, y)], fill=(r, g, b, a))

    mask = Image.new("L", (w, h), 0)
    m_draw = ImageDraw.Draw(mask)
    m_draw.rounded_rectangle(box, radius=radius, fill=255)

    out = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    out.paste(grad, (0, 0), mask)
    return out


def render_hook_banner(spec: dict[str, Any], out_png: str | Path) -> Path:
    """Renderiza banner editorial gigante de abertura no topo (ex.: COISAS QUE ACHO CHIQUE)."""
    scale = 2
    out_w, out_h = 960, 360
    w, h = out_w * scale, out_h * scale

    top_line = str(spec.get("top_line", "COISAS QUE ACHO")).strip().upper()
    highlight = str(spec.get("highlight", "CHIQUE")).strip()
    kicker = str(spec.get("kicker", "")).strip().upper()

    primary_top = _hex_to_rgba(spec.get("gradient_top", "#FF6BA8"), 232)
    primary_bot = _hex_to_rgba(spec.get("gradient_bottom", "#C9186A"), 240)
    border_rgba = _hex_to_rgba(spec.get("border_color", "#FFE3F0"), 235)
    glow_rgba = _hex_to_rgba(spec.get("glow_color", "#FF2E88"), 135)

    canvas = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    pad_x, pad_y = 64, 58
    card_box = (pad_x, pad_y, w - pad_x, h - pad_y)

    # 1. Sombra/halo rosa suave projetado atrás do card
    shadow_layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    s_draw = ImageDraw.Draw(shadow_layer)
    s_draw.rounded_rectangle(
        (pad_x, pad_y + 18, w - pad_x, h - pad_y + 18),
        radius=96,
        fill=glow_rgba,
    )
    shadow_layer = shadow_layer.filter(ImageFilter.GaussianBlur(radius=34))
    canvas = Image.alpha_composite(canvas, shadow_layer)

    # 2. Corpo do card com gradiente rosa sofisticado
    card = _draw_vertical_gradient_rounded_rect(
        (w, h), card_box, radius=96, top_rgba=primary_top, bottom_rgba=primary_bot
    )
    canvas = Image.alpha_composite(canvas, card)

    # 3. Brilho vítreo delicado na metade superior do card
    gloss = _draw_vertical_gradient_rounded_rect(
        (w, h),
        (pad_x + 12, pad_y + 10, w - pad_x - 12, (pad_y + h - pad_y) // 2 + 12),
        radius=84,
        top_rgba=(255, 255, 255, 65),
        bottom_rgba=(255, 255, 255, 0),
    )
    canvas = Image.alpha_composite(canvas, gloss)

    draw = ImageDraw.Draw(canvas)
    draw.rounded_rectangle(card_box, radius=96, outline=border_rgba, width=7)

    # 4. Estrelinhas editoriais nos cantos
    _draw_sparkle(draw, pad_x + 76, pad_y + 72, 34, (255, 245, 250, 240))
    _draw_sparkle(draw, pad_x + 122, pad_y + 110, 16, (255, 214, 232, 220))
    _draw_sparkle(draw, w - pad_x - 76, h - pad_y - 72, 38, (255, 245, 250, 245))
    _draw_sparkle(draw, w - pad_x - 128, h - pad_y - 114, 18, (255, 214, 232, 220))

    # 5. Kicker opcional no topo da borda (pequena pílula branca-rosa)
    if kicker:
        f_kick = _load_font("Poppins-ExtraBold.ttf", 34)
        kb = draw.textbbox((0, 0), kicker, font=f_kick)
        kw = kb[2] - kb[0]
        kh = kb[3] - kb[1]
        pill_w = kw + 74
        pill_h = kh + 34
        px0 = (w - pill_w) // 2
        py0 = pad_y - pill_h // 2 + 6
        draw.rounded_rectangle(
            (px0, py0, px0 + pill_w, py0 + pill_h),
            radius=pill_h // 2,
            fill=(255, 245, 250, 248),
            outline=(255, 130, 182, 240),
            width=4,
        )
        draw.text(
            (w // 2, py0 + pill_h // 2 - 2),
            kicker,
            font=f_kick,
            fill=(160, 18, 84, 255),
            anchor="mm",
        )

    # 6. Linha 1: COISAS QUE ACHO (sans limpa e bem espaçada)
    f_top = _load_font("Poppins-ExtraBold.ttf", 72)
    top_y = pad_y + 136
    draw.text((w // 2 + 4, top_y + 6), top_line, font=f_top, fill=(84, 8, 46, 150), anchor="mm")
    draw.text((w // 2, top_y), top_line, font=f_top, fill=(255, 244, 249, 255), anchor="mm")

    # 7. Linha 2: CHIQUE gigante em DM Serif Display Italic com glow luxuoso
    f_big = _load_font("DMSerifDisplay-Italic.ttf", 224)
    big_y = h - pad_y - 200

    # Glow branco-rosado suave atrás da palavra principal
    text_glow = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    tg_draw = ImageDraw.Draw(text_glow)
    tg_draw.text((w // 2, big_y), highlight, font=f_big, fill=(255, 210, 232, 210), anchor="mm")
    text_glow = text_glow.filter(ImageFilter.GaussianBlur(radius=18))
    canvas = Image.alpha_composite(canvas, text_glow)

    draw = ImageDraw.Draw(canvas)
    draw.text(
        (w // 2 + 6, big_y + 10),
        highlight,
        font=f_big,
        fill=(74, 10, 42, 190),
        anchor="mm",
        stroke_width=10,
        stroke_fill=(74, 10, 42, 190),
    )
    draw.text(
        (w // 2, big_y),
        highlight,
        font=f_big,
        fill=(255, 255, 255, 255),
        anchor="mm",
        stroke_width=5,
        stroke_fill=(115, 16, 66, 220),
    )

    # Linha decorativa fina abaixo da palavra-estrela (com folga para descendentes como Q/g/p)
    bb = draw.textbbox((w // 2, big_y), highlight, font=f_big, anchor="mm")
    line_y = min(h - pad_y - 34, bb[3] + 22)
    draw.rounded_rectangle(
        (bb[0] + 28, line_y, bb[2] - 28, line_y + 7),
        radius=4,
        fill=(255, 226, 240, 225),
    )

    final_img = canvas.resize((out_w, out_h), Image.Resampling.LANCZOS)
    out_path = Path(out_png)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    final_img.save(out_path, format="PNG")
    return out_path


def render_topic_badge(spec: dict[str, Any], out_png: str | Path) -> Path:
    """Renderiza pílula flutuante feminina com ícone vetorial para mudança de tema."""
    scale = 2
    label = str(spec.get("label", "Novo tema")).strip()
    icon = str(spec.get("icon", "sparkle")).strip()
    accent_hex = str(spec.get("accent_color", "#FF4D94"))

    f_label = _load_font("Poppins-ExtraBold.ttf", 48 * scale)
    tmp = Image.new("RGBA", (10, 10), (0, 0, 0, 0))
    t_draw = ImageDraw.Draw(tmp)
    tb = t_draw.textbbox((0, 0), label, font=f_label)
    text_w = tb[2] - tb[0]

    circle_d = 94 * scale
    pad_l = 22 * scale
    gap = 24 * scale
    pad_r = 44 * scale
    margin = 26 * scale

    pill_w = pad_l + circle_d + gap + text_w + pad_r
    pill_h = 122 * scale
    w = pill_w + margin * 2
    h = pill_h + margin * 2

    canvas = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    box = (margin, margin, w - margin, h - margin)

    # Sombra suave
    sh = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    ImageDraw.Draw(sh).rounded_rectangle(
        (margin, margin + 12, w - margin, h - margin + 12),
        radius=pill_h // 2,
        fill=(48, 6, 30, 145),
    )
    sh = sh.filter(ImageFilter.GaussianBlur(radius=22))
    canvas = Image.alpha_composite(canvas, sh)

    # Corpo berry-glass translúcido
    pill = _draw_vertical_gradient_rounded_rect(
        (w, h),
        box,
        radius=pill_h // 2,
        top_rgba=(92, 18, 56, 232),
        bottom_rgba=(58, 10, 36, 238),
    )
    canvas = Image.alpha_composite(canvas, pill)

    draw = ImageDraw.Draw(canvas)
    draw.rounded_rectangle(
        box,
        radius=pill_h // 2,
        outline=_hex_to_rgba("#FF94C2", 235),
        width=5,
    )

    # Medalhão circular pink vibrante à esquerda
    cx = margin + pad_l + circle_d / 2
    cy = h / 2
    cr = circle_d / 2
    draw.ellipse(
        [cx - cr, cy - cr, cx + cr, cy + cr],
        fill=_hex_to_rgba(accent_hex, 255),
        outline=(255, 230, 242, 230),
        width=4,
    )
    draw_vector_icon(draw, icon, cx, cy, cr * 0.54, color=(255, 255, 255, 255))

    # Texto do tema
    text_x = margin + pad_l + circle_d + gap
    draw.text((text_x, cy - 2), label, font=f_label, fill=(255, 246, 250, 255), anchor="lm")

    final_img = canvas.resize((w // scale, h // scale), Image.Resampling.LANCZOS)
    out_path = Path(out_png)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    final_img.save(out_path, format="PNG")
    return out_path


def render_hero_callout(spec: dict[str, Any], out_png: str | Path) -> Path:
    """Renderiza palavra-impacto gigante editorial (ex.: Terapia) com aura rosa e subtexto."""
    scale = 2
    out_w, out_h = 980, 380
    w, h = out_w * scale, out_h * scale

    text = str(spec.get("text", "Terapia")).strip()
    subtitle = str(spec.get("subtitle", "")).strip()
    accent_hex = str(spec.get("accent_color", "#FF4D94"))

    canvas = Image.new("RGBA", (w, h), (0, 0, 0, 0))

    # 1. Aura/brilho rosa difuso atrás da palavra
    aura = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    a_draw = ImageDraw.Draw(aura)
    a_draw.ellipse(
        [150, 80, w - 150, h - 80],
        fill=_hex_to_rgba(accent_hex, 155),
    )
    a_draw.ellipse(
        [280, 140, w - 280, h - 140],
        fill=(255, 180, 215, 145),
    )
    aura = aura.filter(ImageFilter.GaussianBlur(radius=76))
    canvas = Image.alpha_composite(canvas, aura)

    # 2. Auto-ajuste de fonte para palavras mais curtas ou mais longas
    base_size = 276 if len(text) <= 9 else 216
    f_hero = _load_font("DMSerifDisplay-Italic.ttf", base_size)
    probe_draw = ImageDraw.Draw(canvas)
    tb = probe_draw.textbbox((0, 0), text, font=f_hero)
    while (tb[2] - tb[0]) > (w - 220) and base_size > 120:
        base_size -= 14
        f_hero = _load_font("DMSerifDisplay-Italic.ttf", base_size)
        tb = probe_draw.textbbox((0, 0), text, font=f_hero)

    hero_y = h // 2 - (56 if subtitle else 0)

    # 3. Halo luminoso no texto
    t_glow = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    ImageDraw.Draw(t_glow).text(
        (w // 2, hero_y),
        text,
        font=f_hero,
        fill=_hex_to_rgba("#FF6BA8", 230),
        anchor="mm",
        stroke_width=20,
        stroke_fill=_hex_to_rgba("#FF2E88", 210),
    )
    t_glow = t_glow.filter(ImageFilter.GaussianBlur(radius=22))
    canvas = Image.alpha_composite(canvas, t_glow)

    draw = ImageDraw.Draw(canvas)
    # Contorno vinho luxuoso + preenchimento branco pérola luminoso
    draw.text(
        (w // 2 + 8, hero_y + 12),
        text,
        font=f_hero,
        fill=(72, 10, 42, 220),
        anchor="mm",
        stroke_width=18,
        stroke_fill=(72, 10, 42, 220),
    )
    draw.text(
        (w // 2, hero_y),
        text,
        font=f_hero,
        fill=(255, 250, 252, 255),
        anchor="mm",
        stroke_width=12,
        stroke_fill=(115, 16, 68, 255),
    )

    # 4. Estrelinhas delicadas flutuando ao redor da palavra
    bb = draw.textbbox((w // 2, hero_y), text, font=f_hero, anchor="mm")
    _draw_sparkle(draw, max(90, bb[0] - 46), max(80, bb[1] + 24), 44, (255, 240, 248, 255))
    _draw_sparkle(draw, max(120, bb[0] - 92), bb[1] + 84, 22, (255, 185, 218, 240))
    _draw_sparkle(draw, min(w - 90, bb[2] + 46), max(90, bb[1] + 54), 38, (255, 240, 248, 255))
    _draw_sparkle(draw, min(w - 110, bb[2] + 84), min(h - 90, bb[3] - 28), 26, (255, 198, 224, 240))

    # 5. Subtexto feminino cursivo (Pacifico) abaixo com pílula sutil
    if subtitle:
        f_sub = _load_font("Pacifico-Regular.ttf", 82)
        sub_y = min(h - 92, bb[3] + 104)
        sb = draw.textbbox((w // 2, sub_y), subtitle, font=f_sub, anchor="mm")
        draw.rounded_rectangle(
            (sb[0] - 48, sb[1] - 18, sb[2] + 48, sb[3] + 24),
            radius=48,
            fill=(88, 14, 54, 205),
            outline=(255, 178, 214, 225),
            width=4,
        )
        draw.text(
            (w // 2, sub_y),
            subtitle,
            font=f_sub,
            fill=(255, 224, 238, 255),
            anchor="mm",
        )

    final_img = canvas.resize((out_w, out_h), Image.Resampling.LANCZOS)
    out_path = Path(out_png)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    final_img.save(out_path, format="PNG")
    return out_path


def render_creative_assets(
    creative_plan: dict[str, Any],
    assets_dir: str | Path,
) -> list[dict[str, Any]]:
    """Renderiza todos os overlays do `creative-plan.json` e retorna specs prontos para FFmpeg."""
    out_dir = Path(assets_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    overlays: list[dict[str, Any]] = []

    hook = creative_plan.get("hook_banner")
    if hook:
        png = render_hook_banner(hook, out_dir / "overlay_hook.png")
        overlays.append(
            {
                "kind": "hook_banner",
                "png": str(png),
                "start": float(hook.get("start", 0.0)),
                "end": float(hook.get("end", 6.0)),
                "y": int(hook.get("y", 185)),
                "motion": str(hook.get("motion", "drop-float")),
            }
        )

    for idx, badge in enumerate(creative_plan.get("topic_badges", []), start=1):
        png = render_topic_badge(badge, out_dir / f"overlay_badge_{idx:02d}.png")
        overlays.append(
            {
                "kind": "topic_badge",
                "png": str(png),
                "start": float(badge["start"]),
                "end": float(badge["end"]),
                "y": int(badge.get("y", 230)),
                "motion": str(badge.get("motion", "slide-top")),
            }
        )

    for idx, callout in enumerate(creative_plan.get("hero_callouts", []), start=1):
        png = render_hero_callout(callout, out_dir / f"overlay_hero_{idx:02d}.png")
        overlays.append(
            {
                "kind": "hero_callout",
                "png": str(png),
                "start": float(callout["start"]),
                "end": float(callout["end"]),
                "y": int(callout.get("y", 740)),
                "motion": str(callout.get("motion", "left-to-right")),
            }
        )

    return overlays
