"""Motor CLI modular de edição automatizada de vídeos curtos (TikTok & Reels).

Suporta 3 fluxos principais:
1. `process`   - Talking head ou vídeo único: corta silêncios, enquadra 9:16,
                 normaliza áudio, transcreve palavra por palavra e queima legendas.
2. `clips`     - Lote de cortes a partir de um vídeo longo (podcast/YouTube/live)
                 usando um arquivo `clips.json` com intervalos selecionados.
3. `faceless`  - Vídeo sem aparecer: narração (áudio ou texto via edge-tts) +
                 sequência de B-roll/imagens em 9:16 + legendas karaokê + trilha opcional.

Subcomandos auxiliares:
- `doctor`     - Verifica dependências instaladas (FFmpeg, auto-editor, faster-whisper, GPU).
- `probe`      - Inspeciona metadados técnicos de um vídeo em JSON.
- `subtitles`  - Reaplica legendas a partir de um `transcript.json` revisado sem retranscrever.
- `presets`    - Lista os presets visuais disponíveis.
"""

from __future__ import annotations

import argparse
import asyncio
import importlib.util
import json
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

from presets import list_presets, load_preset
from subtitles_ass import generate_ass_from_transcript


def escape_ffmpeg_filter_path(path: Path) -> str:
    """Escapa caminhos no Windows/POSIX para uso dentro de filtros FFmpeg (ex.: ass=...)."""
    posix = path.resolve().as_posix()
    # No FFmpeg filtergraph, ':' e '\'' precisam de escape
    return posix.replace("\\", "/").replace(":", r"\:").replace("'", r"\'")


def build_framing_filter(preset: dict[str, Any]) -> str:
    """Monta a cadeia de filtros FFmpeg para enquadramento vertical 9:16."""
    video = preset["video"]
    w = int(video["width"])
    h = int(video["height"])
    framing = video["framing"]

    if framing == "crop":
        return f"scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h},setsar=1"
    if framing == "fit":
        return (
            f"scale={w}:{h}:force_original_aspect_ratio=decrease,"
            f"pad={w}:{h}:(ow-iw)/2:(oh-ih)/2:color=black,setsar=1"
        )
    if framing == "blur-bg":
        # Requer filter_complex; tratamos separadamente em `build_video_filter_args`
        return "BLUR_BG_COMPLEX"
    raise ValueError(f"Framing não suportado: {framing}")


def build_audio_filter(preset: dict[str, Any]) -> str | None:
    """Monta filtro EBU R128 de normalização de áudio para redes sociais."""
    audio = preset["audio"]
    if not audio.get("normalize", True):
        return None
    target_i = float(audio.get("target_lufs", -14.0))
    tp = float(audio.get("true_peak", -1.5))
    lra = float(audio.get("lra", 11.0))
    return f"loudnorm=I={target_i}:TP={tp}:LRA={lra}"


def build_video_filter_args(
    preset: dict[str, Any],
    ass_path: Path | None = None,
    include_audio: bool = True,
) -> list[str]:
    """Gera os argumentos de filtro de vídeo (`-vf` ou `-filter_complex`) para FFmpeg."""
    video = preset["video"]
    w = int(video["width"])
    h = int(video["height"])
    framing = video["framing"]
    ass_filter = f"ass='{escape_ffmpeg_filter_path(ass_path)}'" if ass_path else None

    if framing == "blur-bg":
        fg_chain = f"[0:v]scale={w}:{h}:force_original_aspect_ratio=decrease[fg]"
        bg_chain = (
            f"[0:v]scale={w}:{h}:force_original_aspect_ratio=increase,"
            f"crop={w}:{h},boxblur=24:6[bg]"
        )
        overlay = "[bg][fg]overlay=(W-w)/2:(H-h)/2,setsar=1"
        if ass_filter:
            graph = f"{bg_chain};{fg_chain};{overlay}[comp];[comp]{ass_filter}[vout]"
        else:
            graph = f"{bg_chain};{fg_chain};{overlay}[vout]"
        args = ["-filter_complex", graph, "-map", "[vout]"]
        if include_audio:
            args += ["-map", "0:a?"]
        return args

    filters = [build_framing_filter(preset)]
    if ass_filter:
        filters.append(ass_filter)
    return ["-vf", ",".join(filters)]


