"""Public API. Clients import from here only; anything prefixed with _ is internal."""

from cohort_platform._client import Client, RunResult

__all__ = ["Client", "RunResult"]
