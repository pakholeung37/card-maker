from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List, Optional, Union

from pydantic import ValidationError

from .errors import CardMakerError
from .models import CardManifest, ProjectConfig, PublicManifest


Manifest = Union[CardManifest, PublicManifest]


def find_project_root(start: Path | None = None) -> Path:
    current = (start or Path.cwd()).resolve()
    for candidate in [current, *current.parents]:
        if (candidate / "project.json").exists():
            return candidate
    raise CardMakerError("No project.json found in the current directory or its parents.")


def load_json(path: Path) -> Dict[str, Any]:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise CardMakerError(f"Missing required file: {path}") from exc
    except json.JSONDecodeError as exc:
        raise CardMakerError(f"Invalid JSON in {path}: {exc}") from exc


def write_json(path: Path, payload: Dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def load_project_config(root: Path) -> ProjectConfig:
    data = load_json(root / "project.json")
    try:
        return ProjectConfig.model_validate(data)
    except ValidationError as exc:
        raise CardMakerError(f"Invalid project.json: {exc}") from exc


def load_card_manifest(root: Path, card_id: str) -> CardManifest:
    path = root / "cards" / card_id / "manifest.json"
    data = load_json(path)
    try:
        manifest = CardManifest.model_validate(data)
    except ValidationError as exc:
        raise CardMakerError(f"Invalid card manifest {path}: {exc}") from exc
    if manifest.id != card_id:
        raise CardMakerError(f"Card manifest id '{manifest.id}' does not match directory '{card_id}'.")
    return manifest


def load_public_manifest(root: Path, unit_id: str) -> PublicManifest:
    path = root / "public" / unit_id / "manifest.json"
    data = load_json(path)
    try:
        manifest = PublicManifest.model_validate(data)
    except ValidationError as exc:
        raise CardMakerError(f"Invalid public manifest {path}: {exc}") from exc
    if manifest.id != unit_id:
        raise CardMakerError(f"Public manifest id '{manifest.id}' does not match directory '{unit_id}'.")
    return manifest


def list_card_ids(root: Path) -> List[str]:
    cards_dir = root / "cards"
    if not cards_dir.exists():
        return []
    return sorted(
        path.name
        for path in cards_dir.iterdir()
        if path.is_dir() and (path / "manifest.json").exists()
    )


def validate_public_manifest(root: Path, manifest: PublicManifest) -> List[str]:
    issues: List[str] = []
    unit_dir = root / "public" / manifest.id
    images_dir = unit_dir / "images"
    selected = manifest.selected_image

    for name in manifest.images:
        if not (images_dir / name).exists():
            issues.append(f"missing candidate image: {name}")
    if selected is None:
        issues.append("selected_image is not set")
    else:
        if selected not in manifest.images:
            issues.append(f"selected_image '{selected}' is not listed in images")
        if not (images_dir / selected).exists():
            issues.append(f"selected image file does not exist: {selected}")
    return issues


def validate_card_manifest(root: Path, config: ProjectConfig, manifest: CardManifest) -> List[str]:
    issues: List[str] = []
    card_dir = root / "cards" / manifest.id
    images_dir = card_dir / "images"

    if len(manifest.title) > config.title_rules.max_chars:
        issues.append(
            f"title exceeds max chars ({len(manifest.title)} > {config.title_rules.max_chars})"
        )

    image_map = {candidate.file: candidate for candidate in manifest.images}
    for name in image_map:
        if not (images_dir / name).exists():
            issues.append(f"missing candidate image: {name}")
    if manifest.selected_image is None:
        issues.append("selected_image is not set")
    else:
        if manifest.selected_image not in image_map:
            issues.append(f"selected_image '{manifest.selected_image}' is not listed in images")
        if not (images_dir / manifest.selected_image).exists():
            issues.append(f"selected image file does not exist: {manifest.selected_image}")

    for ref_name in [manifest.public_refs.frame, manifest.public_refs.variant]:
        if not (root / "public" / ref_name / "manifest.json").exists():
            issues.append(f"missing public unit manifest: {ref_name}")

    font_path = root / config.font.path
    if not font_path.exists():
        issues.append(f"missing font file: {config.font.path}")

    return issues


def card_image_candidate(manifest: CardManifest):
    if manifest.selected_image is None:
        raise CardMakerError("Card manifest has no selected_image.")
    for candidate in manifest.images:
        if candidate.file == manifest.selected_image:
            return candidate
    raise CardMakerError(
        f"Selected image '{manifest.selected_image}' is not listed in card manifest images."
    )


def public_selected_path(root: Path, manifest: PublicManifest) -> Path:
    if manifest.selected_image is None:
        raise CardMakerError(f"Public unit '{manifest.id}' has no selected_image.")
    return root / "public" / manifest.id / "images" / manifest.selected_image


def card_selected_path(root: Path, manifest: CardManifest) -> Path:
    candidate = card_image_candidate(manifest)
    return root / "cards" / manifest.id / "images" / candidate.file


def inspect_card_payload(root: Path, config: ProjectConfig, card_id: str) -> Dict[str, Any]:
    manifest = load_card_manifest(root, card_id)
    issues = validate_card_manifest(root, config, manifest)
    selected_exists = bool(
        manifest.selected_image
        and (root / "cards" / manifest.id / "images" / manifest.selected_image).exists()
    )
    return {
        "kind": "card",
        "id": manifest.id,
        "title": manifest.title,
        "group": manifest.group,
        "sequence": manifest.sequence,
        "selected_image": manifest.selected_image,
        "selected_image_exists": selected_exists,
        "public_refs": manifest.public_refs.model_dump(),
        "image_count": len(manifest.images),
        "prompt_file": manifest.prompt_file,
        "can_compose": len(issues) == 0,
        "issues": issues,
    }


def inspect_public_payload(root: Path, unit_id: str) -> Dict[str, Any]:
    manifest = load_public_manifest(root, unit_id)
    issues = validate_public_manifest(root, manifest)
    selected_exists = bool(
        manifest.selected_image
        and (root / "public" / manifest.id / "images" / manifest.selected_image).exists()
    )
    return {
        "kind": "public",
        "id": manifest.id,
        "title": manifest.title,
        "layer": manifest.layer,
        "group": manifest.group,
        "selected_image": manifest.selected_image,
        "selected_image_exists": selected_exists,
        "image_count": len(manifest.images),
        "prompt_file": manifest.prompt_file,
        "ready": len(issues) == 0,
        "issues": issues,
    }