def run_cmd(cmd: list[str], dry_run: bool = False) -> subprocess.CompletedProcess[str] | None:
    """Executa um comando externo exibindo-o de forma legível."""
    printable = " ".join(f'"{c}"' if " " in c else c for c in cmd)
    print(f"[CMD] {printable}")
    if dry_run:
        return None
    return subprocess.run(cmd, check=True, text=True)


WINDOWS_BINARY_FALLBACKS: dict[str, list[Path]] = {
    "ffmpeg": [
        Path(r"C:\ProgramData\chocolatey\lib\ffmpeg\tools\ffmpeg\bin\ffmpeg.exe"),
        Path(r"C:\ffmpeg\bin\ffmpeg.exe"),
    ],
    "ffprobe": [
        Path(r"C:\ProgramData\chocolatey\lib\ffmpeg\tools\ffmpeg\bin\ffprobe.exe"),
        Path(r"C:\ffmpeg\bin\ffprobe.exe"),
    ],
}


def resolve_binary(name: str) -> str | None:
    """Localiza binário no PATH, no diretório do Python/venv atual ou em fallbacks do Windows."""
    found = shutil.which(name)
    if found:
        return found

    py_dir = Path(sys.executable).resolve().parent
    for candidate_name in (f"{name}.exe", name):
        venv_bin = py_dir / candidate_name
        if venv_bin.exists():
            return str(venv_bin)

    for fallback in WINDOWS_BINARY_FALLBACKS.get(name, []):
        if fallback.exists():
            return str(fallback)

    return None


def require_binary(name: str) -> str:
    found = resolve_binary(name)
    if not found:
        raise RuntimeError(
            f"Binário obrigatório não encontrado no PATH: '{name}'. "
            "Rode o script scripts/setup.ps1 ou `python video_pipeline.py doctor`."
        )
    return found


def probe_media(media_path: Path) -> dict[str, Any]:
    """Lê metadados técnicos via ffprobe."""
    ffprobe = require_binary("ffprobe")
    result = subprocess.run(
        [
            ffprobe,
            "-v",
            "quiet",
            "-print_format",
            "json",
            "-show_format",
            "-show_streams",
            str(media_path),
        ],
        check=True,
        capture_output=True,
        text=True,
    )
    raw = json.loads(result.stdout)
    fmt = raw.get("format", {})
    streams = raw.get("streams", [])
    v_stream = next((s for s in streams if s.get("codec_type") == "video"), None)
    a_stream = next((s for s in streams if s.get("codec_type") == "audio"), None)

    return {
        "file": str(media_path),
        "duration_s": round(float(fmt.get("duration", 0.0)), 3),
        "size_mb": round(int(fmt.get("size", 0)) / (1024 * 1024), 2),
        "video": (
            {
                "codec": v_stream.get("codec_name"),
                "width": v_stream.get("width"),
                "height": v_stream.get("height"),
                "pix_fmt": v_stream.get("pix_fmt"),
                "fps": v_stream.get("r_frame_rate"),
            }
            if v_stream
            else None
        ),
        "audio": (
            {
                "codec": a_stream.get("codec_name"),
                "sample_rate": a_stream.get("sample_rate"),
                "channels": a_stream.get("channels"),
            }
            if a_stream
            else None
        ),
    }


def detect_whisper_device(requested: str = "auto") -> tuple[str, str]:
    """Escolhe automaticamente CUDA (se disponível) ou CPU int8."""
    if requested == "cuda":
        return ("cuda", "float16")
    if requested == "cpu":
        return ("cpu", "int8")
    if shutil.which("nvidia-smi"):
        try:
            import ctranslate2  # type: ignore

            if ctranslate2.get_cuda_device_count() > 0:
                return ("cuda", "float16")
        except Exception:
            pass
    return ("cpu", "int8")


