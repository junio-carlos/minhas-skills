"""Fluxo de revisão humana de transcrição antes da renderização final.

Exporta `transcript.json` como um arquivo numerado legível (`revisao-legenda.txt`),
destacando palavras com baixa confiança do Whisper (`prob < threshold`), e depois
sincroniza as correções feitas pelo usuário de volta nos timestamps palavra por
palavra sem precisar retranscrever o vídeo.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any


def _fmt_mmss(seconds: float) -> str:
    s = max(0.0, float(seconds))
    mins = int(s // 60)
    rem = s - mins * 60
    return f"{mins:02d}:{rem:04.1f}"


def group_words_for_review(
    words: list[dict[str, Any]],
    max_words_per_line: int = 10,
    max_pause_s: float = 0.85,
) -> list[list[dict[str, Any]]]:
    """Agrupa palavras em frases curtas e fáceis de revisar."""
    lines: list[list[dict[str, Any]]] = []
    current: list[dict[str, Any]] = []

    for raw in words:
        text = str(raw.get("word", "")).strip()
        if not text:
            continue
        item = {
            "word": text,
            "start": float(raw["start"]),
            "end": max(float(raw["end"]), float(raw["start"]) + 0.04),
            "prob": float(raw.get("prob", 1.0)),
        }
        if current:
            pause = item["start"] - current[-1]["end"]
            ends_sentence = current[-1]["word"].endswith((".", "!", "?", ";"))
            if len(current) >= max_words_per_line or pause > max_pause_s or ends_sentence:
                lines.append(current)
                current = []
        current.append(item)

    if current:
        lines.append(current)
    return lines


def export_review_files(
    transcript_path: str | Path,
    review_txt_path: str | Path,
    review_map_path: str | Path,
    low_conf_threshold: float = 0.72,
) -> dict[str, Any]:
    """Cria `revisao-legenda.txt` e `review_map.json` para revisão pré-render."""
    raw = json.loads(Path(transcript_path).read_text(encoding="utf-8"))
    words = raw.get("words", raw) if isinstance(raw, dict) else raw
    grouped = group_words_for_review(words)

    txt_lines = [
        "# REVISÃO DE LEGENDAS (edite o texto após o último '|' e salve)",
        "# - Tudo após '#' na linha é comentário e será ignorado.",
        "# - Para remover uma linha inteira da legenda, substitua o texto por [REMOVER].",
        "",
    ]
    map_entries: list[dict[str, Any]] = []
    flagged_lines: list[dict[str, Any]] = []

    for idx, line_words in enumerate(grouped, start=1):
        start_s = line_words[0]["start"]
        end_s = line_words[-1]["end"]
        sentence = " ".join(w["word"] for w in line_words)

        low_words = [
            f"{w['word']} ({int(round(w['prob'] * 100))}%)"
            for w in line_words
            if w.get("prob", 1.0) < low_conf_threshold
        ]
        suffix = f"  # [REVISAR: {', '.join(low_words)}]" if low_words else ""
        txt_lines.append(f"{idx:02d} | {_fmt_mmss(start_s)} - {_fmt_mmss(end_s)} | {sentence}{suffix}")

        entry = {
            "line_no": idx,
            "start": round(start_s, 3),
            "end": round(end_s, 3),
            "original_text": sentence,
            "words": line_words,
        }
        map_entries.append(entry)
        if low_words:
            flagged_lines.append({"line_no": idx, "time": _fmt_mmss(start_s), "alerts": low_words})

    r_txt = Path(review_txt_path)
    r_map = Path(review_map_path)
    r_txt.parent.mkdir(parents=True, exist_ok=True)
    r_txt.write_text("\n".join(txt_lines) + "\n", encoding="utf-8")
    r_map.write_text(
        json.dumps(
            {
                "source": raw.get("source") if isinstance(raw, dict) else None,
                "language": raw.get("language", "pt") if isinstance(raw, dict) else "pt",
                "duration_s": raw.get("duration_s", 0.0) if isinstance(raw, dict) else 0.0,
                "lines": map_entries,
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )

    return {
        "total_lines": len(map_entries),
        "total_words": len(words),
        "flagged_count": len(flagged_lines),
        "flagged_lines": flagged_lines,
        "review_txt": str(r_txt),
        "review_map": str(r_map),
    }


def _redistribute_timestamps(
    new_tokens: list[str],
    start_s: float,
    end_s: float,
) -> list[dict[str, Any]]:
    """Redistribui timestamps proporcionalmente ao tamanho de cada palavra quando a contagem muda."""
    total_dur = max(end_s - start_s, 0.08 * len(new_tokens))
    weights = [max(len(re.sub(r"[^\w]", "", tok)), 2) for tok in new_tokens]
    total_weight = float(sum(weights))

    cursor = start_s
    out: list[dict[str, Any]] = []
    for i, (tok, w) in enumerate(zip(new_tokens, weights)):
        share = total_dur * (w / total_weight)
        w_end = end_s if i == len(new_tokens) - 1 else cursor + share
        w_end = max(w_end, cursor + 0.04)
        out.append({"word": tok, "start": round(cursor, 3), "end": round(w_end, 3), "prob": 1.0})
        cursor = w_end
    return out


def apply_review_to_transcript(
    review_txt_path: str | Path,
    review_map_path: str | Path,
    output_transcript_path: str | Path,
    inline_edits: dict[int, str] | None = None,
) -> dict[str, Any]:
    """Aplica edições do arquivo de revisão (e/ou inline_edits) gerando novo `transcript.json`."""
    map_data = json.loads(Path(review_map_path).read_text(encoding="utf-8"))
    edited_by_line: dict[int, str] = {}

    if Path(review_txt_path).exists():
        for raw_line in Path(review_txt_path).read_text(encoding="utf-8").splitlines():
            stripped = raw_line.strip()
            if not stripped or stripped.startswith("#"):
                continue
            # Remove comentário inline `# ...`
            no_comment = stripped.split("#", 1)[0].strip()
            parts = no_comment.split("|", 2)
            if len(parts) < 3:
                continue
            try:
                line_no = int(parts[0].strip())
            except ValueError:
                continue
            edited_by_line[line_no] = parts[2].strip()

    if inline_edits:
        for k, v in inline_edits.items():
            edited_by_line[int(k)] = v.strip()

    final_words: list[dict[str, Any]] = []
    final_segments: list[dict[str, Any]] = []
    changed_lines = 0

    for entry in map_data["lines"]:
        line_no = int(entry["line_no"])
        orig_words: list[dict[str, Any]] = entry["words"]
        orig_text = str(entry["original_text"]).strip()
        new_text = edited_by_line.get(line_no, orig_text).strip()

        if not new_text or new_text.upper() == "[REMOVER]":
            changed_lines += 1
            continue

        if new_text == orig_text:
            line_words = orig_words
        else:
            changed_lines += 1
            new_tokens = new_text.split()
            if len(new_tokens) == len(orig_words):
                line_words = [
                    {
                        "word": tok,
                        "start": orig["start"],
                        "end": orig["end"],
                        "prob": 1.0,
                    }
                    for tok, orig in zip(new_tokens, orig_words)
                ]
            else:
                line_words = _redistribute_timestamps(
                    new_tokens, float(entry["start"]), float(entry["end"])
                )

        final_words.extend(line_words)
        final_segments.append(
            {
                "start": line_words[0]["start"],
                "end": line_words[-1]["end"],
                "text": " ".join(w["word"] for w in line_words),
            }
        )

    payload = {
        "source": map_data.get("source"),
        "language": map_data.get("language", "pt"),
        "duration_s": map_data.get("duration_s", 0.0),
        "segments": final_segments,
        "words": final_words,
    }
    out_path = Path(output_transcript_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    return {
        "transcript": str(out_path),
        "changed_lines": changed_lines,
        "total_words": len(final_words),
    }
