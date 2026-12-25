"""The Python package installs and has one described sub-package per job in the design."""

import importlib

import pytest

JOBS = ["ingest", "propensity", "discount", "recommend", "replay", "brief", "assistant"]


@pytest.mark.parametrize("job", JOBS)
def test_job_package_imports_and_says_what_it_does(job):
    assert importlib.import_module(f"retail.{job}").__doc__
