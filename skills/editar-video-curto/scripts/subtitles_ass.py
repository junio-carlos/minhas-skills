"""Gerador de legendas ASS estilo karaokê (palavra ativa destacada) para TikTok/Reels.

Módulo puro em Python (sem dependências externas) que transforma uma lista de
palavras com timestamps (`transcript.json`) em um arquivo `.ass` pronto para
queimar com FFmpeg respeitando as zonas seguras (safe zones) de vídeos 9:16.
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


def chunk_words(
    words: list[dict[str, Any]],
    max_words: int = 3,
    max_chars: int = 22,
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
) -> str:
    """Gera o conteúdo completo de um arquivo `.ass` com destaque palavra por palavra."""
    video_cfg = preset.get("video", {})
    sub_cfg = preset.get("subtitles", {})

    width = int(video_cfg.get("width", 1080))
    height = int(video_cfg.get("height", 1920))

    font_name = str(sub_cfg.get("font_name", "Arial Black"))
    font_size = int(sub_cfg.get("font_size", 74))
    base_hex = str(sub_cfg.get("base_color", "#FFFFFF"))
    active_hex = str(sub_cfg.get("active_color", "#FFE600"))
    outline_hex = str(sub_cfg.get("outline_color", "#000000"))
    shadow_hex = str(sub_cfg.get("shadow_color", "#000000"))

    outline_width = int(sub_cfg.get("outline_width", 6))
    shadow_depth = int(sub_cfg.get("shadow_depth", 3))
    alignment = int(sub_cfg.get("alignment", 2))  # 2=inferior-centro, 5=meio-centro
    margin_h = int(sub_cfg.get("margin_h", 90))
    margin_v = int(sub_cfg.get("margin_v", 420))  # acima da área de legenda do TikTok/Reels
    uppercase = bool(sub_cfg.get("uppercase", True))
    active_scale = int(sub_cfg.get("active_scale_pct", 108))
    max_words = int(sub_cfg.get("max_words_per_chunk", 3))
    max_chars = int(sub_cfg.get("max_chars_per_chunk", 22))
    max_pause = float(sub_cfg.get("max_pause_seconds", 0.65))

    primary_ass = hex_to_ass_color(base_hex, alpha=0)
    secondary_ass = hex_to_ass_color(active_hex, alpha=0)
    outline_ass = hex_to_ass_color(outline_hex, alpha=0)
    back_ass = hex_to_ass_color(shadow_hex, alpha=128)

    base_inline = hex_to_ass_override(base_hex)
    active_inline = hex_to_ass_override(active_hex)

    header = "\n".join([
        "[Script Info]",
        "Title: Legendas Dinâmicas Shorts/Reels",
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
            f"{outline_ass},{back_ass},-1,0,0,0,100,100,0,0,1,{outline_width},"
            f"{shadow_depth},{alignment},{margin_h},{margin_h},{margin_v},1"
        ),
        "",
        "[Events]",
        "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text",
    ])

    chunks = chunk_words(
        words,
        max_words=max_words,
        max_chars=max_chars,
        max_pause_s=max_pause,
    )

    events: list[str] = []
    for chunk in chunks:
        for idx, active_word in enumerate(chunk):
            start_s = active_word["start"]
            # Preenche micro-lacunas entre palavras do mesmo bloco para evitar piscar
            if idx + 1 < len(chunk):
                next_start = chunk[idx + 1]["start"]
                end_s = next_start if (next_start - active_word["end"]) <= 0.25 else active_word["end"]
            else:
                end_s = active_word["end"]

            if end_s <= start_s:
                end_s = start_s + 0.05

            rendered_tokens: list[str] = []
            for j, token in enumerate(chunk):
                label = token["word"].upper() if uppercase else token["word"]
                safe_label = escape_ass_text(label)
                if j == idx:
                    rendered_tokens.append(
                        f"{{\\c{active_inline}\\fscx{active_scale}\\fscy{active_scale}}}"
                        f"{safe_label}"
                        f"{{\\c{base_inline}\\fscx100\\fscy100}}"
                    )
                else:
                    rendered_tokens.append(safe_label)

            line_text = " ".join(rendered_tokens)
            events.append(
                f"Dialogue: 0,{format_ass_time(start_s)},{format_ass_time(end_s)},"
                f"Shorts,,0,0,0,,{line_text}"
            )

    return header + "\n" + "\n".join(events) + "\n"


def generate_ass_from_transcript(
    transcript_path: str | Path,
    output_ass_path: str | Path,
    preset: dict[str, Any],
) -> Path:
    """Lê `transcript.json` e grava o arquivo `.ass` estilizado."""
    data = json.loads(Path(transcript_path).read_text(encoding="utf-8"))
    words = data.get("words", data) if isinstance(data, dict) else data
    if not isinstance(words, list):
        raise ValueError("Formato inválido de transcript.json: esperado lista de palavras ou {'words': [...]}.")

    content = build_ass_content(words, preset)
    out_path = Path(output_ass_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(content, encoding="utf-8")
    return out_path
