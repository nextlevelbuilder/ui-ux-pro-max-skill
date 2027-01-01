"""Regression tests for positive cut-offs in relevance_metrics.py."""

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from relevance_metrics import check_thresholds, ndcg_at_k, precision_at_k, reciprocal_rank, validate_manifest  # noqa: E402


@pytest.mark.parametrize("k", [0, -1, -3])
def test_non_positive_k_returns_zero_baseline(k):
    assert precision_at_k([0, 1, 1], k) == 0.0
    assert reciprocal_rank([0, 1, 1], k) == 0.0
    assert ndcg_at_k([0, 1, 1], [2, 2, 2], k) == 0.0


@pytest.mark.parametrize("k", [True, False, 2.5, "3"])
def test_non_integer_k_is_rejected(k):
    with pytest.raises(ValueError, match="k must be an integer"):
        precision_at_k([1], k)


def test_positive_k_keeps_top_ranking_scores():
    assert precision_at_k([0, 1, 1], 2) == 0.5
    assert reciprocal_rank([0, 1, 1], 2) == 0.5
    assert ndcg_at_k([2, 1], [2, 1], 2) == 1.0


def test_validate_manifest_rejects_non_positive_within_top():
    manifest = {
        "schemaVersion": 1,
        "status": "approved",
        "approvingMaintainer": "maintainer",
        "runtimeFingerprint": "runtime",
        "oracleFingerprint": "oracle",
        "baselineRevision": "abcdef1",
        "metrics": {name: {"floor": 0.5} for name in [
            "routingAccuracy", "precisionAt1", "precisionAt3", "mrrAt3",
            "ndcgAt3", "negativeAbstention", "typoRecoveryAt3", "designSystemCoherence",
        ]},
        "sampleMinimums": {"cases": 1},
        "lockedCases": {"locked": {"withinTop": -1, "minimumGrade": 2}},
        "splits": {
            "calibration": {"sampleMinimums": {"cases": 1}, "metrics": {}},
            "held_out": {"sampleMinimums": {"cases": 1}, "metrics": {}},
        },
    }
    errors = validate_manifest(manifest, "runtime", "oracle")
    assert any("withinTop" in error for error in errors)


def test_check_thresholds_flags_invalid_within_top():
    report = {
        "metrics": {}, "samples": {}, "splits": {"calibration": {"metrics": {}, "samples": {}}, "held_out": {"metrics": {}, "samples": {}}},
        "cases": [{"id": "locked", "grades": [0, 2], "actual": []}],
    }
    manifest = {
        "metrics": {}, "sampleMinimums": {}, "splits": {"calibration": {"metrics": {}, "sampleMinimums": {}}, "held_out": {"metrics": {}, "sampleMinimums": {}}},
        "lockedCases": {"locked": {"withinTop": -1, "minimumGrade": 2}},
    }
    failures = check_thresholds(report, manifest)
    assert any("invalid withinTop" in failure for failure in failures)
