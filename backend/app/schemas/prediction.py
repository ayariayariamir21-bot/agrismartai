"""Schémas Pydantic pour l'API d'inférence AgriSmart AI (Phase 6)."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field


class HealthResponse(BaseModel):
    status: str = "ok"
    mode: str = "local_offline_cpu"
    model_loaded: bool
    checkpoint_exists: bool


class ModelInfoResponse(BaseModel):
    architecture: str = "efficientnet_b0"
    device: str = "cpu"
    dataset_state: str
    is_provisional: bool
    class_names: list[str]
    num_classes: int
    checkpoint_name: str
    test_metrics: dict[str, Any] = Field(default_factory=dict)


class ClassProbability(BaseModel):
    class_name: str
    label_fr: str
    probability: float


class PredictionResponse(BaseModel):
    predicted_class: str
    predicted_label_fr: str
    confidence: float
    confidence_threshold: float = 0.60
    is_uncertain: bool = False
    uncertainty_message: str = ""
    probabilities: list[ClassProbability]
    latency_ms: float
    dataset_state: str
    is_provisional: bool
    warning: str = ""
    heatmap_base64: str | None = None