def transcribe_word_level(
    media_path: Path,
    output_json: Path,
    preset: dict[str, Any],
    dry_run: bool = False,
) -> Path:
    """Transcreve áudio com timestamps palavra por palavra via faster-whisper."""
    t_cfg = preset["transcription"]
    model_size = str(t_cfg.get("model", "small"))
    language = t_cfg.get("language", "pt")
    device, compute_type = detect_whisper_device(str(t_cfg.get("device", "auto")))

    print(
        f"[WHISPER] Modelo={model_size} idioma={language} device={device} "
        f"compute_type={compute_type} -> {output_json}"
    )
    if dry_run:
        return output_json

    try:
        from faster_whisper import WhisperModel  # type: ignore
    except ImportError as exc:
        raise RuntimeError(
            "Pacote 'faster-whisper' não instalado. Instale via scripts/setup.ps1 "
            "ou `pip install faster-whisper`."
        ) from exc

    model = WhisperModel(model_size, device=device, compute_type=compute_type)
    segments, info = model.transcribe(
        str(media_path),
        language=None if language == "auto" else language,
        word_timestamps=True,
        vad_filter=True,
    )

    words: list[dict[str, Any]] = []
    full_segments: list[dict[str, Any]] = []
    for seg in segments:
        full_segments.append(
            {
                "start": round(float(seg.start), 3),
                "end": round(float(seg.end), 3),
                "text": seg.text.strip(),
            }
        )
        if seg.words:
            for w in seg.words:
                cleaned = w.word.strip()
                if cleaned:
                    words.append(
                        {
                            "word": cleaned,
                            "start": round(float(w.start), 3),
                            "end": round(float(w.end), 3),
                        }
                    )

    payload = {
        "source": str(media_path),
        "language": getattr(info, "language", language),
        "duration_s": round(float(getattr(info, "duration", 0.0)), 3),
        "segments": full_segments,
        "words": words,
    }
    output_json.parent.mkdir(parents=True, exist_ok=True)
    output_json.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"[WHISPER] {len(words)} palavras salvas em {output_json}")
    return output_json


def trim_segment(
    input_path: Path,
    output_path: Path,
    start: str | None,
    end: str | None,
    dry_run: bool = False,
) -> Path:
    """Recorta um intervalo (start..end) de um vídeo longo."""
    ffmpeg = "ffmpeg" if dry_run else require_binary("ffmpeg")
    cmd = [ffmpeg, "-y"]
    if start:
        cmd += ["-ss", str(start)]
    cmd += ["-i", str(input_path)]
    if end:
        cmd += ["-to", str(end)]
    cmd += [
        "-c:v",
        "libx264",
        "-preset",
        "veryfast",
        "-crf",
        "18",
        "-c:a",
        "aac",
        "-b:a",
        "192k",
        str(output_path),
    ]
    run_cmd(cmd, dry_run=dry_run)
    return output_path


def cut_silences(
    input_path: Path,
    output_path: Path,
    preset: dict[str, Any],
    dry_run: bool = False,
) -> Path:
    """Remove pausas mortas com auto-editor."""
    auto_editor = "auto-editor" if dry_run else require_binary("auto-editor")
    audio = preset["audio"]
    margin = str(audio.get("silence_margin", "0.18sec"))
    threshold = str(audio.get("silence_threshold", "4%"))
    cmd = [
        auto_editor,
        str(input_path),
        "--margin",
        margin,
        "--edit",
        f"audio:threshold={threshold}",
        "--output",
        str(output_path),
        "--no-open",
    ]
    run_cmd(cmd, dry_run=dry_run)
    return output_path


def render_vertical(
    input_path: Path,
    output_path: Path,
    preset: dict[str, Any],
    ass_path: Path | None = None,
    dry_run: bool = False,
) -> Path:
    """Renderiza vídeo final 9:16 compatível com TikTok e Instagram Reels."""
    ffmpeg = "ffmpeg" if dry_run else require_binary("ffmpeg")
    video = preset["video"]
    fps = str(video["fps"])
    crf = str(video["crf"])
    enc_preset = str(video["preset_encoder"])

    cmd = [ffmpeg, "-y", "-i", str(input_path)]
    cmd += build_video_filter_args(preset, ass_path=ass_path)

    af = build_audio_filter(preset)
    if af:
        cmd += ["-af", af]

    cmd += [
        "-r",
        fps,
        "-c:v",
        "libx264",
        "-preset",
        enc_preset,
        "-crf",
        crf,
        "-pix_fmt",
        "yuv420p",
        "-c:a",
        "aac",
        "-b:a",
        "192k",
        "-movflags",
        "+faststart",
        str(output_path),
    ]
    run_cmd(cmd, dry_run=dry_run)
    return output_path


