"""Gerador de legendas ASS modernas (2 camadas + animação pop + palavras de destaque).

Módulo puro em Python que transforma `transcript.json` em um arquivo `.ass`
pronto para renderizar com FFmpeg + fontes embutidas em `resources/fonts/`:
- Camada 0 (opcional): sombra difusa suave atrás do bloco inteiro.
- Camada 1: texto principal com contorno nítido, destaque animado da palavra
  ativa (`\t`) e realce especial para `emphasis_words` (palavras-chave maiores
  e com cor vibrante).
- Suporta `mute_windows` para suprimir a legenda inferior durante Hero Callouts
  gigantes no centro (evitando texto duplicado na tela).
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any


def hex_to_ass_color(hex_color: str, alpha: int = 0) -> str:
    """Converte cor hex '#RRGGBB' para o formato ASS '&HAABBGGRR'."""
    cleaned = hex_color.strip().lstrip("#")
    if len(cleaned) != 6 or not re.fullmatch(r"[0-9a-fA-F]{6}", cleaned):
        raise ValueError(f"Cor hexadecimal inválida: {hex_color!r}. Use '#RRGGBB'.")
    if not (0 <= alpha <= 255):
        raise ValueError(f"Alpha deve estar entre 0 e 255, recebido: {alpha}")
    rr, gg, bb = cleaned[0:2], cleaned[2:4], cleaned[4:6]
    return f"&H{alpha:02X}{bb.upper()}{gg.upper()}{rr.upper()}"


def hex_to_ass_override(hex_color: str) -> str:
    """Converte '#RRGGBB' para tag inline ASS '&HBBGGRR&'."""
    cleaned = hex_color.strip().lstrip("#")
    if len(cleaned) != 6 or not re.fullmatch(r"[0-9a-fA-F]{6}", cleaned):
        raise ValueError(f"Cor hexadecimal inválida: {hex_color!r}. Use '#RRGGBB'.")
    rr, gg, bb = cleaned[0:2], cleaned[2:4], cleaned[4:6]
    return f"&H{bb.upper()}{gg.upper()}{rr.upper()}&"


def format_ass_time(seconds: float) -> str:
    """Formata segundos em 'H:MM:SS.cc' (centésimos), padrão ASS."""
    clamped = max(0.0, float(seconds))
    total_centis = int(round(clamped * 100))
    centis = total_centis % 100
    total_secs = total_centis // 100
    secs = total_secs % 60
    total_mins = total_secs // 60
    mins = total_mins % 60
    hours = total_mins // 60
    return f"{hours}:{mins:02d}:{secs:02d}.{centis:02d}"


def escape_ass_text(text: str) -> str:
    """Escapa caracteres reservados em texto ASS."""
    return text.replace("\\", r"\\").replace("{", r"\{").replace("}", r"\}")


def _normalize_word_key(word: str) -> str:
    return re.sub(r"[^\wáàâãéêíóôõúüç]", "", word.lower())


def _is_in_mute_window(start_s: float, end_s: float, mute_windows: list[tuple[float, float]]) -> bool:
    mid = (start_s + end_s) / 2.0
    for w_start, w_end in mute_windows:
        if w_start <= mid <= w_end:
            return True
    return False


def chunk_words(
    words: list[dict[str, Any]],
    max_words: int = 3,
    max_chars: int = 20,
    max_pause_s: float = 0.65,
) -> list[list[dict[str, Any]]]:
    """Agrupa palavras em blocos curtos respeitando pausas e limite visual."""
    chunks: list[list[dict[str, Any]]] = []
    current: list[dict[str, Any]] = []
    current_chars = 0

    for raw in words:
        word_text = str(raw.get("word", "")).strip()
        if not word_text:
            continue
        item = {
            "word": word_text,
            "start": float(raw["start"]),
            "end": max(float(raw["end"]), float(raw["start"]) + 0.04),
        }
        if "prob" in raw:
            item["prob"] = float(raw["prob"])

        if current:
            pause = item["start"] - current[-1]["end"]
            projected_chars = current_chars + 1 + len(word_text)
            prev_ends_sentence = current[-1]["word"].endswith((".", "!", "?", ";"))
            if (
                len(current) >= max_words
                or projected_chars > max_chars
                or pause > max_pause_s
                or prev_ends_sentence
            ):
                chunks.append(current)
                current = []
                current_chars = 0

        current.append(item)
        current_chars = len(word_text) if current_chars == 0 else current_chars + 1 + len(word_text)

    if current:
        chunks.append(current)

    return chunks


def build_ass_content(
    words: list[dict[str, Any]],
    preset: dict[str, Any],
    emphasis_words: list[str] | None = None,
    mute_windows: list[tuple[float, float]] | None = None,
) -> str:
    """Gera `.ass` moderno com 2 camadas, animação pop e realce de palavras-chave."""
    video_cfg = preset.get("video", {})
    sub_cfg = preset.get("subtitles", {})

    width = int(video_cfg.get("width", 1080))
    height = int(video_cfg.get("height", 1920))

    font_name = str(sub_cfg.get("font_name", "Montserrat ExtraBold"))
    font_size = int(sub_cfg.get("font_size", 66))
    bold_flag = -1 if bool(sub_cfg.get("bold", False)) else 0
    italic_flag = -1 if bool(sub_cfg.get("italic", False)) else 0
    spacing = float(sub_cfg.get("spacing", 1.5))

    base_hex = str(sub_cfg.get("base_color", "#FFFFFF"))
    active_hex = str(sub_cfg.get("active_color", "#FFE600"))
    emphasis_hex = str(sub_cfg.get("emphasis_color", active_hex))
    emphasis_active_hex = str(sub_cfg.get("emphasis_active_color", active_hex))
    emphasis_scale = int(sub_cfg.get("emphasis_scale_pct", 116))

    outline_hex = str(sub_cfg.get("outline_color", "#0D0D0D"))
    shadow_hex = str(sub_cfg.get("shadow_color", "#000000"))

    outline_width = float(sub_cfg.get("outline_width", 5))
    shadow_depth = float(sub_cfg.get("shadow_depth", 0))
    alignment = int(sub_cfg.get("alignment", 2))
    margin_h = int(sub_cfg.get("margin_h", 95))
    margin_v = int(sub_cfg.get("margin_v", 430))
    uppercase = bool(sub_cfg.get("uppercase", True))

    active_scale = int(sub_cfg.get("active_scale_pct", 106))
    active_pop_peak = int(sub_cfg.get("active_pop_peak_pct", max(active_scale + 6, 112)))
    animate_pop = bool(sub_cfg.get("animate_pop", True))

    soft_shadow_enabled = bool(sub_cfg.get("soft_shadow_enabled", True))
    soft_shadow_border = float(sub_cfg.get("soft_shadow_border", 10))
    soft_shadow_blur = float(sub_cfg.get("soft_shadow_blur", 5.0))
    soft_shadow_alpha = int(sub_cfg.get("soft_shadow_alpha", 90))

    max_words = int(sub_cfg.get("max_words_per_chunk", 3))
    max_chars = int(sub_cfg.get("max_chars_per_chunk", 20))
    max_pause = float(sub_cfg.get("max_pause_seconds", 0.65))

    primary_ass = hex_to_ass_color(base_hex, alpha=0)
    secondary_ass = hex_to_ass_color(active_hex, alpha=0)
    outline_ass = hex_to_ass_color(outline_hex, alpha=0)
    back_ass = hex_to_ass_color(shadow_hex, alpha=140)
    shadow_outline_ass = hex_to_ass_color(shadow_hex, alpha=soft_shadow_alpha)

    base_inline = hex_to_ass_override(base_hex)
    active_inline = hex_to_ass_override(active_hex)
    emph_inline = hex_to_ass_override(emphasis_hex)
    emph_active_inline = hex_to_ass_override(emphasis_active_hex)

    emph_set = {_normalize_word_key(w) for w in (emphasis_words or []) if _normalize_word_key(w)}
    mutes = mute_windows or []

    header = "\n".join([
        "[Script Info]",
        "Title: Legendas Modernas Shorts/Reels",
        "ScriptType: v4.00+",
        "WrapStyle: 2",
        "ScaledBorderAndShadow: yes",
        f"PlayResX: {width}",
        f"PlayResY: {height}",
        "",
        "[V4+ Styles]",
        (
            "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, "
            "OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, "
            "ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, "
            "Alignment, MarginL, MarginR, MarginV, Encoding"
        ),
        (
            f"Style: Shorts,{font_name},{font_size},{primary_ass},{secondary_ass},"
            f"{outline_ass},{back_ass},{bold_flag},{italic_flag},0,0,100,100,{spacing},0,1,"
            f"{outline_width},{shadow_depth},{alignment},{margin_h},{margin_h},{margin_v},1"
        ),
        (
            f"Style: ShortsShadow,{font_name},{font_size},&HFF000000,&HFF000000,"
            f"{shadow_outline_ass},&HFF000000,{bold_flag},{italic_flag},0,0,100,100,{spacing},0,1,"
            f"{soft_shadow_border},0,{alignment},{margin_h},{margin_h},{margin_v},1"
        ),
        "",
        "[Events]",
        "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text",
    ])

    filtered_words = [
        w for w in words
        if not _is_in_mute_window(float(w["start"]), float(w["end"]), mutes)
    ]

    chunks = chunk_words(
        filtered_words,
        max_words=max_words,
        max_chars=max_chars,
        max_pause_s=max_pause,
    )

    # Garante timestamps estritamente crescentes entre blocos para zero sobreposição na tela
    for c_idx in range(len(chunks) - 1):
        next_chunk_start = chunks[c_idx + 1][0]["start"]
        if chunks[c_idx][-1]["end"] > next_chunk_start:
            chunks[c_idx][-1]["end"] = max(chunks[c_idx][-1]["start"] + 0.04, next_chunk_start)

    events: list[str] = []
    for c_idx, chunk in enumerate(chunks):
        next_chunk_start = chunks[c_idx + 1][0]["start"] if c_idx + 1 < len(chunks) else None

        for idx, active_word in enumerate(chunk):
            start_s = active_word["start"]
            if idx + 1 < len(chunk):
                next_start = chunk[idx + 1]["start"]
                if next_start < active_word["end"]:
                    end_s = next_start
                elif (next_start - active_word["end"]) <= 0.25:
                    end_s = next_start
                else:
                    end_s = active_word["end"]
            else:
                end_s = active_word["end"]
                if next_chunk_start is not None and end_s > next_chunk_start:
                    end_s = next_chunk_start

            if end_s <= start_s:
                end_s = start_s + 0.04

            fg_tokens: list[str] = []
            shadow_tokens: list[str] = []

            for j, token in enumerate(chunk):
                label = token["word"].upper() if uppercase else token["word"]
                safe_label = escape_ass_text(label)
                is_emph = _normalize_word_key(token["word"]) in emph_set

                if j == idx:
                    color_tag = emph_active_inline if is_emph else active_inline
                    settle_sc = emphasis_scale if is_emph else active_scale
                    peak_sc = (emphasis_scale + 8) if is_emph else active_pop_peak
                    if animate_pop:
                        scale_anim = (
                            f"\\fscx100\\fscy100"
                            f"\\t(0,65,\\fscx{peak_sc}\\fscy{peak_sc})"
                            f"\\t(65,145,\\fscx{settle_sc}\\fscy{settle_sc})"
                        )
                    else:
                        scale_anim = f"\\fscx{settle_sc}\\fscy{settle_sc}"

                    fg_tokens.append(
                        f"{{\\c{color_tag}{scale_anim}}}{safe_label}{{\\c{base_inline}\\fscx100\\fscy100}}"
                    )
                    shadow_tokens.append(
                        f"{{{scale_anim}}}{safe_label}{{\\fscx100\\fscy100}}"
                    )
                elif is_emph:
                    sc = emphasis_scale - 6
                    fg_tokens.append(
                        f"{{\\c{emph_inline}\\fscx{sc}\\fscy{sc}}}{safe_label}{{\\c{base_inline}\\fscx100\\fscy100}}"
                    )
                    shadow_tokens.append(
                        f"{{\\fscx{sc}\\fscy{sc}}}{safe_label}{{\\fscx100\\fscy100}}"
                    )
                else:
                    fg_tokens.append(safe_label)
                    shadow_tokens.append(safe_label)

            t_start = format_ass_time(start_s)
            t_end = format_ass_time(end_s)

            # Camada 0 sincronizada 1:1 com as escalas/animações da Camada 1 (zero resquício!)
            if soft_shadow_enabled:
                shadow_line = f"{{\\blur{soft_shadow_blur}\\yshad5}}" + " ".join(shadow_tokens)
                events.append(f"Dialogue: 0,{t_start},{t_end},ShortsShadow,,0,0,0,,{shadow_line}")

            fg_line = " ".join(fg_tokens)
            events.append(f"Dialogue: 1,{t_start},{t_end},Shorts,,0,0,0,,{fg_line}")

    return header + "\n" + "\n".join(events) + "\n"


def generate_ass_from_transcript(
    transcript_path: str | Path,
    output_ass_path: str | Path,
    preset: dict[str, Any],
    emphasis_words: list[str] | None = None,
    mute_windows: list[tuple[float, float]] | None = None,
) -> Path:
    """Lê `transcript.json` e grava o arquivo `.ass` estilizado."""
    data = json.loads(Path(transcript_path).read_text(encoding="utf-8"))
    words = data.get("words", data) if isinstance(data, dict) else data
    if not isinstance(words, list):
        raise ValueError("Formato inválido de transcript.json: esperado lista de palavras ou {'words': [...]}.")

    content = build_ass_content(
        words,
        preset,
        emphasis_words=emphasis_words,
        mute_windows=mute_windows,
    )
    out_path = Path(output_ass_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(content, encoding="utf-8")
    return out_path
