"""Analyse des couleurs RGB, du canal alpha (RGBA) et des fonds blancs en mémoire."""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd
from PIL import Image


def prepare_rgb_and_alpha_stats(pil_img: Image.Image) -> tuple[np.ndarray, dict[str, Any]]:
    """Convertit une image Pillow en RGB en mémoire et mesure le canal alpha éventuel."""
    if pil_img.mode in {"RGBA", "LA"} or (
        pil_img.mode == "P" and "transparency" in pil_img.info
    ):
        rgba = pil_img.convert("RGBA")
        rgba_arr = np.asarray(rgba, dtype=np.uint8)
        alpha = rgba_arr[:, :, 3]
        alpha_min = int(alpha.min())
        alpha_mean = float(alpha.mean())
        transparent_ratio = float(np.mean(alpha < 255))

        if alpha_min < 255:
            # Composition en mémoire sur fond blanc uniquement pour l'analyse et l'affichage.
            background = Image.new("RGBA", rgba.size, (255, 255, 255, 255))
            composited = Image.alpha_composite(background, rgba).convert("RGB")
            rgb_arr = np.asarray(composited, dtype=np.uint8)
        else:
            rgb_arr = rgba_arr[:, :, :3].copy()

        alpha_stats = {
            "has_alpha": True,
            "alpha_min": alpha_min,
            "alpha_mean": round(alpha_mean, 2),
            "transparent_pixel_ratio": round(transparent_ratio, 6),
        }
        return rgb_arr, alpha_stats

    rgb_img = pil_img.convert("RGB")
    rgb_arr = np.asarray(rgb_img, dtype=np.uint8)
    alpha_stats = {
        "has_alpha": False,
        "alpha_min": 255,
        "alpha_mean": 255.0,
        "transparent_pixel_ratio": 0.0,
    }
    return rgb_arr, alpha_stats


def compute_color_metrics(rgb_arr: np.ndarray) -> dict[str, float]:
    """Calcule moyennes/écarts-types RGB et ratio heuristique de fond blanc en bordure."""
    h, w, _ = rgb_arr.shape
    means = rgb_arr.mean(axis=(0, 1))
    stds = rgb_arr.std(axis=(0, 1))

    border_y = max(2, int(round(h * 0.05)))
    border_x = max(2, int(round(w * 0.05)))
    border_mask = np.zeros((h, w), dtype=bool)
    border_mask[:border_y, :] = True
    border_mask[-border_y:, :] = True
    border_mask[:, :border_x] = True
    border_mask[:, -border_x:] = True

    border_pixels = rgb_arr[border_mask]
    white_mask = (
        (border_pixels[:, 0] > 235)
        & (border_pixels[:, 1] > 235)
        & (border_pixels[:, 2] > 235)
    )
    white_bg_border_ratio = float(white_mask.mean()) if border_pixels.size else 0.0

    return {
        "mean_r": round(float(means[0]), 3),
        "mean_g": round(float(means[1]), 3),
        "mean_b": round(float(means[2]), 3),
        "std_r": round(float(stds[0]), 3),
        "std_g": round(float(stds[1]), 3),
        "std_b": round(float(stds[2]), 3),
        "white_bg_border_ratio": round(white_bg_border_ratio, 4),
    }


def _group_color_stats(df: pd.DataFrame, group_col: str) -> dict[str, dict[str, float]]:
    cols = [
        "mean_r",
        "mean_g",
        "mean_b",
        "std_r",
        "std_g",
        "std_b",
        "brightness_mean",
        "white_bg_border_ratio",
    ]
    available = [c for c in cols if c in df.columns]
    grouped = df.groupby(group_col, sort=True)[available].mean()
    out: dict[str, dict[str, float]] = {}
    for key, row in grouped.iterrows():
        entry = {c: round(float(row[c]), 3) for c in available}
        entry["count"] = int((df[group_col] == key).sum())
        out[str(key)] = entry
    return out


def summarize_color_by_group(df: pd.DataFrame) -> dict[str, Any]:
    """Agrège les caractéristiques colorimétriques globalement et par classe/source/mode."""
    cols = [
        "mean_r",
        "mean_g",
        "mean_b",
        "std_r",
        "std_g",
        "std_b",
        "white_bg_border_ratio",
    ]
    global_summary = {
        c: {
            "mean": round(float(df[c].mean()), 3),
            "std": round(float(df[c].std(ddof=0)), 3),
            "min": round(float(df[c].min()), 3),
            "max": round(float(df[c].max()), 3),
        }
        for c in cols
        if c in df.columns
    }
    return {
        "global": global_summary,
        "by_class": _group_color_stats(df, "class_label"),
        "by_source": (
            _group_color_stats(df, "source_dataset")
            if "source_dataset" in df.columns
            else {}
        ),
        "by_color_mode": _group_color_stats(df, "color_mode"),
        "white_bg_gt_080_by_class": (
            df.assign(is_white_bg=df["white_bg_border_ratio"] >= 0.80)
            .groupby("class_label")["is_white_bg"]
            .agg(count="sum", ratio="mean")
            .round({"ratio": 4})
            .to_dict(orient="index")
        ),
    }