def process_single_video(
    input_path: Path,
    output_path: Path,
    preset: dict[str, Any],
    work_dir: Path,
    start: str | None = None,
    end: str | None = None,
    skip_silence: bool = False,
    skip_subtitles: bool = False,
    transcript_override: Path | None = None,
    dry_run: bool = False,
) -> dict[str, Any]:
    """Pipeline completo para um vídeo curto (talking head ou corte)."""
    work_dir.mkdir(parents=True, exist_ok=True)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    current = input_path
    if start or end:
        trimmed = work_dir / "01_trimmed.mp4"
        current = trim_segment(current, trimmed, start=start, end=end, dry_run=dry_run)

    do_silence = bool(preset["audio"].get("remove_silence", True)) and not skip_silence
    if do_silence:
        cleaned = work_dir / "02_no_silence.mp4"
        current = cut_silences(current, cleaned, preset=preset, dry_run=dry_run)

    do_subs = bool(preset["subtitles"].get("enabled", True)) and not skip_subtitles
    ass_path: Path | None = None
    transcript_path = transcript_override or (work_dir / "transcript.json")

    if do_subs:
        if transcript_override is None:
            transcribe_word_level(current, transcript_path, preset=preset, dry_run=dry_run)
        ass_path = work_dir / "subtitles.ass"
        if not dry_run:
            generate_ass_from_transcript(transcript_path, ass_path, preset=preset)
        else:
            print(f"[ASS] Geraria {ass_path} a partir de {transcript_path}")

    render_vertical(current, output_path, preset=preset, ass_path=ass_path, dry_run=dry_run)

    result: dict[str, Any] = {
        "output": str(output_path),
        "work_dir": str(work_dir),
        "transcript": str(transcript_path) if do_subs else None,
        "subtitles_ass": str(ass_path) if ass_path else None,
        "preset": preset.get("name"),
        "dry_run": dry_run,
    }
    if not dry_run and output_path.exists():
        result["probe"] = probe_media(output_path)
    return result


async def _synthesize_edge_tts(text: str, voice: str, rate: str, output_mp3: Path) -> None:
    import edge_tts  # type: ignore

    communicate = edge_tts.Communicate(text=text, voice=voice, rate=rate)
    await communicate.save(str(output_mp3))


