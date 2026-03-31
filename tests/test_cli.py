from __future__ import annotations

import json
from pathlib import Path

from PIL import Image
from typer.testing import CliRunner

from card_maker.cli import app


runner = CliRunner()


def _load_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def _save_json(path: Path, payload) -> None:
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def _create_rgba(path: Path, size=(1800, 3000), color=(200, 120, 80, 255)) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    Image.new("RGBA", size, color).save(path)


def test_project_init_creates_expected_layout(tmp_path: Path) -> None:
    with runner.isolated_filesystem(temp_dir=tmp_path):
        result = runner.invoke(app, ["project", "init"], catch_exceptions=False)
        assert result.exit_code == 0
        assert Path("project.json").exists()
        assert Path("templates/public-layer.md").exists()
        assert Path("public/frame-base/manifest.json").exists()
        assert Path("public/variant-qinglong/manifest.json").exists()
        assert Path("fonts/.gitkeep").exists()


def test_compose_card_with_debug_and_no_text(tmp_path: Path) -> None:
    with runner.isolated_filesystem(temp_dir=tmp_path):
        runner.invoke(app, ["project", "init"], catch_exceptions=False)

        card_dir = Path("cards/jiao-su")
        (card_dir / "images").mkdir(parents=True)
        (card_dir / "prompt.md").write_text("", encoding="utf-8")

        card_manifest = {
            "id": "jiao-su",
            "kind": "card",
            "title": "角宿",
            "group": "qinglong",
            "sequence": 1,
            "selected_image": "art-v1.png",
            "prompt_file": "prompt.md",
            "images": [{"file": "art-v1.png", "focal_x": 0.5, "focal_y": 0.5}],
            "public_refs": {"frame": "frame-base", "variant": "variant-qinglong"},
        }
        _save_json(card_dir / "manifest.json", card_manifest)

        frame_manifest = _load_json(Path("public/frame-base/manifest.json"))
        frame_manifest["selected_image"] = "frame.png"
        frame_manifest["images"] = ["frame.png"]
        _save_json(Path("public/frame-base/manifest.json"), frame_manifest)

        variant_manifest = _load_json(Path("public/variant-qinglong/manifest.json"))
        variant_manifest["selected_image"] = "variant.png"
        variant_manifest["images"] = ["variant.png"]
        _save_json(Path("public/variant-qinglong/manifest.json"), variant_manifest)

        _create_rgba(card_dir / "images/art-v1.png", size=(1200, 2000), color=(20, 80, 160, 255))
        _create_rgba(Path("public/frame-base/images/frame.png"), color=(255, 255, 255, 64))
        _create_rgba(Path("public/variant-qinglong/images/variant.png"), color=(0, 255, 0, 32))

        result = runner.invoke(
            app,
            ["compose", "card", "jiao-su", "--no-text", "--debug"],
            catch_exceptions=False,
        )
        assert result.exit_code == 0
        assert Path("cards/jiao-su/outputs/jiao-su-final.png").exists()
        assert Path("cards/jiao-su/outputs/debug/jiao-su-01-illustration.png").exists()
        assert Path("records/compositions/jiao-su.json").exists()


def test_compose_batch_skips_invalid_cards_and_writes_report(tmp_path: Path) -> None:
    with runner.isolated_filesystem(temp_dir=tmp_path):
        runner.invoke(app, ["project", "init"], catch_exceptions=False)

        Path("fonts/title-font.ttf").write_text("not-a-real-font", encoding="utf-8")

        frame_manifest = _load_json(Path("public/frame-base/manifest.json"))
        frame_manifest["selected_image"] = "frame.png"
        frame_manifest["images"] = ["frame.png"]
        _save_json(Path("public/frame-base/manifest.json"), frame_manifest)
        variant_manifest = _load_json(Path("public/variant-qinglong/manifest.json"))
        variant_manifest["selected_image"] = "variant.png"
        variant_manifest["images"] = ["variant.png"]
        _save_json(Path("public/variant-qinglong/manifest.json"), variant_manifest)

        _create_rgba(Path("public/frame-base/images/frame.png"), color=(255, 255, 255, 64))
        _create_rgba(Path("public/variant-qinglong/images/variant.png"), color=(0, 255, 0, 32))

        good_dir = Path("cards/good-card")
        (good_dir / "images").mkdir(parents=True)
        _create_rgba(good_dir / "images/art.png", size=(1000, 1800), color=(40, 80, 120, 255))
        _save_json(
            good_dir / "manifest.json",
            {
                "id": "good-card",
                "kind": "card",
                "title": "好牌",
                "group": "qinglong",
                "sequence": 1,
                "selected_image": "art.png",
                "images": [{"file": "art.png", "focal_x": 0.5, "focal_y": 0.5}],
                "public_refs": {"frame": "frame-base", "variant": "variant-qinglong"},
            },
        )

        bad_dir = Path("cards/bad-card")
        (bad_dir / "images").mkdir(parents=True)
        _save_json(
            bad_dir / "manifest.json",
            {
                "id": "bad-card",
                "kind": "card",
                "title": "标题真的太长了",
                "group": "qinglong",
                "sequence": 2,
                "selected_image": None,
                "images": [],
                "public_refs": {"frame": "frame-base", "variant": "variant-qinglong"},
            },
        )

        result = runner.invoke(
            app,
            ["compose", "batch", "--no-text"],
            catch_exceptions=False,
        )
        assert result.exit_code == 0
        assert Path("cards/good-card/outputs/good-card-final.png").exists()
        reports = sorted(Path("reports").glob("compose-batch-*.json"))
        assert reports
        report = _load_json(reports[-1])
        assert len(report["succeeded"]) == 1
        assert len(report["failed"]) == 1


def test_inspect_card_reports_readiness_issues(tmp_path: Path) -> None:
    with runner.isolated_filesystem(temp_dir=tmp_path):
        runner.invoke(app, ["project", "init"], catch_exceptions=False)

        card_dir = Path("cards/test-card")
        (card_dir / "images").mkdir(parents=True)
        _save_json(
            card_dir / "manifest.json",
            {
                "id": "test-card",
                "kind": "card",
                "title": "标题真的太长了",
                "group": "qinglong",
                "sequence": 1,
                "selected_image": None,
                "images": [],
                "public_refs": {"frame": "frame-base", "variant": "variant-qinglong"},
            },
        )

        result = runner.invoke(app, ["inspect", "card", "test-card", "--json"], catch_exceptions=False)
        assert result.exit_code == 0
        payload = json.loads(result.stdout)
        assert payload["can_compose"] is False
        assert any("title exceeds max chars" in issue for issue in payload["issues"])
