"""Outils d'évaluation AgriSmart AI (Phase 5)."""

from agrismart.evaluation.metrics import (
    compute_classification_metrics,
    compute_shortcut_slice_metrics,
    save_evaluation_report,
)

__all__ = [
    "compute_classification_metrics",
    "compute_shortcut_slice_metrics",
    "save_evaluation_report",
]