def build_faceless_video(
    storyboard_path: Path,
    output_path: Path,
    preset: dict[str, Any],
    work_dir: Path,
    dry_run: bool = False,
) -> dict[str, Any]:
    """Gera vídeo faceless 9:16 a partir de um storyboard JSON (narração + B-roll + legendas)."""
    spec = json.loads(storyboard_path.read_text(encoding="utf-8"))
    base_dir = storyboard_path.parent
    work_dir.mkdir(parents=True, exist_ok=True)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    # 1. Narração (arquivo pronto ou TTS em português via edge-tts)
    narration_file = spec.get("narration_audio")
    if narration_file:
        audio_path = (base_dir / narration_file).resolve()
    else:
        script_text = str(spec.get("narration_text", "")).strip()
        if not script_text:
            raise ValueError("Storyboard precisa de 'narration_audio' ou 'narration_text'.")
        voice = str(spec.get("tts_voice", "pt-BR-AntonioNeural"))
        rate = str(spec.get("tts_rate", "+6%"))
        audio_path = work_dir / "01_narration.mp3"
        print(f"[TTS] Gerando narração ({voice}, rate={rate}) -> {audio_path}")
        if not dry_run:
            try:
                asyncio.run(_synthesize_edge_tts(script_text, voice, rate, audio_path))
            except ImportError as exc:
                raise RuntimeError(
                    "Pacote 'edge-tts' não instalado. Rode `pip install edge-tts` "
                    "ou informe 'narration_audio' no storyboard."
                ) from exc

    # 2. Cenas visuais (imagens com leve zoom Ken Burns ou clipes de vídeo)
    scenes = spec.get("scenes", [])
    if not scenes:
        raise ValueError("Storyboard precisa de ao menos uma cena em 'scenes'.")

    ffmpeg = "ffmpeg" if dry_run else require_binary("ffmpeg")
    w = int(preset["video"]["width"])
    h = int(preset["video"]["height"])
    fps = int(preset["video"]["fps"])

    rendered_scenes: list[Path] = []
    for idx, scene in enumerate(scenes, start=1):
        asset = (base_dir / scene["asset"]).resolve()
        duration = float(scene.get("duration_s", 4.0))
        scene_out = work_dir / f"scene_{idx:02d}.mp4"
        is_image = asset.suffix.lower() in {".png", ".jpg", ".jpeg", ".webp"}

        if is_image:
            frames = max(1, int(round(duration * fps)))
            vf = (
                f"scale={w * 2}:{h * 2}:force_original_aspect_ratio=increase,"
                f"crop={w * 2}:{h * 2},"
                f"zoompan=z='min(zoom+0.0008,1.12)':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':"
                f"d={frames}:s={w}x{h}:fps={fps},setsar=1"
            )
            cmd = [
                ffmpeg,
                "-y",
                "-loop",
                "1",
                "-i",
                str(asset),
                "-t",
                f"{duration:.3f}",
                "-vf",
                vf,
                "-an",
                "-c:v",
                "libx264",
                "-preset",
                "fast",
                "-crf",
                "19",
                "-pix_fmt",
                "yuv420p",
                str(scene_out),
            ]
        else:
            cmd = [
                ffmpeg,
                "-y",
                "-stream_loop",
                "-1",
                "-i",
                str(asset),
                "-t",
                f"{duration:.3f}",
                *build_video_filter_args(preset, include_audio=False),
                "-r",
                str(fps),
                "-an",
                "-c:v",
                "libx264",
                "-preset",
                "fast",
                "-crf",
                "19",
                "-pix_fmt",
                "yuv420p",
                str(scene_out),
            ]
        run_cmd(cmd, dry_run=dry_run)
        rendered_scenes.append(scene_out)

    # 3. Concatenar cenas + mesclar áudio (narração + música opcional em baixo volume)
    concat_list = work_dir / "scenes_concat.txt"
    if not dry_run:
        concat_lines = [f"file '{p.resolve().as_posix()}'" for p in rendered_scenes]
        concat_list.write_text("\n".join(concat_lines) + "\n", encoding="utf-8")

    visual_track = work_dir / "02_visual_concat.mp4"
    run_cmd(
        [
            ffmpeg,
            "-y",
            "-f",
            "concat",
            "-safe",
            "0",
            "-i",
            str(concat_list),
            "-c",
            "copy",
            str(visual_track),
        ],
        dry_run=dry_run,
    )

    muxed_video = work_dir / "03_muxed.mp4"
    bg_music = spec.get("background_music")
    if bg_music:
        music_path = (base_dir / bg_music).resolve()
        music_vol = float(spec.get("music_volume", 0.12))
        run_cmd(
            [
                ffmpeg,
                "-y",
                "-i",
                str(visual_track),
                "-i",
                str(audio_path),
                "-stream_loop",
                "-1",
                "-i",
                str(music_path),
                "-filter_complex",
                (
                    f"[2:a]volume={music_vol}[bgm];"
                    "[1:a][bgm]amix=inputs=2:duration=first:dropout_transition=2[aout]"
                ),
                "-map",
                "0:v",
                "-map",
                "[aout]",
                "-shortest",
                "-c:v",
                "copy",
                "-c:a",
                "aac",
                "-b:a",
                "192k",
                str(muxed_video),
            ],
            dry_run=dry_run,
        )
    else:
        run_cmd(
            [
                ffmpeg,
                "-y",
                "-i",
                str(visual_track),
                "-i",
                str(audio_path),
                "-map",
                "0:v",
                "-map",
                "1:a",
                "-shortest",
                "-c:v",
                "copy",
                "-c:a",
                "aac",
                "-b:a",
                "192k",
                str(muxed_video),
            ],
            dry_run=dry_run,
        )

    # 4. Transcrever narração e queimar legendas karaokê
    transcript_path = work_dir / "transcript.json"
    ass_path: Path | None = None
    if preset["subtitles"].get("enabled", True):
        transcribe_word_level(audio_path, transcript_path, preset=preset, dry_run=dry_run)
        ass_path = work_dir / "subtitles.ass"
        if not dry_run:
            generate_ass_from_transcript(transcript_path, ass_path, preset=preset)

    render_vertical(muxed_video, output_path, preset=preset, ass_path=ass_path, dry_run=dry_run)
    return {
        "output": str(output_path),
        "work_dir": str(work_dir),
        "transcript": str(transcript_path) if ass_path else None,
        "subtitles_ass": str(ass_path) if ass_path else None,
        "preset": preset.get("name"),
        "dry_run": dry_run,
    }


