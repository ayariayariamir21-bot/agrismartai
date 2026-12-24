"""Pipeline déterministe de prétraitement d'images pour TorchVision EfficientNet-B0."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import numpy as np
import torch
from PIL import Image, ImageOps

IMAGENET_MEAN: tuple[float, float, float] = (0.485, 0.456, 0.406)
IMAGENET_STD: tuple[float, float, float] = (0.229, 0.224, 0.225)
# Gris neutre ImageNet : round(255 * [0.485, 0.456, 0.406]) = (124, 116, 104).
DEFAULT_NEUTRAL_RGB: tuple[int, int, int] = (124, 116, 104)

_INTERPOLATION_MAP: dict[str, Image.Resampling] = {
    "nearest": Image.Resampling.NEAREST,
    "bilinear": Image.Resampling.BILINEAR,
    "bicubic": Image.Resampling.BICUBIC,
    "lanczos": Image.Resampling.LANCZOS,
}


def resolve_interpolation(name: str) -> Image.Resampling:
    """Convertit un nom de méthode d'interpolation YAML vers Image.Resampling."""
    key = name.strip().lower()
    if key not in _INTERPOLATION_MAP:
        raise ValueError(f"Interpolation non supportée : {name}. Choix : {sorted(_INTERPOLATION_MAP)}")
    return _INTERPOLATION_MAP[key]


def load_image_safely(image_path: Path, apply_exif_transpose: bool = True) -> Image.Image:
    """Ouvre et décode une image en lecture seule sans modifier le fichier source."""
    with Image.open(image_path) as img:
        img.load()
        loaded = img.copy()
    if apply_exif_transpose:
        loaded = ImageOps.exif_transpose(loaded)
    return loaded


def convert_to_rgb_deterministic(
    img: Image.Image,
    bg_rgb: tuple[int, int, int] = DEFAULT_NEUTRAL_RGB,
) -> Image.Image:
    """Convertit proprement RGBA, LA, palette transparente ou niveaux de gris vers RGB.

    Pour les images avec canal alpha (ex. les 321 PNG RGBA panoramiques du dataset),
    applique une composition alpha explicite sur `bg_rgb` :
        out = alpha * fg + (1 - alpha) * bg_rgb
    """
    if img.mode in {"RGBA", "LA"} or (img.mode == "P" and "transparency" in img.info):
        rgba = img.convert("RGBA")
        background = Image.new("RGBA", rgba.size, (*bg_rgb, 255))
        return Image.alpha_composite(background, rgba).convert("RGB")

    if img.mode in {"L", "I", "F", "1"}:
        gray = img.convert("L")
        return Image.merge("RGB", (gray, gray, gray))

    if img.mode == "RGB":
        return img.copy()

    return img.convert("RGB")


def resize_with_aspect_ratio_and_pad(
    rgb_img: Image.Image,
    target_size: tuple[int, int] = (224, 224),
    pad_fill_rgb: tuple[int, int, int] = DEFAULT_NEUTRAL_RGB,
    interpolation: Image.Resampling = Image.Resampling.BICUBIC,
) -> Image.Image:
    """Redimensionne en préservant strictement le ratio d'aspect puis centre avec padding."""
    target_w, target_h = target_size
    if target_w <= 0 or target_h <= 0:
        raise ValueError(f"target_size invalide : {target_size}")

    src_w, src_h = rgb_img.size
    if src_w <= 0 or src_h <= 0:
        raise ValueError(f"Dimensions image source invalides : {(src_w, src_h)}")

    scale = min(target_w / src_w, target_h / src_h)
    new_w = max(1, min(target_w, int(round(src_w * scale))))
    new_h = max(1, min(target_h, int(round(src_h * scale))))

    if (new_w, new_h) != (src_w, src_h):
        resized = rgb_img.resize((new_w, new_h), resample=interpolation)
    else:
        resized = rgb_img

    canvas = Image.new("RGB", (target_w, target_h), color=pad_fill_rgb)
    offset_x = (target_w - new_w) // 2
    offset_y = (target_h - new_h) // 2
    canvas.paste(resized, (offset_x, offset_y))
    return canvas


def normalize_rgb_pil_to_tensor(
    rgb_img: Image.Image,
    mean: tuple[float, float, float] = IMAGENET_MEAN,
    std: tuple[float, float, float] = IMAGENET_STD,
) -> torch.Tensor:
    """Convertit une image PIL RGB en tenseur float32 (3, H, W) normalisé ImageNet."""
    if rgb_img.mode != "RGB":
        raise ValueError(f"Mode RGB attendu pour la normalisation, reçu : {rgb_img.mode}")

    arr = np.asarray(rgb_img, dtype=np.float32) / 255.0
    tensor = torch.from_numpy(arr).permute(2, 0, 1).contiguous()
    mean_t = torch.tensor(mean, dtype=torch.float32).view(3, 1, 1)
    std_t = torch.tensor(std, dtype=torch.float32).view(3, 1, 1)
    return (tensor - mean_t) / std_t


def preprocess_image_file(
    image_path: Path,
    config: dict[str, Any] | None = None,
) -> torch.Tensor:
    """Applique le pipeline déterministe complet sur un fichier image en lecture seule."""
    img_cfg = (config or {}).get("image", {})
    norm_cfg = (config or {}).get("normalization", {})

    target_size = tuple(img_cfg.get("target_size", (224, 224)))
    bg_rgb = tuple(img_cfg.get("rgba_background_rgb", DEFAULT_NEUTRAL_RGB))
    pad_rgb = tuple(img_cfg.get("pad_fill_rgb", DEFAULT_NEUTRAL_RGB))
    interp = resolve_interpolation(img_cfg.get("interpolation", "bicubic"))
    apply_exif = bool(img_cfg.get("apply_exif_transpose", True))
    mean = tuple(norm_cfg.get("imagenet_mean", IMAGENET_MEAN))
    std = tuple(norm_cfg.get("imagenet_std", IMAGENET_STD))

    loaded = load_image_safely(image_path, apply_exif_transpose=apply_exif)
    rgb = convert_to_rgb_deterministic(loaded, bg_rgb=bg_rgb)
    letterboxed = resize_with_aspect_ratio_and_pad(
        rgb,
        target_size=(int(target_size[0]), int(target_size[1])),
        pad_fill_rgb=pad_rgb,
        interpolation=interp,
    )
    return normalize_rgb_pil_to_tensor(letterboxed, mean=mean, std=std)
