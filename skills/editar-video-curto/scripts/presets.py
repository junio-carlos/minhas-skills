"""Carregador e validador de presets visuais/técnicos para vídeos curtos."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

SKILL_ROOT = Path(__file__).resolve().parent.parent
PRESETS_DIR = SKILL_ROOT / "resources" / "presets"
FONTS_DIR = SKILL_ROOT / "resources" / "fonts"

DEFAULT_PRESET: dict[str, Any] = {
    "name": "tiktok-impacto",
    "description": "Alta retenção para TikTok e Reels: Montserrat ExtraBold, sombra suave e destaque pop em amarelo.",
    "video": {
        "width": 1080,
        "height": 1920,
        "fps": 30,
        "framing": "crop",  # crop | blur-bg | fit
        "crf": 20,
        "preset_encoder": "medium",
    },
    "audio": {
        "normalize": True,
        "target_lufs": -14.0,
        "true_peak": -1.5,
        "lra": 11.0,
        "remove_silence": True,
        "silence_margin": "0.18sec",
        "silence_threshold": "4%",
    },
    "transcription": {
        "model": "large-v3-turbo",
        "language": "pt",
        "device": "auto",
        "beam_size": 5,
        "initial_prompt": "Transcrição fiel em português do Brasil, com gírias naturais, nomes próprios e pontuação correta.",
    },
    "subtitles": {
        "enabled": True,
        "font_name": "Montserrat ExtraBold",
        "font_size": 66,
        "bold": False,
        "spacing": 1.5,
        "base_color": "#FFFFFF",
        "active_color": "#FFE600",
        "outline_color": "#0D0D0D",
        "shadow_color": "#000000",
        "outline_width": 5,
        "shadow_depth": 0,
        "soft_shadow_enabled": True,
        "soft_shadow_border": 10,
        "soft_shadow_blur": 5.0,
        "soft_shadow_alpha": 90,
        "alignment": 2,
        "margin_h": 95,
        "margin_v": 430,
        "uppercase": True,
        "animate_pop": True,
        "active_pop_peak_pct": 113,
        "active_scale_pct": 105,
        "max_words_per_chunk": 3,
        "max_chars_per_chunk": 19,
        "max_pause_seconds": 0.65,
    },
}

VALID_FRAMING_MODES = {"crop", "blur-bg", "fit"}


def _deep_merge(base: dict[str, Any], override: dict[str, Any]) -> dict[str, Any]:
    merged = dict(base)
    for key, value in override.items():
        if isinstance(value, dict) and isinstance(merged.get(key), dict):
            merged[key] = _deep_merge(merged[key], value)
        else:
            merged[key] = value
    return merged


def list_presets() -> list[str]:
    """Retorna os nomes dos presets disponíveis em `resources/presets/`."""
    if not PRESETS_DIR.exists():
        return []
    return sorted(p.stem for p in PRESETS_DIR.glob("*.json"))


def load_preset(preset_name_or_path: str | Path | None = None) -> dict[str, Any]:
    """Carrega um preset pelo nome (em `resources/presets/`) ou por caminho direto."""
    if not preset_name_or_path:
        return dict(DEFAULT_PRESET)

    candidate = Path(preset_name_or_path)
    if not candidate.exists():
        candidate = PRESETS_DIR / f"{preset_name_or_path}.json"

    if not candidate.exists():
        available = ", ".join(list_presets()) or "(nenhum)"
        raise FileNotFoundError(
            f"Preset não encontrado: {preset_name_or_path!r}. Disponíveis: {available}"
        )

    raw = json.loads(candidate.read_text(encoding="utf-8"))
    if not isinstance(raw, dict):
        raise ValueError(f"Arquivo de preset deve conter um objeto JSON: {candidate}")

    merged = _deep_merge(DEFAULT_PRESET, raw)
    validate_preset(merged)
    return merged


def validate_preset(preset: dict[str, Any]) -> None:
    """Valida regras críticas de segurança e compatibilidade do preset."""
    video = preset.get("video", {})
    framing = video.get("framing", "crop")
    if framing not in VALID_FRAMING_MODES:
        raise ValueError(
            f"Modo de enquadramento inválido: {framing!r}. Use: {sorted(VALID_FRAMING_MODES)}"
        )

    width = int(video.get("width", 1080))
    height = int(video.get("height", 1920))
    if width % 2 != 0 or height % 2 != 0 or width <= 0 or height <= 0:
        raise ValueError(f"Resolução deve ser par e positiva: {width}x{height}")

    fps = int(video.get("fps", 30))
    if not (15 <= fps <= 60):
        raise ValueError(f"FPS deve estar entre 15 e 60, recebido: {fps}")
