"""EurW&B Python SDK - European Weights & Biases."""

from eurwb.run import Run
from eurwb.client import EurWBClient
from eurwb.config import Config

__version__ = "0.1.0"

# Global state
_client: EurWBClient | None = None
_current_run: Run | None = None


def login(api_key: str | None = None, api_url: str | None = None) -> None:
    """
    Configure the SDK with API credentials.

    Args:
        api_key: API key for authentication. If not provided, uses EURWB_API_KEY env var.
        api_url: API URL. If not provided, uses EURWB_API_URL env var or default.
    """
    global _client
    config = Config(api_key=api_key, api_url=api_url)
    _client = EurWBClient(config)


def init(
    project: str,
    config: dict | None = None,
    name: str | None = None,
    tags: list[str] | None = None,
    notes: str | None = None,
    resume: bool = False,
    run_id: str | None = None,
) -> Run:
    """
    Initialize a new run or resume an existing one.

    Args:
        project: Project identifier (org/project or just project name)
        config: Hyperparameters and configuration for the run
        name: Optional display name for the run
        tags: Optional list of tags
        notes: Optional notes about the run
        resume: Whether to resume an existing run
        run_id: Specific run ID (generated if not provided)

    Returns:
        Run object for logging metrics and artifacts

    Example:
        >>> import eurwb
        >>> run = eurwb.init(project="my-project", config={"lr": 0.01})
        >>> run.log({"loss": 0.5})
        >>> run.finish()
    """
    global _client, _current_run

    if _client is None:
        login()

    run = Run(
        client=_client,
        project=project,
        config=config or {},
        name=name,
        tags=tags or [],
        notes=notes,
        resume=resume,
        run_id=run_id,
    )
    run.start()
    _current_run = run
    return run


def log(data: dict, step: int | None = None, commit: bool = True) -> None:
    """
    Log metrics to the current run.

    Args:
        data: Dictionary of metric key-value pairs
        step: Optional step number (auto-incremented if not provided)
        commit: Whether to commit immediately

    Example:
        >>> eurwb.log({"loss": 0.5, "accuracy": 0.95})
    """
    if _current_run is None:
        raise RuntimeError("No active run. Call eurwb.init() first.")
    _current_run.log(data, step=step, commit=commit)


def log_artifact(
    path: str,
    name: str | None = None,
    type: str = "file",
    metadata: dict | None = None,
) -> None:
    """
    Log an artifact to the current run.

    Args:
        path: Path to the file or directory
        name: Artifact name (defaults to filename)
        type: Artifact type (file, model, dataset, etc.)
        metadata: Optional metadata dict

    Example:
        >>> eurwb.log_artifact("model.pt", name="best-model", type="model")
    """
    if _current_run is None:
        raise RuntimeError("No active run. Call eurwb.init() first.")
    _current_run.log_artifact(path, name=name, type=type, metadata=metadata)


def finish(exit_code: int = 0) -> None:
    """
    Finish the current run.

    Args:
        exit_code: Exit code (0 for success)
    """
    global _current_run
    if _current_run is not None:
        _current_run.finish(exit_code=exit_code)
        _current_run = None


def get_run() -> Run | None:
    """Get the current active run."""
    return _current_run


__all__ = [
    "login",
    "init",
    "log",
    "log_artifact",
    "finish",
    "get_run",
    "Run",
    "EurWBClient",
    "Config",
]
