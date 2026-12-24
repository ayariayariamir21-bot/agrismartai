"""Tests automatisés du pipeline de prétraitement EfficientNet-B0 — Phase 4."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import torch
from PIL import Image

PROJECT_ROOT = Path(__file__).resolve().parent.parent
SRC_DIR = PROJECT_ROOT / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from agrismart.data.dataset import OliveLeafDataset, build_weighted_sampler_from_labels, compute_class_weights
from agrismart.data.download import compute_sha256
from agrismart.data.preprocessing import (
    DEFAULT_NEUTRAL_RGB,
    IMAGENET_MEAN,
    IMAGENET_STD,
    convert_to_rgb_deterministic,
    normalize_rgb_pil_to_tensor,
    resize_with_aspect_ratio_and_pad,
)
from agrismart.data.transforms import (
    build_eval_transform,
    build_train_transform,
    load_preprocessing_config,
)

CFG_PATH = PROJECT_ROOT / "configs" / "preprocessing.yaml"
RAW_ROOT = PROJECT_ROOT / "data" / "raw" / "uma_olive_leaf"
PROCESSED_DIR = PROJECT_ROOT / "data" / "processed" / "olive_leaf_v1"


def test_rgb_rgba_and_grayscale_conversions() -> None:
    """Vérifie les conversions RGB, RGBA (composition alpha exacte) et niveaux de gris."""
    # RGB conservé intact
    rgb_in = Image.new("RGB", (10, 10), (12, 34, 56))
    rgb_out = convert_to_rgb_deterministic(rgb_in, bg_rgb=DEFAULT_NEUTRAL_RGB)
    assert rgb_out.mode == "RGB"
    assert rgb_out.getpixel((5, 5)) == (12, 34, 56)

    # RGBA transparent -> fond neutre exactement (124, 116, 104) même avec RGB caché (255, 0, 0)
    rgba_in = Image.new("RGBA", (10, 10), (255, 0, 0, 0))
    rgba_out = convert_to_rgb_deterministic(rgba_in, bg_rgb=(124, 116, 104))
    assert rgba_out.mode == "RGB"
    assert rgba_out.getpixel((5, 5)) == (124, 116, 104)

    # RGBA opaque -> pixel avant-plan conservé
    rgba_opaque = Image.new("RGBA", (10, 10), (40, 160, 60, 255))
    assert convert_to_rgb_deterministic(rgba_opaque, bg_rgb=(124, 116, 104)).getpixel((0, 0)) == (40, 160, 60)

    # Grayscale L -> RGB 3 canaux identiques
    gray_in = Image.new("L", (10, 10), 99)
    gray_out = convert_to_rgb_deterministic(gray_in)
    assert gray_out.mode == "RGB"
    assert gray_out.getpixel((2, 2)) == (99, 99, 99)

    # LA transparent -> fond neutre
    la_in = Image.new("LA", (10, 10), (200, 0))
    la_out = convert_to_rgb_deterministic(la_in, bg_rgb=(124, 116, 104))
    assert la_out.mode == "RGB"
    assert la_out.getpixel((2, 2)) == (124, 116, 104)


def test_aspect_ratio_preservation_and_224_output() -> None:
    """Vérifie le letterboxing sans étirement pour 1920x540 et 800x600 vers 224x224."""
    # Panoramique 1920x540 -> contenu utile ~224x63 centré avec padding en haut/bas
    pano = Image.new("RGB", (1920, 540), (30, 180, 50))
    padded_pano = resize_with_aspect_ratio_and_pad(
        pano, target_size=(224, 224), pad_fill_rgb=DEFAULT_NEUTRAL_RGB
    )
    assert padded_pano.size == (224, 224)
    assert padded_pano.getpixel((112, 10)) == DEFAULT_NEUTRAL_RGB  # bande haute paddée
    assert padded_pano.getpixel((112, 213)) == DEFAULT_NEUTRAL_RGB  # bande basse paddée
    assert padded_pano.getpixel((112, 112)) == (30, 180, 50)  # contenu central préservé

    # 800x600 -> contenu utile 224x168 (+28 px haut/bas)
    img_4_3 = Image.new("RGB", (800, 600), (200, 150, 100))
    padded_4_3 = resize_with_aspect_ratio_and_pad(
        img_4_3, target_size=(224, 224), pad_fill_rgb=DEFAULT_NEUTRAL_RGB
    )
    assert padded_4_3.size == (224, 224)
    assert padded_4_3.getpixel((112, 10)) == DEFAULT_NEUTRAL_RGB
    assert padded_4_3.getpixel((112, 112)) == (200, 150, 100)


def test_imagenet_normalization_and_determinism() -> None:
    """Vérifie la normalisation ImageNet exacte et le déterminisme val/test."""
    solid = Image.new("RGB", (224, 224), (255, 128, 0))
    t = normalize_rgb_pil_to_tensor(solid, mean=IMAGENET_MEAN, std=IMAGENET_STD)
    assert t.shape == (3, 224, 224)
    assert t.dtype == torch.float32
    expected_r = (1.0 - IMAGENET_MEAN[0]) / IMAGENET_STD[0]
    expected_g = ((128.0 / 255.0) - IMAGENET_MEAN[1]) / IMAGENET_STD[1]
    expected_b = (0.0 - IMAGENET_MEAN[2]) / IMAGENET_STD[2]
    assert np.allclose(t[0, 0, 0].item(), expected_r, atol=1e-4)
    assert np.allclose(t[1, 0, 0].item(), expected_g, atol=1e-4)
    assert np.allclose(t[2, 0, 0].item(), expected_b, atol=1e-4)

    cfg = load_preprocessing_config(CFG_PATH)
    eval_tf = build_eval_transform(cfg)
    raw_img = Image.new("RGBA", (320, 180), (60, 140, 80, 200))
    out1 = eval_tf(raw_img)
    out2 = eval_tf(raw_img)
    assert torch.equal(out1, out2)

    # Augmentation dynamique : retourne bien (3, 224, 224) sans NaN
    train_tf = build_train_transform(cfg, seed=42)
    t_out = train_tf(raw_img)
    assert t_out.shape == (3, 224, 224)
    assert not torch.isnan(t_out).any()


def test_olive_leaf_dataset_readonly_and_imbalance_helpers() -> None:
    """Teste OliveLeafDataset sur vraies images (dont RGBA) sans modifier les fichiers bruts."""
    cfg = load_preprocessing_config(CFG_PATH)
    manifest_csv = PROCESSED_DIR / "dataset_manifest.csv"
    c2i = json.loads((PROCESSED_DIR / "class_to_idx.json").read_text(encoding="utf-8"))

    eval_tf = build_eval_transform(cfg)
    train_tf = build_train_transform(cfg, seed=42)

    val_ds = OliveLeafDataset(manifest_csv, RAW_ROOT, split="val", class_to_idx=c2i, transform=eval_tf)
    train_ds = OliveLeafDataset(manifest_csv, RAW_ROOT, split="train", class_to_idx=c2i, transform=train_tf)
    assert len(val_ds) > 0 and len(train_ds) > 0

    # Localiser une vraie image RGBA dans train et vérifier que son SHA256 ne bouge pas.
    df_train = train_ds.df
    rgba_idx = int(df_train.index[df_train["color_mode"] == "RGBA"][0])
    rgba_path = train_ds.samples[rgba_idx][0]
    sha_before = compute_sha256(rgba_path)
    tensor_rgba, label_rgba = train_ds[rgba_idx]
    sha_after = compute_sha256(rgba_path)

    assert tensor_rgba.shape == (3, 224, 224)
    assert 0 <= label_rgba < len(c2i)
    assert sha_before == sha_after

    # Test des helpers de pondération / sampler
    weights = compute_class_weights(train_ds.get_class_counts(), c2i, scheme="sqrt_inv")
    assert weights.shape == (len(c2i),)
    assert torch.all(weights > 0)
    sampler = build_weighted_sampler_from_labels(train_ds.targets[:100], scheme="sqrt_inv", seed=42)
    assert len(sampler) == 100