def cmd_doctor(_args: argparse.Namespace) -> int:
    checks = {
        "python": sys.version.split()[0],
        "ffmpeg": resolve_binary("ffmpeg"),
        "ffprobe": resolve_binary("ffprobe"),
        "auto-editor": resolve_binary("auto-editor"),
        "nvidia-smi": resolve_binary("nvidia-smi"),
        "pkg_faster_whisper": importlib.util.find_spec("faster_whisper") is not None,
        "pkg_edge_tts": importlib.util.find_spec("edge_tts") is not None,
        "presets": list_presets(),
    }
    print(json.dumps(checks, ensure_ascii=False, indent=2))
    missing = [k for k in ("ffmpeg", "ffprobe") if not checks[k]]
    if missing:
        print(f"\n[AVISO] Dependências essenciais ausentes: {', '.join(missing)}", file=sys.stderr)
        return 1
    return 0


def cmd_probe(args: argparse.Namespace) -> int:
    info = probe_media(Path(args.input))
    print(json.dumps(info, ensure_ascii=False, indent=2))
    return 0


def cmd_presets(_args: argparse.Namespace) -> int:
    for name in list_presets():
        cfg = load_preset(name)
        print(f"- {name}: {cfg.get('description', '')}")
    return 0


def cmd_process(args: argparse.Namespace) -> int:
    preset = load_preset(args.preset)
    if args.framing:
        preset["video"]["framing"] = args.framing
    if args.whisper_model:
        preset["transcription"]["model"] = args.whisper_model

    input_path = Path(args.input)
    output_path = Path(args.output)
    work_dir = Path(args.work_dir) if args.work_dir else output_path.parent / f".work_{output_path.stem}"
    transcript_override = Path(args.transcript) if args.transcript else None

    result = process_single_video(
        input_path=input_path,
        output_path=output_path,
        preset=preset,
        work_dir=work_dir,
        start=args.start,
        end=args.end,
        skip_silence=args.no_silence_cut,
        skip_subtitles=args.no_subtitles,
        transcript_override=transcript_override,
        dry_run=args.dry_run,
    )
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


