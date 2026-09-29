"""Compatibility entry point for the shared transport-backed pipeline."""
from esd_mcp_pipeline.pipeline import GATES, PipelineResult, run_pipeline
from esd_mcp_pipeline.pipeline import cli as _cli

if __name__ == "__main__":
    _cli()
