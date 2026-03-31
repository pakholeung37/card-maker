from __future__ import annotations

import json
from pathlib import Path

import typer

from .compose import ComposeOptions, compose_batch, compose_card
from .errors import CardMakerError
from .project import (
    find_project_root,
    inspect_card_payload,
    inspect_public_payload,
    load_project_config,
)
from .scaffold import init_project


app = typer.Typer(help="File-driven card composition tool.")
project_app = typer.Typer(help="Project setup commands.")
compose_app = typer.Typer(help="Card composition commands.")
inspect_app = typer.Typer(help="Read-only inspection commands.")

app.add_typer(project_app, name="project")
app.add_typer(compose_app, name="compose")
app.add_typer(inspect_app, name="inspect")


def _print_json(payload) -> None:
    typer.echo(json.dumps(payload, ensure_ascii=False, indent=2))


def _project_root() -> Path:
    return find_project_root()


@project_app.command("init")
def project_init() -> None:
    """Initialize a new card-maker project in the current directory."""
    try:
        init_project(Path.cwd())
    except CardMakerError as exc:
        _exit_with_error(str(exc))
    typer.echo("Initialized card-maker project.")


@compose_app.command("card")
def compose_card_command(
    card_id: str,
    no_text: bool = typer.Option(False, "--no-text", help="Skip title rendering."),
    debug: bool = typer.Option(False, "--debug", help="Export intermediate layers."),
) -> None:
    """Compose a single card."""
    try:
        output = compose_card(_project_root(), card_id, ComposeOptions(no_text=no_text, debug=debug))
    except CardMakerError as exc:
        _exit_with_error(str(exc))
    typer.echo(f"Composed {card_id}: {output}")


@compose_app.command("batch")
def compose_batch_command(
    no_text: bool = typer.Option(False, "--no-text", help="Skip title rendering."),
    debug: bool = typer.Option(False, "--debug", help="Export intermediate layers."),
) -> None:
    """Compose all cards that have manifests."""
    try:
        results = compose_batch(_project_root(), ComposeOptions(no_text=no_text, debug=debug))
    except CardMakerError as exc:
        _exit_with_error(str(exc))

    typer.echo(
        f"Batch complete: {len(results['succeeded'])} succeeded, {len(results['failed'])} failed."
    )
    for item in results["succeeded"]:
        typer.echo(f"  OK   {item['card_id']} -> {item['output_file']}")
    for item in results["failed"]:
        typer.echo(f"  SKIP {item['card_id']} -> {item['reason']}")
    typer.echo(f"Report: {results['report_path']}")


@inspect_app.command("card")
def inspect_card_command(
    card_id: str,
    json_output: bool = typer.Option(False, "--json", help="Print JSON."),
) -> None:
    """Inspect a card manifest and composition readiness."""
    try:
        root = _project_root()
        payload = inspect_card_payload(root, load_project_config(root), card_id)
    except CardMakerError as exc:
        _exit_with_error(str(exc))

    if json_output:
        _print_json(payload)
        return

    typer.echo(f"[card] {payload['id']}")
    typer.echo(f"title: {payload['title']}")
    typer.echo(f"group: {payload['group']}")
    typer.echo(f"sequence: {payload['sequence']}")
    typer.echo(f"selected image: {payload['selected_image']}")
    typer.echo(f"image count: {payload['image_count']}")
    typer.echo(f"frame ref: {payload['public_refs']['frame']}")
    typer.echo(f"variant ref: {payload['public_refs']['variant']}")
    typer.echo(f"can compose: {'yes' if payload['can_compose'] else 'no'}")
    if payload["issues"]:
        typer.echo("issues:")
        for issue in payload["issues"]:
            typer.echo(f"  - {issue}")


@inspect_app.command("public")
def inspect_public_command(
    unit_id: str,
    json_output: bool = typer.Option(False, "--json", help="Print JSON."),
) -> None:
    """Inspect a public unit manifest."""
    try:
        payload = inspect_public_payload(_project_root(), unit_id)
    except CardMakerError as exc:
        _exit_with_error(str(exc))

    if json_output:
        _print_json(payload)
        return

    typer.echo(f"[public] {payload['id']}")
    typer.echo(f"title: {payload['title']}")
    typer.echo(f"layer: {payload['layer']}")
    typer.echo(f"group: {payload['group']}")
    typer.echo(f"selected image: {payload['selected_image']}")
    typer.echo(f"image count: {payload['image_count']}")
    typer.echo(f"ready: {'yes' if payload['ready'] else 'no'}")
    if payload["issues"]:
        typer.echo("issues:")
        for issue in payload["issues"]:
            typer.echo(f"  - {issue}")


def _exit_with_error(message: str) -> None:
    typer.echo(f"Error: {message}", err=True)
    raise typer.Exit(code=1)


def main() -> None:
    app()


if __name__ == "__main__":
    main()
