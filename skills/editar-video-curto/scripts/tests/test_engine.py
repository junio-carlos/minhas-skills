"""Testes unitários do motor de edição de vídeos curtos (biblioteca padrão)."""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPTS_DIR = Path(__file__).resolve().parent.parent
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import presets  # noqa: E402
import subtitles_ass  # noqa: E402
import video_pipeline  # noqa: E402


class TestSubtitlesAss(unittest.TestCase):
    def test_hex_to_ass_color_converts_rgb_to_bgr(self) -> None:
        # #FFE600 (R=FF, G=E6, B=00) -> &H0000E6FF
        self.assertEqual(subtitles_ass.hex_to_ass_color("#FFE600"), "&H0000E6FF")
        self.assertEqual(subtitles_ass.hex_to_ass_color("#00F5D4", alpha=128), "&H80D4F500")
        self.assertEqual(subtitles_ass.hex_to_ass_override("#FFB703"), "&H03B7FF&")

    def test_hex_invalid_raises(self) -> None:
        with self.assertRaises(ValueError):
            subtitles_ass.hex_to_ass_color("amarelo")

    def test_format_ass_time(self) -> None:
        self.assertEqual(subtitles_ass.format_ass_time(0.0), "0:00:00.00")
        self.assertEqual(subtitles_ass.format_ass_time(65.432), "0:01:05.43")
        self.assertEqual(subtitles_ass.format_ass_time(-2.0), "0:00:00.00")

    def test_chunk_words_respects_sentence_and_pause(self) -> None:
        words = [
            {"word": "Pare", "start": 0.0, "end": 0.3},
            {"word": "tudo!", "start": 0.32, "end": 0.6},
            {"word": "Olha", "start": 0.65, "end": 0.9},
            {"word": "esse", "start": 0.92, "end": 1.1},
            {"word": "truque", "start": 2.2, "end": 2.6},
        ]
        chunks = subtitles_ass.chunk_words(words, max_words=3, max_chars=25, max_pause_s=0.65)
        self.assertEqual(len(chunks), 3)
        self.assertEqual([w["word"] for w in chunks[0]], ["Pare", "tudo!"])
        self.assertEqual([w["word"] for w in chunks[1]], ["Olha", "esse"])
        self.assertEqual([w["word"] for w in chunks[2]], ["truque"])

    def test_build_ass_content_highlights_each_word(self) -> None:
        preset = presets.load_preset("tiktok-impacto")
        words = [
            {"word": "gancho", "start": 0.0, "end": 0.4},
            {"word": "forte", "start": 0.45, "end": 0.9},
        ]
        ass = subtitles_ass.build_ass_content(words, preset)
        self.assertIn("PlayResX: 1080", ass)
        self.assertIn("PlayResY: 1920", ass)
        self.assertIn("GANCHO", ass)
        self.assertIn("FORTE", ass)
        dialogue_lines = [ln for ln in ass.splitlines() if ln.startswith("Dialogue:")]
        self.assertEqual(len(dialogue_lines), 2)
        self.assertIn(r"\c&H00E6FF&\fscx108\fscy108}GANCHO", dialogue_lines[0])
        self.assertIn(r"\c&H00E6FF&\fscx108\fscy108}FORTE", dialogue_lines[1])


class TestPresetsAndPipeline(unittest.TestCase):
    def test_all_builtin_presets_load_and_validate(self) -> None:
        names = presets.list_presets()
        self.assertIn("tiktok-impacto", names)
        self.assertIn("reels-clean", names)
        self.assertIn("faceless-cinema", names)
        for name in names:
            cfg = presets.load_preset(name)
            self.assertEqual(cfg["video"]["width"], 1080)
            self.assertEqual(cfg["video"]["height"], 1920)

    def test_framing_filters(self) -> None:
        p_crop = presets.load_preset("tiktok-impacto")
        args_crop = video_pipeline.build_video_filter_args(p_crop)
        self.assertEqual(args_crop[0], "-vf")
        self.assertIn("crop=1080:1920", args_crop[1])

        p_blur = presets.load_preset("faceless-cinema")
        args_blur = video_pipeline.build_video_filter_args(p_blur, ass_path=Path("C:/tmp/subs.ass"))
        self.assertEqual(args_blur[0], "-filter_complex")
        self.assertIn("boxblur=24:6", args_blur[1])
        self.assertIn("ass='", args_blur[1])

    def test_dry_run_process_pipeline(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            fake_in = tmp_path / "bruto.mp4"
            fake_in.write_bytes(b"")
            fake_out = tmp_path / "final.mp4"
            res = video_pipeline.process_single_video(
                input_path=fake_in,
                output_path=fake_out,
                preset=presets.load_preset("reels-clean"),
                work_dir=tmp_path / "work",
                start="00:00:05",
                end="00:00:35",
                dry_run=True,
            )
            self.assertTrue(res["dry_run"])
            self.assertEqual(res["preset"], "reels-clean")
            self.assertIsNotNone(res["transcript"])

    def test_subtitles_roundtrip_from_json(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            tr_file = tmp_path / "transcript.json"
            tr_file.write_text(
                json.dumps(
                    {
                        "words": [
                            {"word": "Teste", "start": 0.1, "end": 0.5},
                            {"word": "rápido", "start": 0.55, "end": 1.0},
                        ]
                    }
                ),
                encoding="utf-8",
            )
            ass_out = tmp_path / "out.ass"
            generated = subtitles_ass.generate_ass_from_transcript(
                tr_file, ass_out, presets.load_preset("reels-clean")
            )
            self.assertTrue(generated.exists())
            content = generated.read_text(encoding="utf-8")
            self.assertIn("Teste", content)
            self.assertIn("rápido", content)

    def test_dry_run_faceless_with_blur_bg_and_mixed_scenes(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            storyboard = tmp_path / "storyboard.json"
            storyboard.write_text(
                json.dumps(
                    {
                        "narration_text": "Teste de vídeo faceless.",
                        "scenes": [
                            {"asset": "foto.jpg", "duration_s": 3.0},
                            {"asset": "broll.mp4", "duration_s": 4.0},
                        ],
                    }
                ),
                encoding="utf-8",
            )
            res = video_pipeline.build_faceless_video(
                storyboard_path=storyboard,
                output_path=tmp_path / "final_faceless.mp4",
                preset=presets.load_preset("faceless-cinema"),
                work_dir=tmp_path / "work",
                dry_run=True,
            )
            self.assertTrue(res["dry_run"])
            self.assertEqual(res["preset"], "faceless-cinema")

    def test_resolve_binary_finds_python_sibling_scripts(self) -> None:
        # No ambiente virtual, auto-editor fica na mesma pasta do python.exe
        resolved = video_pipeline.resolve_binary("python")
        self.assertIsNotNone(resolved)


if __name__ == "__main__":
    unittest.main()
