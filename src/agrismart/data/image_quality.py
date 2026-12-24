"""Indicateurs heuristiques de qualité d'image (luminosité, contraste, netteté, entropie)."""

from __future__ import annotations

from typing import Any

import cv2
import numpy as np
import pandas as pd


def compute_quality_metrics(gray_arr: np.ndarray) -> tuple[dict[str, float], np.ndarray]:
    """Calcule les indicateurs de qualité sur une image en niveaux de gris (uint8)."""
    brightness_mean = float(gray_arr.mean())
    contrast_std = float(gray_arr.std())
    p5, p95 = np.percentile(gray_arr, [5, 95])

    lap_var = float(cv2.Laplacian(gray_arr, cv2.CV_64F).var())
    gx = cv2.Sobel(gray_arr, cv2.CV_64F, 1, 0, ksize=3)
    gy = cv2.Sobel(gray_arr, cv2.CV_64F, 0, 1, ksize=3)
    tenengrad = float(np.mean(gx * gx + gy * gy))

    hist256 = np.bincount(gray_arr.ravel(), minlength=256).astype(np.float64)
    total_px = hist256.sum()
    if total_px > 0:
        probs = hist256[hist256 > 0] / total_px
        shannon_entropy = float(-(probs * np.log2(probs)).sum())
    else:
        shannon_entropy = 0.0

    # Histogramme agrégé sur 16 bins (0..255) pour le profil global d'intensité.
    hist16 = hist256.reshape(16, 16).sum(axis=1)

    metrics = {
        "brightness_mean": round(brightness_mean, 3),
        "contrast_std": round(contrast_std, 3),
        "p5_intensity": round(float(p5), 2),
        "p95_intensity": round(float(p95), 2),
        "laplacian_variance": round(lap_var, 3),
        "tenengrad_sharpness": round(tenengrad, 3),
        "shannon_entropy": round(shannon_entropy, 4),
    }
    return metrics, hist16


def _flag_summary(df: pd.DataFrame, mask: pd.Series, col: str) -> dict[str, Any]:
    flagged = df.loc[mask]
    by_class = flagged["class_label"].value_counts().sort_index().to_dict()
    sample_paths = flagged.sort_values(col)["relative_path"].head(10).tolist()
    return {
        "count": int(mask.sum()),
        "percentage": round(float(mask.mean() * 100.0), 3),
        "by_class": {str(k): int(v) for k, v in by_class.items()},
        "sample_paths": sample_paths,
    }


def summarize_quality_heuristics(df: pd.DataFrame) -> dict[str, Any]:
    """Synthétise les distributions et signale les cas heuristiques extrêmes sans suppression."""
    metric_cols = [
        "brightness_mean",
        "contrast_std",
        "laplacian_variance",
        "tenengrad_sharpness",
        "shannon_entropy",
        "aspect_ratio",
    ]
    global_stats: dict[str, dict[str, float]] = {}
    for col in metric_cols:
        series = df[col].astype(float)
        global_stats[col] = {
            "min": round(float(series.min()), 4),
            "p1": round(float(series.quantile(0.01)), 4),
            "p5": round(float(series.quantile(0.05)), 4),
            "median": round(float(series.median()), 4),
            "mean": round(float(series.mean()), 4),
            "p95": round(float(series.quantile(0.95)), 4),
            "p99": round(float(series.quantile(0.99)), 4),
            "max": round(float(series.max()), 4),
            "std": round(float(series.std(ddof=0)), 4),
        }

    dark_mask = df["brightness_mean"] < 45.0
    overexp_mask = df["brightness_mean"] > 225.0
    blur_mask = df["laplacian_variance"] < 50.0
    low_contrast_mask = df["contrast_std"] < 25.0
    extreme_ar_mask = (df["aspect_ratio"] < 0.6) | (df["aspect_ratio"] > 1.8)

    by_class = (
        df.groupby("class_label", sort=True)[
            [
                "brightness_mean",
                "contrast_std",
                "laplacian_variance",
                "tenengrad_sharpness",
                "shannon_entropy",
            ]
        ]
        .agg(["mean", "median"])
        .round(3)
    )
    by_class_dict: dict[str, dict[str, float]] = {}
    for cls_name, row in by_class.iterrows():
        by_class_dict[str(cls_name)] = {
            f"{m}_{agg}": float(row[(m, agg)]) for (m, agg) in by_class.columns
        }

    return {
        "global_stats": global_stats,
        "by_class": by_class_dict,
        "heuristic_flags": {
            "very_dark_lt_45": _flag_summary(df, dark_mask, "brightness_mean"),
            "overexposed_gt_225": _flag_summary(df, overexp_mask, "brightness_mean"),
            "blurry_laplacian_lt_50": _flag_summary(df, blur_mask, "laplacian_variance"),
            "low_contrast_std_lt_25": _flag_summary(df, low_contrast_mask, "contrast_std"),
            "extreme_aspect_ratio_lt_06_or_gt_18": _flag_summary(
                df, extreme_ar_mask, "aspect_ratio"
            ),
        },
        "percentile_thresholds": {
            "brightness_p1": round(float(df["brightness_mean"].quantile(0.01)), 3),
            "brightness_p99": round(float(df["brightness_mean"].quantile(0.99)), 3),
            "laplacian_p1": round(float(df["laplacian_variance"].quantile(0.01)), 3),
            "contrast_p1": round(float(df["contrast_std"].quantile(0.01)), 3),
        },
    }
