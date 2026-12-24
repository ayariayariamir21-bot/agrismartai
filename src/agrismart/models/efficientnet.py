"""Constructeur EfficientNet-B0 et contrôle du gel du backbone (Phase 5)."""

from __future__ import annotations

from dataclasses import dataclass

from torch import nn
from torchvision.models import EfficientNet_B0_Weights, efficientnet_b0


@dataclass
class EfficientNetConfig:
    """Configuration du classifieur EfficientNet-B0."""

    num_classes: int
    pretrained: bool = True
    dropout: float = 0.2
    freeze_backbone: bool = False
    unfreeze_last_n_blocks: int = 0


def set_backbone_trainable(
    model: nn.Module,
    trainable: bool,
    unfreeze_last_n_blocks: int = 0,
) -> None:
    """Active/gèle le backbone EfficientNet-B0 tout en gardant la tête entraînable.

    Si `trainable=True`, tous les blocs de `model.features` sont dégelés.
    Si `trainable=False`, `model.features` est gelé puis les `unfreeze_last_n_blocks`
    derniers sous-modules de `model.features` sont dégelés si `unfreeze_last_n_blocks > 0`.
    """
    if hasattr(model, "features"):
        feature_blocks = list(model.features.children())
        for param in model.features.parameters():
            param.requires_grad = bool(trainable)
        if not trainable and unfreeze_last_n_blocks > 0:
            for block in feature_blocks[-unfreeze_last_n_blocks:]:
                for param in block.parameters():
                    param.requires_grad = True

    if hasattr(model, "classifier"):
        for param in model.classifier.parameters():
            param.requires_grad = True


def build_efficientnet_b0(
    num_classes: int,
    pretrained: bool = True,
    dropout: float = 0.2,
    freeze_backbone: bool = False,
    unfreeze_last_n_blocks: int = 0,
) -> nn.Module:
    """Construit un modèle EfficientNet-B0 adapté au nombre de classes cible."""
    if num_classes < 2:
        raise ValueError(f"num_classes doit être >= 2, reçu : {num_classes}")

    weights = EfficientNet_B0_Weights.DEFAULT if pretrained else None
    model = efficientnet_b0(weights=weights)
    in_features = model.classifier[1].in_features
    model.classifier = nn.Sequential(
        nn.Dropout(p=dropout, inplace=True),
        nn.Linear(in_features, num_classes),
    )
    set_backbone_trainable(
        model,
        trainable=not freeze_backbone,
        unfreeze_last_n_blocks=unfreeze_last_n_blocks,
    )
    return model


def count_parameters(model: nn.Module) -> dict[str, int]:
    """Retourne les compteurs total / entraînables / gelés."""
    total = sum(p.numel() for p in model.parameters())
    trainable = sum(p.numel() for p in model.parameters() if p.requires_grad)
    return {
        "total": int(total),
        "trainable": int(trainable),
        "frozen": int(total - trainable),
    }
