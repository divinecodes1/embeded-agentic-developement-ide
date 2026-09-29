"""EmbedBench-lite evaluation harness for ESD AI."""

__all__ = ["EvalCase", "EvalResult", "load_cases", "run_case", "run_suite"]


def __getattr__(name: str):
    """Import lazily so `python -m eval.runner` does not double-import."""
    if name in __all__:
        from . import runner
        return getattr(runner, name)
    raise AttributeError(name)
