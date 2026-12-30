"""CIP and logo BM25.fit() must reset derived index state before rebuilding it."""

import importlib.util
import math
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parent.parent


def _load(name, relative):
    spec = importlib.util.spec_from_file_location(name, SCRIPTS / relative)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture(scope="module")
def cip():
    return _load("cip_bm25_under_test", "cip/core.py")


@pytest.fixture(scope="module")
def logo():
    return _load("logo_bm25_under_test", "logo/core.py")


@pytest.mark.parametrize("module_name", ["cip", "logo"])
def test_refit_replaces_document_frequencies_and_idf(request, module_name):
    module = request.getfixturevalue(module_name)
    index = module.BM25()
    index.fit(["button", "dialog", "menu"])
    first_idf = math.log((3 - 1 + 0.5) / (1 + 0.5) + 1)
    assert index.idf["button"] == pytest.approx(first_idf)
    first_score = index.score("button")

    index.fit(["button", "dialog", "menu"])
    assert index.doc_freqs["button"] == 1
    assert index.idf["button"] == pytest.approx(first_idf)
    assert index.score("button") == first_score

    index.fit(["button"])
    assert index.doc_freqs["button"] == 1
    assert index.idf["button"] == pytest.approx(math.log(1 / 3 + 1))
    assert index.score("button")[0][1] > 0


@pytest.mark.parametrize("module_name", ["cip", "logo"])
def test_refit_with_empty_corpus_clears_everything(request, module_name):
    module = request.getfixturevalue(module_name)
    index = module.BM25()
    index.fit(["button", "dialog", "menu"])
    index.fit([])
    assert index.N == 0
    assert index.corpus == []
    assert index.doc_lengths == []
    assert index.avgdl == 0
    assert index.idf == {}
    assert dict(index.doc_freqs) == {}
    assert index.score("button") == []


@pytest.mark.parametrize("module_name", ["cip", "logo"])
def test_blank_documents_do_not_divide_by_zero(request, module_name):
    module = request.getfixturevalue(module_name)
    index = module.BM25()
    index.fit(["!!!", "   ", "---"])
    assert index.avgdl == 1.0
    assert index.score("button") == [(0, 0), (1, 0), (2, 0)]
