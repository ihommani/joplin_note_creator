import json
from pathlib import Path
from typing import Annotated

import httpx
import typer

_CONTEXT = {"help_option_names": ["-h", "--help"]}

app = typer.Typer(help="Joplin Note Creator CLI", context_settings=_CONTEXT)
notes_app = typer.Typer(help="Note management commands", context_settings=_CONTEXT)
config_app = typer.Typer(help="Configuration commands", context_settings=_CONTEXT)

app.add_typer(notes_app, name="notes")
app.add_typer(config_app, name="config")

DEFAULT_BASE_URL = "http://localhost:8000"


def _make_client(base_url: str) -> httpx.Client:
    return httpx.Client(base_url=base_url, timeout=120.0)


def _make_process_client(base_url: str) -> httpx.Client:
    """Client for the process command: no read timeout since LLM processing is unbounded."""
    return httpx.Client(base_url=base_url, timeout=httpx.Timeout(connect=10.0, read=None, write=10.0, pool=10.0))


def _print_json(data: dict | list) -> None:
    typer.echo(json.dumps(data, indent=2))


def _handle_request(response: httpx.Response) -> dict | list:
    response.raise_for_status()
    return response.json()


def _error_detail(exc: httpx.HTTPStatusError) -> str:
    try:
        return exc.response.json().get("detail", str(exc))
    except Exception:
        return str(exc)


@app.callback(invoke_without_command=True)
def main(
    ctx: typer.Context,
    base_url: Annotated[
        str,
        typer.Option(envvar="APP_BASE_URL", help="Base URL of the API server"),
    ] = DEFAULT_BASE_URL,
) -> None:
    ctx.ensure_object(dict)
    ctx.obj["base_url"] = base_url


@app.command()
def process(ctx: typer.Context) -> None:
    """Trigger processing of all pending notes."""
    base_url = ctx.obj["base_url"]
    typer.echo("Processing notes, this may take a while...")
    with _make_process_client(base_url) as client:
        try:
            response = client.request("POST", "/process")
            data = _handle_request(response)
        except httpx.ConnectError:
            typer.echo(f"Cannot connect to the server at {base_url}. Is it running?", err=True)
            raise typer.Exit(code=1)
        except httpx.HTTPStatusError as exc:
            typer.echo(f"Error: {_error_detail(exc)}", err=True)
            raise typer.Exit(code=1)
    processed = data.get("processed", [])
    failed = data.get("failed", [])
    typer.echo(f"Processed: {len(processed)}")
    for note in processed:
        typer.echo(f"  - {note['note_title']} ({note['instruction']})")
    if failed:
        typer.echo(f"\nFailed: {len(failed)}")
        for note in failed:
            typer.echo(f"  - {note['note_title']}: {note['reason']}")


@notes_app.callback(invoke_without_command=True)
def notes_callback(ctx: typer.Context) -> None:
    ctx.ensure_object(dict)
    ctx.obj["base_url"] = ctx.parent.obj.get("base_url", DEFAULT_BASE_URL)


@notes_app.command("pending")
def notes_pending(ctx: typer.Context) -> None:
    """List pending notes (tagged for fabric processing)."""
    base_url = ctx.obj["base_url"]
    with _make_client(base_url) as client:
        try:
            response = client.request("GET", "/notes/pending")
            data = _handle_request(response)
        except httpx.ConnectError:
            typer.echo(f"Cannot connect to the server at {base_url}. Is it running?", err=True)
            raise typer.Exit(code=1)
        except httpx.HTTPStatusError as exc:
            typer.echo(f"Error: {_error_detail(exc)}", err=True)
            raise typer.Exit(code=1)
    for note in data:
        typer.echo(note["title"])


@notes_app.command("processed")
def notes_processed(ctx: typer.Context) -> None:
    """List processed notes (tagged with fabric output)."""
    base_url = ctx.obj["base_url"]
    with _make_client(base_url) as client:
        try:
            response = client.request("GET", "/notes/processed")
            data = _handle_request(response)
        except httpx.ConnectError:
            typer.echo(f"Cannot connect to the server at {base_url}. Is it running?", err=True)
            raise typer.Exit(code=1)
        except httpx.HTTPStatusError as exc:
            typer.echo(f"Error: {_error_detail(exc)}", err=True)
            raise typer.Exit(code=1)
    for note in data:
        typer.echo(note["title"])


@config_app.callback(invoke_without_command=True)
def config_callback(ctx: typer.Context) -> None:
    ctx.ensure_object(dict)
    ctx.obj["base_url"] = ctx.parent.obj.get("base_url", DEFAULT_BASE_URL)


@config_app.command("show")
def config_show(ctx: typer.Context) -> None:
    """Show current application configuration."""
    base_url = ctx.obj["base_url"]
    with _make_client(base_url) as client:
        try:
            response = client.request("GET", "/config")
            data = _handle_request(response)
        except httpx.ConnectError:
            typer.echo(f"Cannot connect to the server at {base_url}. Is it running?", err=True)
            raise typer.Exit(code=1)
        except httpx.HTTPStatusError as exc:
            typer.echo(f"Error: {_error_detail(exc)}", err=True)
            raise typer.Exit(code=1)
    _print_json(data)


@config_app.command("set")
def config_set(
    ctx: typer.Context,
    model: Annotated[str, typer.Option("--model", help="LLM model name")],
) -> None:
    """Update application configuration."""
    base_url = ctx.obj["base_url"]
    with _make_client(base_url) as client:
        try:
            response = client.request("PATCH", "/config", json={"model": model})
            data = _handle_request(response)
        except httpx.ConnectError:
            typer.echo(f"Cannot connect to the server at {base_url}. Is it running?", err=True)
            raise typer.Exit(code=1)
        except httpx.HTTPStatusError as exc:
            typer.echo(f"Error: {_error_detail(exc)}", err=True)
            raise typer.Exit(code=1)
    _print_json(data)


@app.command("import")
def import_notes(
    ctx: typer.Context,
    file: Annotated[Path, typer.Argument(help="JSON file containing note import entries")],
) -> None:
    """Bulk-create Joplin notes from a JSON file."""
    base_url = ctx.obj["base_url"]
    try:
        entries = json.loads(file.read_text())
    except (OSError, json.JSONDecodeError) as exc:
        typer.echo(f"Error reading {file}: {exc}", err=True)
        raise typer.Exit(code=1)
    with _make_client(base_url) as client:
        try:
            response = client.request("POST", "/import", json=entries)
            data = _handle_request(response)
        except httpx.ConnectError:
            typer.echo(f"Cannot connect to the server at {base_url}. Is it running?", err=True)
            raise typer.Exit(code=1)
        except httpx.HTTPStatusError as exc:
            typer.echo(f"Error: {_error_detail(exc)}", err=True)
            raise typer.Exit(code=1)
    created = data.get("created", [])
    failed = data.get("failed", [])
    typer.echo(f"Created: {len(created)}")
    for note in created:
        typer.echo(f"  - {note['note_title']}")
    if failed:
        typer.echo(f"\nFailed: {len(failed)}")
        for note in failed:
            typer.echo(f"  - {note['note_title']}: {note['reason']}")