def cmd_clips(args: argparse.Namespace) -> int:
    preset = load_preset(args.preset)
    if args.framing:
        preset["video"]["framing"] = args.framing

    input_path = Path(args.input)
    clips_data = json.loads(Path(args.clips_json).read_text(encoding="utf-8"))
    clips = clips_data.get("clips", clips_data) if isinstance(clips_data, dict) else clips_data
    out_dir = Path(args.output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    results = []
    for idx, clip in enumerate(clips, start=1):
        clip_id = str(clip.get("id", f"clip_{idx:02d}"))
        out_file = out_dir / f"{clip_id}.mp4"
        work_dir = out_dir / f".work_{clip_id}"
        res = process_single_video(
            input_path=input_path,
            output_path=out_file,
            preset=preset,
            work_dir=work_dir,
            start=str(clip["start"]),
            end=str(clip["end"]),
            skip_silence=bool(clip.get("no_silence_cut", args.no_silence_cut)),
            skip_subtitles=args.no_subtitles,
            dry_run=args.dry_run,
        )
        results.append(res)

    print(json.dumps({"clips_generated": len(results), "items": results}, ensure_ascii=False, indent=2))
    return 0


def cmd_subtitles(args: argparse.Namespace) -> int:
    preset = load_preset(args.preset)
    ass_path = Path(args.ass_out)
    generate_ass_from_transcript(Path(args.transcript), ass_path, preset=preset)
    print(f"[ASS] Legenda atualizada salva em: {ass_path}")

    if args.video and args.output:
        render_vertical(
            Path(args.video),
            Path(args.output),
            preset=preset,
            ass_path=ass_path,
            dry_run=args.dry_run,
        )
    return 0


def cmd_faceless(args: argparse.Namespace) -> int:
    preset = load_preset(args.preset)
    output_path = Path(args.output)
    work_dir = Path(args.work_dir) if args.work_dir else output_path.parent / f".work_{output_path.stem}"
    res = build_faceless_video(
        storyboard_path=Path(args.storyboard),
        output_path=output_path,
        preset=preset,
        work_dir=work_dir,
        dry_run=args.dry_run,
    )
    print(json.dumps(res, ensure_ascii=False, indent=2))
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="video_pipeline.py",
        description="Motor modular de edição automatizada para TikTok e Instagram Reels.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_doc = sub.add_parser("doctor", help="Verifica ambiente e dependências.")
    p_doc.set_defaults(func=cmd_doctor)

    p_pre = sub.add_parser("presets", help="Lista os presets visuais disponíveis.")
    p_pre.set_defaults(func=cmd_presets)

    p_probe = sub.add_parser("probe", help="Inspeciona metadados técnicos de um vídeo.")
    p_probe.add_argument("input", help="Caminho do vídeo/áudio.")
    p_probe.set_defaults(func=cmd_probe)

    p_proc = sub.add_parser("process", help="Edita um vídeo curto completo (talking head ou corte).")
    p_proc.add_argument("--input", "-i", required=True, help="Vídeo bruto de entrada.")
    p_proc.add_argument("--output", "-o", required=True, help="Caminho do MP4 final.")
    p_proc.add_argument("--preset", "-p", default="tiktok-impacto", help="Nome ou caminho do preset JSON.")
    p_proc.add_argument("--framing", choices=["crop", "blur-bg", "fit"], help="Sobrescreve o enquadramento 9:16.")
    p_proc.add_argument("--start", help="Tempo inicial do corte (ex.: 00:01:15 ou 75).")
    p_proc.add_argument("--end", help="Tempo final do corte (ex.: 00:02:00 ou 120).")
    p_proc.add_argument("--transcript", help="Usa transcript.json já revisado (pula transcrição).")
    p_proc.add_argument("--whisper-model", help="Modelo faster-whisper (tiny, base, small, medium, large-v3).")
    p_proc.add_argument("--work-dir", help="Diretório temporário de arquivos intermediários.")
    p_proc.add_argument("--no-silence-cut", action="store_true", help="Pula corte automático de silêncios.")
    p_proc.add_argument("--no-subtitles", action="store_true", help="Não gera/queima legendas.")
    p_proc.add_argument("--dry-run", action="store_true", help="Mostra comandos sem executar renderização.")
    p_proc.set_defaults(func=cmd_process)

    p_clips = sub.add_parser("clips", help="Gera vários cortes 9:16 em lote a partir de um vídeo longo.")
    p_clips.add_argument("--input", "-i", required=True, help="Vídeo longo de entrada.")
    p_clips.add_argument("--clips-json", "-c", required=True, help="Arquivo JSON com lista de intervalos.")
    p_clips.add_argument("--output-dir", "-o", required=True, help="Pasta onde os cortes finais serão salvos.")
    p_clips.add_argument("--preset", "-p", default="tiktok-impacto", help="Nome ou caminho do preset JSON.")
    p_clips.add_argument("--framing", choices=["crop", "blur-bg", "fit"], help="Sobrescreve o enquadramento 9:16.")
    p_clips.add_argument("--no-silence-cut", action="store_true", help="Pula corte de silêncios em todos os cortes.")
    p_clips.add_argument("--no-subtitles", action="store_true", help="Não gera/queima legendas.")
    p_clips.add_argument("--dry-run", action="store_true", help="Mostra comandos sem executar renderização.")
    p_clips.set_defaults(func=cmd_clips)

    p_sub = sub.add_parser("subtitles", help="Gera .ass a partir de transcript.json e opcionalmente re-queima no vídeo.")
    p_sub.add_argument("--transcript", "-t", required=True, help="Caminho do transcript.json.")
    p_sub.add_argument("--ass-out", "-a", required=True, help="Caminho de saída do arquivo .ass.")
    p_sub.add_argument("--preset", "-p", default="tiktok-impacto", help="Nome ou caminho do preset JSON.")
    p_sub.add_argument("--video", "-v", help="Vídeo base opcional para re-queimar as legendas.")
    p_sub.add_argument("--output", "-o", help="MP4 final (usado junto com --video).")
    p_sub.add_argument("--dry-run", action="store_true", help="Mostra comandos sem executar renderização.")
    p_sub.set_defaults(func=cmd_subtitles)

    p_face = sub.add_parser("faceless", help="Monta vídeo faceless a partir de storyboard JSON.")
    p_face.add_argument("--storyboard", "-s", required=True, help="Arquivo storyboard.json.")
    p_face.add_argument("--output", "-o", required=True, help="MP4 final de saída.")
    p_face.add_argument("--preset", "-p", default="faceless-cinema", help="Nome ou caminho do preset JSON.")
    p_face.add_argument("--work-dir", help="Diretório temporário de arquivos intermediários.")
    p_face.add_argument("--dry-run", action="store_true", help="Mostra comandos sem executar renderização.")
    p_face.set_defaults(func=cmd_faceless)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return int(args.func(args))


if __name__ == "__main__":
    raise SystemExit(main())
