import subprocess
import sys

import typer

app = typer.Typer()


def _run_command(command: list[str]) -> None:
    result = subprocess.run(command)
    if result.returncode != 0:
        sys.exit(result.returncode)


@app.command()
def dev() -> None:
    """Start FastAPI with Uvicorn and auto-reload."""
    _run_command(
        [
            "uvicorn",
            "app.main:app",
            "--host",
            "0.0.0.0",
            "--port",
            "8000",
            "--reload",
        ]
    )


@app.command()
def start() -> None:
    """Start the application without auto-reload."""
    _run_command(
        [
            "uvicorn",
            "app.main:app",
            "--host",
            "0.0.0.0",
            "--port",
            "8000",
        ]
    )


@app.command()
def lint() -> None:
    """Run Ruff checks."""
    _run_command(["ruff", "check", "."])


@app.command()
def format_code() -> None:
    """Format Python files using Ruff."""
    _run_command(["ruff", "format", "."])


@app.command(name="format-check")
def format_check() -> None:
    """Check formatting without modifying files."""
    _run_command(["ruff", "format", "--check", "."])


@app.command()
def test() -> None:
    """Run the pytest test suite."""
    _run_command(["pytest"])


@app.command()
def worker() -> None:
    """Start the Celery worker."""
    _run_command(
        [
            "celery",
            "-A",
            "app.workers.celery_app:celery_app",
            "worker",
            "--pool=solo",
            "--loglevel=info",
        ]
    )


@app.command()
def beat() -> None:
    """Start the Celery Beat scheduler."""
    _run_command(
        [
            "celery",
            "-A",
            "app.workers.celery_app:celery_app",
            "beat",
            "--loglevel=info",
        ]
    )


if __name__ == "__main__":
    app()
