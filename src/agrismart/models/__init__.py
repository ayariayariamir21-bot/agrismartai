"""Modèles de classification AgriSmart AI (Phase 5)."""

from agrismart.models.efficientnet import (
    EfficientNetConfig,
    build_efficientnet_b0,
    count_parameters,
    set_backbone_trainable,
)

__all__ = [
    "EfficientNetConfig",
    "build_efficientnet_b0",
    "count_parameters",
    "set_backbone_trainable",
]
