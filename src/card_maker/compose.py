from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Tuple

from PIL import Image, ImageDraw, ImageFont

from .errors import CardMakerError
from .models import CardManifest, CompositionRecord, ProjectConfig, PublicManifest
from .project import (
    card_image_candidate,
    card_selected_path,
    list_card_ids,
    load_card_manifest,
    load_project_config,
    load_public_manifest,
    public_selected_path,
    validate_card_manifest,
    validate_public_manifest,
    write_json,
)


@dataclass
class ComposeOptions:
    no_text: bool = False
    debug: bool = False


def cover_resize(image: Image.Image, target_size: Tuple[int, int], focal_x: float, focal_y: float) -> Image.Image:
    target_w, target_h = target_size
    scale = max(target_w / image.width, target_h / image.height)
    resized_w = max(1, int(round(image.width * scale)))
    resized_h = max(1, int(round(image.height * scale)))
    resized = image.resize((resized_w, resized_h), Image.Resampling.LANCZOS)

    desired_cx = focal_x * resized_w
    desired_cy = focal_y * resized_h
    left = int(round(desired_cx - target_w / 2))
    top = int(round(desired_cy - target_h / 2))

    left = max(0, min(left, resized_w - target_w))
    top = max(0, min(top, resized_h - target_h))

    return resized.crop((left, top, left + target_w, top + target_h))


def ensure_rgba(image: Image.Image) -> Image.Image:
    if image.mode != "RGBA":
        return image.convert("RGBA")
    return image


def open_and_fit_overlay(path: Path, target_size: Tuple[int, int]) -> Image.Image:
    try:
        with Image.open(path) as image:
            overlay = ensure_rgba(image).copy()
            if overlay.size != target_size:
                overlay = overlay.resize(target_size, Image.Resampling.LANCZOS)
            return overlay
    except FileNotFoundError as exc:
        raise CardMakerError(f"Missing overlay image: {path}") from exc


def open_and_fit_card_image(path: Path, target_size: Tuple[int, int], focal_x: float, focal_y: float) -> Image.Image:
    try:
        with Image.open(path) as image:
            return ensure_rgba(cover_resize(image, target_size, focal_x, focal_y)).copy()
    except FileNotFoundError as exc:
        raise CardMakerError(f"Missing card illustration image: {path}") from exc


def draw_title(canvas: Image.Image, config: ProjectConfig, title: str, font_path: Path) -> Image.Image:
    title_layer = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(title_layer)
    box = config.title_box

    try:
        font = ImageFont.truetype(str(font_path), size=box.font_size)
    except OSError as exc:
        raise CardMakerError(f"Unable to load font: {font_path}") from exc

    center_x = box.x + box.width // 2
    center_y = box.y + box.height // 2
    draw.text(
        (center_x, center_y),
        title,
        font=font,
        fill=box.fill,
        stroke_fill=box.stroke_fill,
        stroke_width=box.stroke_width,
        anchor="mm",
    )
    return title_layer


def compose_card(root: Path, card_id: str, options: ComposeOptions) -> Path:
    config = load_project_config(root)
    card = load_card_manifest(root, card_id)
    issues = validate_card_manifest(root, config, card)
    if options.no_text:
        issues = [issue for issue in issues if not issue.startswith("missing font file:")]
    if issues:
        joined = "; ".join(issues)
        raise CardMakerError(f"Card '{card_id}' is not ready for composition: {joined}")

    frame = load_public_manifest(root, card.public_refs.frame)
    variant = load_public_manifest(root, card.public_refs.variant)

    frame_issues = validate_public_manifest(root, frame)
    variant_issues = validate_public_manifest(root, variant)
    if frame_issues:
        raise CardMakerError(f"Public unit '{frame.id}' is not ready: {'; '.join(frame_issues)}")
    if variant_issues:
        raise CardMakerError(f"Public unit '{variant.id}' is not ready: {'; '.join(variant_issues)}")

    if variant.group != card.group:
        raise CardMakerError(
            f"Card group '{card.group}' does not match variant group '{variant.group}'."
        )

    candidate = card_image_candidate(card)
    target_size = (config.canvas.width, config.canvas.height)
    illustration = open_and_fit_card_image(
        card_selected_path(root, card), target_size, candidate.focal_x, candidate.focal_y
    )
    frame_overlay = open_and_fit_overlay(public_selected_path(root, frame), target_size)
    variant_overlay = open_and_fit_overlay(public_selected_path(root, variant), target_size)

    canvas = Image.new("RGBA", target_size, (0, 0, 0, 0))
    canvas.alpha_composite(illustration)

    debug_images: Dict[str, Image.Image] = {}
    if options.debug:
        debug_images["01-illustration.png"] = canvas.copy()

    canvas.alpha_composite(frame_overlay)
    if options.debug:
        debug_images["02-frame.png"] = canvas.copy()

    canvas.alpha_composite(variant_overlay)
    if options.debug:
        debug_images["03-variant.png"] = canvas.copy()

    if not options.no_text:
        title_layer = draw_title(canvas, config, card.title, root / config.font.path)
        canvas.alpha_composite(title_layer)
        if options.debug:
            debug_images["04-title.png"] = canvas.copy()

    output_dir = root / "cards" / card.id / "outputs"
    output_dir.mkdir(parents=True, exist_ok=True)
    output_path = output_dir / f"{card.id}-final.png"
    canvas.save(output_path)

    if options.debug:
        debug_dir = output_dir / "debug"
        debug_dir.mkdir(parents=True, exist_ok=True)
        for name, image in debug_images.items():
            image.save(debug_dir / f"{card.id}-{name}")

    record = CompositionRecord(
        card_id=card.id,
        generated_at=datetime.now(timezone.utc),
        output_file=str(output_path.relative_to(root)),
        debug_enabled=options.debug,
        text_enabled=not options.no_text,
        inputs={
            "card_image": str(card_selected_path(root, card).relative_to(root)),
            "frame_unit": frame.id,
            "frame_image": str(public_selected_path(root, frame).relative_to(root)),
            "variant_unit": variant.id,
            "variant_image": str(public_selected_path(root, variant).relative_to(root)),
        },
    )
    write_json(
        root / "records" / "compositions" / f"{card.id}.json",
        record.model_dump(mode="json"),
    )
    return output_path


def compose_batch(root: Path, options: ComposeOptions) -> Dict[str, object]:
    results = {"succeeded": [], "failed": []}
    for card_id in list_card_ids(root):
        try:
            output_path = compose_card(root, card_id, options)
            results["succeeded"].append(
                {"card_id": card_id, "output_file": str(output_path.relative_to(root))}
            )
        except CardMakerError as exc:
            results["failed"].append({"card_id": card_id, "reason": str(exc)})

    report = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "succeeded": results["succeeded"],
        "failed": results["failed"],
        "options": {"no_text": options.no_text, "debug": options.debug},
    }
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
    report_path = root / "reports" / f"compose-batch-{timestamp}.json"
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    results["report_path"] = str(report_path.relative_to(root))
    return results
