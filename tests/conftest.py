import json

import pytest

from fundreport import generate


@pytest.fixture(scope="session")
def dataset(tmp_path_factory):
    """One generated test set, shared by all tests (PDF rendering takes a moment)."""
    out = tmp_path_factory.mktemp("data")
    truth = generate.generate(out, seed=7)
    return out, truth


@pytest.fixture
def truth_file(dataset):
    out, _ = dataset
    return json.loads((out / "truth.json").read_text())
