"""Human entry points for discovery, capture, and the local stop latch."""

import sys
from collections.abc import Generator
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path
from time import sleep
from typing import Annotated
from uuid import UUID

import typer

from commander.interfaces import CommanderError
from commander.models import SessionConfig
from commander.runtime import DEFAULT_ROOT, open_session
from commander.session import GameSession

app = typer.Typer(no_args_is_help=True)


@contextmanager
def cli_session(artifacts: Path, test_window: bool) -> Generator[GameSession]:
    try:
        with open_session(artifacts, SessionConfig(), test_window=test_window) as session:
            yield session
    except (CommanderError, OSError) as exc:
        typer.echo(str(exc), err=True)
        raise typer.Exit(1) from exc


@app.command()
def platform_status(artifacts: Path = DEFAULT_ROOT) -> None:
    """Report desktop support and any current limitation."""
    with cli_session(artifacts, False) as session:
        typer.echo(session.status().platform.model_dump_json(indent=2))


@app.command()
def list_windows(artifacts: Path = DEFAULT_ROOT) -> None:
    """List visible candidate windows and the evidence used to identify them."""
    with cli_session(artifacts, False) as session:
        for window in session.list_windows():
            typer.echo(window.model_dump_json())


@app.command()
def screenshot(
    window_id: str,
    artifacts: Path = DEFAULT_ROOT,
    wait: Annotated[float, typer.Option(min=0, max=10)] = 0,
    test_window: bool = False,
) -> None:
    """Explicitly attach and save one focused screenshot. Optionally wait for manual focus."""
    with cli_session(artifacts, test_window) as session:
        session.attach(window_id)
        sleep(wait)
        observation, _ = session.screenshot()
        typer.echo(observation.model_dump_json(indent=2))


@app.command()
def emergency_stop(session_id: UUID, artifacts: Path = DEFAULT_ROOT) -> None:
    """Immediately latch a running local session from a separate terminal."""
    directory = artifacts.expanduser().resolve() / str(session_id)
    try:
        with (directory / "STOP").open("x", encoding="utf-8") as latch:
            latch.write(datetime.now(UTC).isoformat() + "\n")
    except FileExistsError:
        pass
    except OSError as exc:
        typer.echo(f"Could not stop session {session_id}: {exc}", err=True)
        raise typer.Exit(1) from exc
    typer.echo(f"Emergency stop latched for {session_id}.")


@app.command()
def test_window() -> None:
    """Open a synthetic Linux X11 window for independent verification."""
    if sys.platform != "linux":
        typer.echo("The test window currently requires Linux X11.", err=True)
        raise typer.Exit(1)
    from commander.platform.harness import run

    try:
        run()
    except CommanderError as exc:
        typer.echo(str(exc), err=True)
        raise typer.Exit(1) from exc
