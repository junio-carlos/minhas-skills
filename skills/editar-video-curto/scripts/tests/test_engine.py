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

import graphics_renderer  # noqa: E402
import presets  # noqa: E402
import review_transcript  # noqa: E402
import subtitles_ass  # noqa: E402
import video_pipeline  # noqa: E402


class TestSubtitlesAss(unittest.TestCase):
    def test_hex_to_ass_color_converts_rgb_to_bgr(self) -> None:
        self.assertEqual(subtitles_ass.hex_to_ass_color("#FFE600"), "&H0000E6FF")
        self.assertEqual(subtitles_ass.hex_to_ass_color("#22F59E", alpha=128), "&H809EF522")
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

    def test_build_ass_content_two_layers_and_pop_animation(self) -> None:
        preset = presets.load_preset("tiktok-impacto")
        words = [
            {"word": "gancho", "start": 0.0, "end": 0.4},
            {"word": "forte", "start": 0.45, "end": 0.9},
        ]
        ass = subtitles_ass.build_ass_content(words, preset)
        self.assertIn("PlayResX: 1080", ass)
        self.assertIn("PlayResY: 1920", ass)
        self.assertIn("Montserrat ExtraBold", ass)
        layer0 = [ln for ln in ass.splitlines() if ln.startswith("Dialogue: 0,")]
        layer1 = [ln for ln in ass.splitlines() if ln.startswith("Dialogue: 1,")]
        self.assertEqual(len(layer0), 2)  # sombra sincronizada 1:1 com cada palavra
        self.assertEqual(len(layer1), 2)  # 2 palavras com destaque animado
        self.assertIn(r"\blur5.0", layer0[0])
        self.assertIn(r"\t(0,65,\fscx113\fscy113)", layer0[0])  # mesma escala na sombra
        self.assertIn(r"\t(0,65,\fscx113\fscy113)", layer1[0])
        self.assertIn("GANCHO", layer1[0])
        self.assertIn("FORTE", layer1[1])

    def test_no_overlapping_events_and_aligned_shadow_with_emphasis(self) -> None:
        preset = presets.load_preset("rosa-chique")
        words = [
            {"word": "muito", "start": 0.0, "end": 0.5},
            {"word": "chique!", "start": 0.45, "end": 1.1},  # sobrepõe com anterior e com próximo
            {"word": "agora", "start": 1.0, "end": 1.4},
        ]
        ass = subtitles_ass.build_ass_content(words, preset, emphasis_words=["chique"])
        l0 = [ln for ln in ass.splitlines() if ln.startswith("Dialogue: 0,")]
        l1 = [ln for ln in ass.splitlines() if ln.startswith("Dialogue: 1,")]
        self.assertEqual(len(l0), len(l1))
        # Verifica que nenhum evento da Camada 1 sobrepõe o próximo
        times = [(ln.split(",")[1], ln.split(",")[2]) for ln in l1]
        for i in range(len(times) - 1):
            self.assertLessEqual(times[i][1], times[i + 1][0])
        # Verifica que a sombra de "chique!" usa exatamente a mesma escala de destaque
        self.assertIn(r"\fscx112\fscy112}chique!", l0[0])


