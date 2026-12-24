"""Transformations déterministes (val/test) et augmentations dynamiques (train)."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import torch
import yaml
from PIL import Image
from torchvision.transforms import functional as TF

from agrismart.data.preprocessing import (
    DEFAULT_NEUTRAL_RGB,
    IMAGENET_MEAN,
    IMAGENET_STD,
    convert_to_rgb_deterministic,
    normalize_rgb_pil_to_tensor,
    resize_with_aspect_ratio_and_pad,
    resolve_interpolation,
)


def load_preprocessing_config(config_path: Path) -> dict[str, Any]:
    """Charge le fichier YAML de configuration de prétraitement."""
    data = yaml.safe_load(config_path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError(f"Configuration YAML invalide : {config_path}")
    return data


class DeterministicEvalTransform:
    """Pipeline déterministe pour validation et test (zéro aléa, sans étirement)."""

    def __init__(
        self,
        target_size: tuple[int, int] = (224, 224),
        rgba_background_rgb: tuple[int, int, int] = DEFAULT_NEUTRAL_RGB,
        pad_fill_rgb: tuple[int, int, int] = DEFAULT_NEUTRAL_RGB,
        interpolation: Image.Resampling = Image.Resampling.BICUBIC,
        mean: tuple[float, float, float] = IMAGENET_MEAN,
        std: tuple[float, float, float] = IMAGENET_STD,
    ) -> None:
        self.target_size = target_size
        self.rgba_background_rgb = rgba_background_rgb
        self.pad_fill_rgb = pad_fill_rgb
        self.interpolation = interpolation
        self.mean = mean
        self.std = std

    def __call__(self, img: Image.Image) -> torch.Tensor:
        rgb = convert_to_rgb_deterministic(img, bg_rgb=self.rgba_background_rgb)
        letterboxed = resize_with_aspect_ratio_and_pad(
            rgb,
            target_size=self.target_size,
            pad_fill_rgb=self.pad_fill_rgb,
            interpolation=self.interpolation,
        )
        return normalize_rgb_pil_to_tensor(letterboxed, mean=self.mean, std=self.std)


class DynamicTrainTransform:
    """Augmentations dynamiques modérées appliquées en mémoire pendant l'entraînement.

    Conserve le ratio d'aspect, ne modifie jamais les fichiers sources, et fixe hue=0.0
    pour ne pas altérer les teintes pathologiques (chlorose, jaunissement, nécrose).
    """

    def __init__(
        self,
        target_size: tuple[int, int] = (224, 224),
        rgba_background_rgb: tuple[int, int, int] = DEFAULT_NEUTRAL_RGB,
        pad_fill_rgb: tuple[int, int, int] = DEFAULT_NEUTRAL_RGB,
        interpolation: Image.Resampling = Image.Resampling.BICUBIC,
        mean: tuple[float, float, float] = IMAGENET_MEAN,
        std: tuple[float, float, float] = IMAGENET_STD,
        horizontal_flip_p: float = 0.5,
        vertical_flip_p: float = 0.5,
        max_rotation_deg: float = 15.0,
        scale_range: tuple[float, float] = (0.92, 1.08),
        max_translate_frac: float = 0.0,
        brightness_jitter: float = 0.10,
        contrast_jitter: float = 0.10,
        saturation_jitter: float = 0.08,
        hue_jitter: float = 0.0,
        seed: int | None = None,
    ) -> None:
        self.target_size = target_size
        self.rgba_background_rgb = rgba_background_rgb
        self.pad_fill_rgb = pad_fill_rgb
        self.interpolation = interpolation
        self.mean = mean
        self.std = std
        self.horizontal_flip_p = horizontal_flip_p
        self.vertical_flip_p = vertical_flip_p
        self.max_rotation_deg = max_rotation_deg
        self.scale_range = scale_range
        self.max_translate_frac = max(0.0, float(max_translate_frac))
        self.brightness_jitter = brightness_jitter
        self.contrast_jitter = contrast_jitter
        self.saturation_jitter = saturation_jitter
        self.hue_jitter = hue_jitter
        self._gen = torch.Generator()
        if seed is not None:
            self._gen.manual_seed(seed)

    def _rand_uniform(self, low: float, high: float) -> float:
        return float(torch.empty(1).uniform_(low, high, generator=self._gen).item())

    def __call__(self, img: Image.Image) -> torch.Tensor:
        rgb = convert_to_rgb_deterministic(img, bg_rgb=self.rgba_background_rgb)
        # Letterbox avant affine pour une échelle et un remplissage neutre cohérents.
        canvas = resize_with_aspect_ratio_and_pad(
            rgb,
            target_size=self.target_size,
            pad_fill_rgb=self.pad_fill_rgb,
            interpolation=self.interpolation,
        )

        if self._rand_uniform(0.0, 1.0) < self.horizontal_flip_p:
            canvas = TF.hflip(canvas)
        if self._rand_uniform(0.0, 1.0) < self.vertical_flip_p:
            canvas = TF.vflip(canvas)

        angle = self._rand_uniform(-self.max_rotation_deg, self.max_rotation_deg)
        scale = self._rand_uniform(self.scale_range[0], self.scale_range[1])
        if self.max_translate_frac > 0.0:
            max_dx = self.max_translate_frac * self.target_size[0]
            max_dy = self.max_translate_frac * self.target_size[1]
            tx = int(round(self._rand_uniform(-max_dx, max_dx)))
            ty = int(round(self._rand_uniform(-max_dy, max_dy)))
        else:
            tx, ty = 0, 0
        canvas = TF.affine(
            canvas,
            angle=angle,
            translate=[tx, ty],
            scale=scale,
            shear=[0.0, 0.0],
            interpolation=TF.InterpolationMode.BILINEAR,
            fill=list(self.pad_fill_rgb),
        )

        if self.brightness_jitter > 0:
            canvas = TF.adjust_brightness(
                canvas, self._rand_uniform(1.0 - self.brightness_jitter, 1.0 + self.brightness_jitter)
            )
        if self.contrast_jitter > 0:
            canvas = TF.adjust_contrast(
                canvas, self._rand_uniform(1.0 - self.contrast_jitter, 1.0 + self.contrast_jitter)
            )
        if self.saturation_jitter > 0:
            canvas = TF.adjust_saturation(
                canvas, self._rand_uniform(1.0 - self.saturation_jitter, 1.0 + self.saturation_jitter)
            )
        if self.hue_jitter > 0:
            canvas = TF.adjust_hue(canvas, self._rand_uniform(-self.hue_jitter, self.hue_jitter))

        return normalize_rgb_pil_to_tensor(canvas, mean=self.mean, std=self.std)


def build_eval_transform(config: dict[str, Any] | None = None) -> DeterministicEvalTransform:
    """Instancie le pipeline déterministe val/test à partir du dictionnaire YAML."""
    img_cfg = (config or {}).get("image", {})
    norm_cfg = (config or {}).get("normalization", {})
    t_size = tuple(img_cfg.get("target_size", (224, 224)))
    return DeterministicEvalTransform(
        target_size=(int(t_size[0]), int(t_size[1])),
        rgba_background_rgb=tuple(img_cfg.get("rgba_background_rgb", DEFAULT_NEUTRAL_RGB)),
        pad_fill_rgb=tuple(img_cfg.get("pad_fill_rgb", DEFAULT_NEUTRAL_RGB)),
        interpolation=resolve_interpolation(img_cfg.get("interpolation", "bicubic")),
        mean=tuple(norm_cfg.get("imagenet_mean", IMAGENET_MEAN)),
        std=tuple(norm_cfg.get("imagenet_std", IMAGENET_STD)),
    )


def build_train_transform(
    config: dict[str, Any] | None = None,
    seed: int | None = None,
) -> DynamicTrainTransform:
    """Instancie le pipeline d'augmentation dynamique d'entraînement depuis YAML."""
    img_cfg = (config or {}).get("image", {})
    norm_cfg = (config or {}).get("normalization", {})
    aug_cfg = (config or {}).get("train_augmentation", {})
    t_size = tuple(img_cfg.get("target_size", (224, 224)))
    s_range = tuple(aug_cfg.get("scale_range", (0.92, 1.08)))
    return DynamicTrainTransform(
        target_size=(int(t_size[0]), int(t_size[1])),
        rgba_background_rgb=tuple(img_cfg.get("rgba_background_rgb", DEFAULT_NEUTRAL_RGB)),
        pad_fill_rgb=tuple(img_cfg.get("pad_fill_rgb", DEFAULT_NEUTRAL_RGB)),
        interpolation=resolve_interpolation(img_cfg.get("interpolation", "bicubic")),
        mean=tuple(norm_cfg.get("imagenet_mean", IMAGENET_MEAN)),
        std=tuple(norm_cfg.get("imagenet_std", IMAGENET_STD)),
        horizontal_flip_p=float(aug_cfg.get("horizontal_flip_p", 0.5)),
        vertical_flip_p=float(aug_cfg.get("vertical_flip_p", 0.5)),
        max_rotation_deg=float(aug_cfg.get("max_rotation_deg", 15.0)),
        scale_range=(float(s_range[0]), float(s_range[1])),
        max_translate_frac=float(aug_cfg.get("max_translate_frac", 0.0)),
        brightness_jitter=float(aug_cfg.get("brightness_jitter", 0.10)),
        contrast_jitter=float(aug_cfg.get("contrast_jitter", 0.10)),
        saturation_jitter=float(aug_cfg.get("saturation_jitter", 0.08)),
        hue_jitter=float(aug_cfg.get("hue_jitter", 0.0)),
        seed=seed,
    )