class TestReviewWorkflow(unittest.TestCase):
    def test_export_and_apply_review_handles_1to1_redistribution_and_removal(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            tr_in = tmp_path / "transcript.json"
            tr_in.write_text(
                json.dumps(
                    {
                        "source": "demo.mp4",
                        "language": "pt",
                        "duration_s": 6.0,
                        "words": [
                            {"word": "Pulando", "start": 0.2, "end": 0.6, "prob": 0.95},
                            {"word": "de", "start": 0.6, "end": 0.8, "prob": 0.99},
                            {"word": "body", "start": 0.8, "end": 1.1, "prob": 0.45},
                            {"word": "jump.", "start": 1.1, "end": 1.5, "prob": 0.88},
                            {"word": "Correndo", "start": 2.5, "end": 3.0, "prob": 0.92},
                            {"word": "de", "start": 3.0, "end": 3.2, "prob": 0.98},
                            {"word": "maca.", "start": 3.2, "end": 3.6, "prob": 0.51},
                            {"word": "Ruído.", "start": 4.8, "end": 5.1, "prob": 0.30},
                        ],
                    }
                ),
                encoding="utf-8",
            )
            r_txt = tmp_path / "revisao-legenda.txt"
            r_map = tmp_path / "review_map.json"
            info = review_transcript.export_review_files(tr_in, r_txt, r_map, low_conf_threshold=0.72)

            self.assertEqual(info["total_lines"], 3)
            self.assertEqual(info["flagged_count"], 3)
            txt_content = r_txt.read_text(encoding="utf-8")
            self.assertIn("[REVISAR: body (45%)]", txt_content)
            self.assertIn("[REVISAR: maca. (51%)]", txt_content)

            tr_out = tmp_path / "transcript_reviewed.json"
            res = review_transcript.apply_review_to_transcript(
                r_txt,
                r_map,
                tr_out,
                inline_edits={
                    1: "Pulando de bungee jump.",           # 1-para-1 (mantém timestamps exatos)
                    2: "Tô correndo de mato mesmo.",        # contagem diferente (redistribui)
                    3: "[REMOVER]",                         # remove linha de ruído
                },
            )
            self.assertEqual(res["changed_lines"], 3)
            out_data = json.loads(tr_out.read_text(encoding="utf-8"))
            words_out = out_data["words"]
            # Linha 1 preservou timestamps exatos de "body" -> "bungee"
            self.assertEqual(words_out[2]["word"], "bungee")
            self.assertEqual(words_out[2]["start"], 0.8)
            self.assertEqual(words_out[2]["end"], 1.1)
            # Linha 2 redistribuiu 5 palavras dentro de [2.5, 3.6]
            self.assertEqual([w["word"] for w in words_out[4:]], ["Tô", "correndo", "de", "mato", "mesmo."])
            self.assertAlmostEqual(words_out[4]["start"], 2.5, places=2)
            self.assertAlmostEqual(words_out[-1]["end"], 3.6, places=2)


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
            self.assertEqual(cfg["transcription"]["model"], "large-v3-turbo")

    def test_ass_filter_includes_fontsdir(self) -> None:
        p_crop = presets.load_preset("tiktok-impacto")
        args_crop = video_pipeline.build_video_filter_args(p_crop, ass_path=Path("C:/tmp/subs.ass"))
        self.assertEqual(args_crop[0], "-vf")
        self.assertIn("ass=filename='", args_crop[1])
        self.assertIn("fontsdir='", args_crop[1])

        p_blur = presets.load_preset("faceless-cinema")
        args_blur = video_pipeline.build_video_filter_args(p_blur, ass_path=Path("C:/tmp/subs.ass"))
        self.assertEqual(args_blur[0], "-filter_complex")
        self.assertIn("boxblur=24:6", args_blur[1])
        self.assertIn("fontsdir='", args_blur[1])

    def test_dry_run_prepare_and_finalize(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            fake_in = tmp_path / "bruto.mp4"
            fake_in.write_bytes(b"")
            fake_out = tmp_path / "saida" / "final.mp4"
            work_dir = tmp_path / "temp_job"

            prep = video_pipeline.prepare_job(
                input_path=fake_in,
                output_path=fake_out,
                preset=presets.load_preset("reels-clean"),
                work_dir=work_dir,
                dry_run=True,
            )
            self.assertTrue(prep["dry_run"])
            self.assertTrue((work_dir / "job.json").exists())

            fin = video_pipeline.finalize_job(
                job_dir=work_dir,
                dry_run=True,
            )
            self.assertTrue(fin["dry_run"])
            self.assertEqual(fin["preset"], "reels-clean")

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
        self.assertIsNotNone(video_pipeline.resolve_binary("python"))

    def test_rosa_chique_preset_and_creative_graphics_render(self) -> None:
        cfg = presets.load_preset("rosa-chique")
        self.assertEqual(cfg["subtitles"]["font_name"], "Mali")
        self.assertGreaterEqual(cfg["subtitles"]["font_size"], 80)

        ass = subtitles_ass.build_ass_content(
            [
                {"word": "muito", "start": 0.0, "end": 0.3},
                {"word": "chique!", "start": 0.3, "end": 0.7},
                {"word": "terapia.", "start": 10.0, "end": 10.8},
            ],
            cfg,
            emphasis_words=["chique"],
            mute_windows=[(9.8, 11.2)],
        )
        self.assertIn("chique!", ass)
        self.assertNotIn("terapia.", ass)  # suprimido durante hero callout

        with tempfile.TemporaryDirectory() as tmp:
            plan = {
                "hook_banner": {"kicker": "LISTA", "top_line": "COISAS QUE ACHO", "highlight": "CHIQUE", "start": 0, "end": 5},
                "topic_badges": [{"icon": "watch", "label": "Relógio", "start": 6, "end": 9}],
                "hero_callouts": [{"text": "Terapia", "subtitle": "autocuidado", "start": 10, "end": 12}],
            }
            overlays = graphics_renderer.render_creative_assets(plan, Path(tmp))
            self.assertEqual(len(overlays), 3)
            for ov in overlays:
                self.assertTrue(Path(ov["png"]).exists())
                self.assertGreater(Path(ov["png"]).stat().st_size, 5000)


if __name__ == "__main__":
    unittest.main()
