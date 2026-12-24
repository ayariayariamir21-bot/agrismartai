"""Génération des 12 figures EDA et des planches-contacts (conversion RGB en mémoire)."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from PIL import Image, ImageOps

from agrismart.data.audit import EXPECTED_CLASSES
from agrismart.data.color_analysis import prepare_rgb_and_alpha_stats

SPLIT_COLORS = {"train": "#2b6cb0", "val": "#dd6b20", "test": "#2f855a"}
CLASS_PALETTE = [
    "#2f855a",
    "#c53030",
    "#d69e2e",
    "#4a5568",
    "#3182ce",
    "#805ad5",
    "#dd6b20",
    "#b83280",
    "#319795",
]


def _setup_style() -> None:
    plt.rcParams.update(
        {
            "figure.facecolor": "white",
            "axes.facecolor": "#fafafa",
            "axes.grid": True,
            "grid.alpha": 0.3,
            "font.size": 10,
            "axes.titlesize": 12,
            "axes.titleweight": "bold",
        }
    )


def _save_fig(fig: plt.Figure, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, dpi=150, bbox_inches="tight")
    plt.close(fig)


def _plot_class_distribution(df: pd.DataFrame, out_path: Path) -> None:
    counts = df["class_label"].value_counts().reindex(EXPECTED_CLASSES, fill_value=0)
    total = int(counts.sum())
    pcts = counts / total * 100.0
    ratio = counts.max() / max(counts.min(), 1)

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(15, 6), gridspec_kw={"width_ratios": [1.4, 1.0]})
    bars = ax1.barh(counts.index[::-1], counts.values[::-1], color=CLASS_PALETTE[::-1], edgecolor="black", linewidth=0.5)
    ax1.set_title("Class Distribution (Classification Subset, N = 12,157)")
    ax1.set_xlabel("Number of images")
    for bar, val, pct in zip(bars, counts.values[::-1], pcts.values[::-1]):
        ax1.text(val + 45, bar.get_y() + bar.get_height() / 2, f"{val:,} ({pct:.2f}%)", va="center", fontsize=9)
    ax1.set_xlim(0, counts.max() * 1.24)

    # Visualisation log-scale du déséquilibre
    ax2.bar(range(len(counts)), counts.values, color=CLASS_PALETTE, edgecolor="black", linewidth=0.5)
    ax2.set_yscale("log")
    ax2.set_xticks(range(len(counts)))
    ax2.set_xticklabels(counts.index, rotation=40, ha="right", fontsize=8.5)
    ax2.set_ylabel("Image count (log scale)")
    ax2.set_title(f"Class Imbalance Profile (Max/Min = {ratio:.2f}:1)")
    ax2.axhline(counts.median(), color="#e53e3e", linestyle="--", linewidth=1.2, label=f"Median ({int(counts.median())})")
    ax2.legend()

    fig.tight_layout()
    _save_fig(fig, out_path)


def _plot_class_distribution_by_split(df: pd.DataFrame, out_path: Path) -> None:
    splits = ["train", "val", "test"]
    ct = pd.crosstab(df["class_label"], df["split"]).reindex(index=EXPECTED_CLASSES, columns=splits, fill_value=0)
    ct_pct = ct.div(ct.sum(axis=0), axis=1) * 100.0

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(16, 6.2))
    x = np.arange(len(EXPECTED_CLASSES))
    width = 0.27
    for idx, split in enumerate(splits):
        ax1.bar(x + (idx - 1) * width, ct_pct[split].values, width, label=f"{split} (n={int(ct[split].sum()):,})", color=SPLIT_COLORS[split])
    ax1.set_xticks(x)
    ax1.set_xticklabels(EXPECTED_CLASSES, rotation=38, ha="right", fontsize=8.5)
    ax1.set_ylabel("Share within split (%)")
    ax1.set_title("Normalized Class Distribution Across Splits")
    ax1.legend()

    bottom = np.zeros(len(EXPECTED_CLASSES))
    for split in splits:
        vals = ct[split].values
        ax2.bar(x, vals, bottom=bottom, label=split, color=SPLIT_COLORS[split], edgecolor="white", linewidth=0.5)
        bottom += vals
    ax2.set_xticks(x)
    ax2.set_xticklabels(EXPECTED_CLASSES, rotation=38, ha="right", fontsize=8.5)
    ax2.set_ylabel("Number of images")
    ax2.set_title("Stacked Image Counts by Class and Split")
    ax2.legend()

    fig.tight_layout()
    _save_fig(fig, out_path)


def _plot_dimension_hist(series: pd.Series, title: str, xlabel: str, color: str, out_path: Path) -> None:
    fig, ax = plt.subplots(figsize=(10, 5.2))
    ax.hist(series.values, bins=50, color=color, edgecolor="white", linewidth=0.4, alpha=0.9)
    ax.axvline(series.mean(), color="#c53030", linestyle="--", linewidth=1.4, label=f"Mean: {series.mean():.1f} px")
    ax.axvline(series.median(), color="#1a202c", linestyle="-.", linewidth=1.4, label=f"Median: {series.median():.1f} px")
    ax.set_title(title)
    ax.set_xlabel(xlabel)
    ax.set_ylabel("Number of images")
    ax.legend()
    fig.tight_layout()
    _save_fig(fig, out_path)


def _plot_aspect_ratio(df: pd.DataFrame, out_path: Path) -> None:
    ar = df["aspect_ratio"].astype(float)
    fig, ax = plt.subplots(figsize=(10, 5.2))
    clipped = ar.clip(upper=3.0)
    ax.hist(clipped.values, bins=60, color="#319795", edgecolor="white", linewidth=0.4, alpha=0.9)
    ax.axvline(1.0, color="#1a202c", linestyle="-.", linewidth=1.3, label="Square (1.00)")
    ax.axvline(4.0 / 3.0, color="#dd6b20", linestyle="--", linewidth=1.3, label="4:3 (1.33)")
    ax.axvline(0.6, color="#c53030", linestyle=":", linewidth=1.2, label="Heuristic flags (<0.6 / >1.8)")
    ax.axvline(1.8, color="#c53030", linestyle=":", linewidth=1.2)
    ax.set_title("Aspect Ratio Distribution (width / height, clipped at 3.0 for display)")
    ax.set_xlabel("Aspect ratio (width / height)")
    ax.set_ylabel("Number of images")
    ax.legend()
    fig.tight_layout()
    _save_fig(fig, out_path)


def _plot_format_distribution(df: pd.DataFrame, out_path: Path) -> None:
    fmt_counts = df["image_format"].value_counts()
    size_kb = df["file_size_bytes"].astype(float) / 1024.0

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13, 5.2))
    bars = ax1.bar(fmt_counts.index, fmt_counts.values, color=["#2b6cb0", "#dd6b20"][: len(fmt_counts)], edgecolor="black", linewidth=0.6)
    ax1.set_title("Image Format Distribution (Classification)")
    ax1.set_ylabel("Number of images")
    for bar, val in zip(bars, fmt_counts.values):
        ax1.text(bar.get_x() + bar.get_width() / 2, val + 150, f"{val:,}\n({val / len(df) * 100:.2f}%)", ha="center", va="bottom", fontsize=9.5)
    ax1.set_ylim(0, fmt_counts.max() * 1.18)

    ax2.hist(size_kb.values, bins=55, color="#4a5568", edgecolor="white", linewidth=0.35, alpha=0.9)
    ax2.set_xscale("log")
    ax2.axvline(size_kb.median(), color="#dd6b20", linestyle="--", linewidth=1.4, label=f"Median: {size_kb.median():.1f} KB")
    ax2.set_title("File Size Distribution (KB, log x-axis)")
    ax2.set_xlabel("File size (KB)")
    ax2.set_ylabel("Number of images")
    ax2.legend()

    fig.tight_layout()
    _save_fig(fig, out_path)


def _plot_color_mode_distribution(df: pd.DataFrame, out_path: Path) -> None:
    mode_counts = df["color_mode"].value_counts()
    ct_split = pd.crosstab(df["split"], df["color_mode"]).reindex(index=["train", "val", "test"], fill_value=0)

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13, 5.2))
    bars = ax1.bar(mode_counts.index, mode_counts.values, color=["#2f855a", "#805ad5"][: len(mode_counts)], edgecolor="black", linewidth=0.6)
    ax1.set_title("Color Mode Distribution (RGB vs RGBA)")
    ax1.set_ylabel("Number of images")
    for bar, val in zip(bars, mode_counts.values):
        ax1.text(bar.get_x() + bar.get_width() / 2, val + 150, f"{val:,}\n({val / len(df) * 100:.2f}%)", ha="center", va="bottom", fontsize=9.5)
    ax1.set_ylim(0, mode_counts.max() * 1.18)

    rgba_col = ct_split["RGBA"] if "RGBA" in ct_split.columns else pd.Series(0, index=ct_split.index)
    bars2 = ax2.bar(ct_split.index, rgba_col.values, color="#805ad5", edgecolor="black", linewidth=0.6)
    ax2.set_title("RGBA Images by Split (Alpha Channel Present)")
    ax2.set_ylabel("Number of RGBA images")
    for bar, val in zip(bars2, rgba_col.values):
        ax2.text(bar.get_x() + bar.get_width() / 2, val + 4, f"{int(val):,}", ha="center", va="bottom", fontsize=9.5)
    ax2.set_ylim(0, max(int(rgba_col.max()), 1) * 1.2)

    fig.tight_layout()
    _save_fig(fig, out_path)


def _plot_brightness_distribution(
    df: pd.DataFrame,
    intensity_hist16: np.ndarray,
    out_path: Path,
) -> None:
    data_by_cls = [df.loc[df["class_label"] == c, "brightness_mean"].values for c in EXPECTED_CLASSES]
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(16, 5.8), gridspec_kw={"width_ratios": [1.35, 1.0]})

    bp = ax1.boxplot(data_by_cls, tick_labels=EXPECTED_CLASSES, patch_artist=True, showfliers=False)
    for patch, color in zip(bp["boxes"], CLASS_PALETTE):
        patch.set_facecolor(color)
        patch.set_alpha(0.75)
    ax1.axhline(45, color="#1a202c", linestyle="--", linewidth=1.0, label="Dark heuristic (<45)")
    ax1.axhline(225, color="#c53030", linestyle="--", linewidth=1.0, label="Overexposed heuristic (>225)")
    ax1.set_xticklabels(EXPECTED_CLASSES, rotation=38, ha="right", fontsize=8.5)
    ax1.set_ylabel("Mean grayscale brightness (0-255)")
    ax1.set_title("Brightness Distribution by Class (outliers hidden)")
    ax1.legend(fontsize=8.5)

    bin_centers = np.arange(16) * 16 + 8
    hist_pct = intensity_hist16 / max(intensity_hist16.sum(), 1.0) * 100.0
    ax2.bar(bin_centers, hist_pct, width=14, color="#4a5568", edgecolor="white", linewidth=0.5)
    ax2.set_title("Global Grayscale Pixel Intensity Profile (16 bins)")
    ax2.set_xlabel("Pixel intensity (0-255)")
    ax2.set_ylabel("Share of pixels (%)")

    fig.tight_layout()
    _save_fig(fig, out_path)


def _plot_contrast_distribution(df: pd.DataFrame, out_path: Path) -> None:
    contrast_by_cls = [df.loc[df["class_label"] == c, "contrast_std"].values for c in EXPECTED_CLASSES]
    entropy_by_cls = [df.loc[df["class_label"] == c, "shannon_entropy"].values for c in EXPECTED_CLASSES]

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(16, 5.8))
    bp1 = ax1.boxplot(contrast_by_cls, tick_labels=EXPECTED_CLASSES, patch_artist=True, showfliers=False)
    for patch, color in zip(bp1["boxes"], CLASS_PALETTE):
        patch.set_facecolor(color)
        patch.set_alpha(0.75)
    ax1.axhline(25, color="#c53030", linestyle="--", linewidth=1.0, label="Low-contrast heuristic (<25)")
    ax1.set_xticklabels(EXPECTED_CLASSES, rotation=38, ha="right", fontsize=8.5)
    ax1.set_ylabel("Grayscale intensity std. dev.")
    ax1.set_title("RMS Contrast by Class")
    ax1.legend(fontsize=8.5)

    bp2 = ax2.boxplot(entropy_by_cls, tick_labels=EXPECTED_CLASSES, patch_artist=True, showfliers=False)
    for patch, color in zip(bp2["boxes"], CLASS_PALETTE):
        patch.set_facecolor(color)
        patch.set_alpha(0.75)
    ax2.set_xticklabels(EXPECTED_CLASSES, rotation=38, ha="right", fontsize=8.5)
    ax2.set_ylabel("Shannon entropy (bits, 0-8)")
    ax2.set_title("Image Information Entropy by Class")

    fig.tight_layout()
    _save_fig(fig, out_path)


def _plot_sharpness_distribution(df: pd.DataFrame, out_path: Path) -> None:
    log_lap = np.log10(df["laplacian_variance"].clip(lower=1e-3))
    data_by_cls = [log_lap.loc[df["class_label"] == c].values for c in EXPECTED_CLASSES]

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(16, 5.8), gridspec_kw={"width_ratios": [1.35, 1.0]})
    bp = ax1.boxplot(data_by_cls, tick_labels=EXPECTED_CLASSES, patch_artist=True, showfliers=False)
    for patch, color in zip(bp["boxes"], CLASS_PALETTE):
        patch.set_facecolor(color)
        patch.set_alpha(0.75)
    ax1.axhline(np.log10(50.0), color="#c53030", linestyle="--", linewidth=1.2, label="Blur heuristic (LapVar < 50)")
    ax1.set_xticklabels(EXPECTED_CLASSES, rotation=38, ha="right", fontsize=8.5)
    ax1.set_ylabel("log10(Laplacian variance)")
    ax1.set_title("Sharpness (Laplacian Variance) by Class")
    ax1.legend(fontsize=8.5)

    ax2.hist(log_lap.values, bins=60, color="#3182ce", edgecolor="white", linewidth=0.35, alpha=0.9)
    ax2.axvline(np.log10(50.0), color="#c53030", linestyle="--", linewidth=1.2, label="Heuristic threshold = 50")
    ax2.axvline(log_lap.median(), color="#1a202c", linestyle="-.", linewidth=1.2, label=f"Median: {df['laplacian_variance'].median():.1f}")
    ax2.set_title("Global log10(Laplacian Variance) Distribution")
    ax2.set_xlabel("log10(Laplacian variance)")
    ax2.set_ylabel("Number of images")
    ax2.legend(fontsize=8.5)

    fig.tight_layout()
    _save_fig(fig, out_path)


def _plot_rgb_distribution(df: pd.DataFrame, out_path: Path) -> None:
    grouped = df.groupby("class_label")[["mean_r", "mean_g", "mean_b", "white_bg_border_ratio"]].mean().reindex(EXPECTED_CLASSES)
    x = np.arange(len(EXPECTED_CLASSES))
    w = 0.25

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(16, 5.8), gridspec_kw={"width_ratios": [1.3, 1.0]})
    ax1.bar(x - w, grouped["mean_r"].values, w, label="Red", color="#e53e3e")
    ax1.bar(x, grouped["mean_g"].values, w, label="Green", color="#38a169")
    ax1.bar(x + w, grouped["mean_b"].values, w, label="Blue", color="#3182ce")
    ax1.set_xticks(x)
    ax1.set_xticklabels(EXPECTED_CLASSES, rotation=38, ha="right", fontsize=8.5)
    ax1.set_ylabel("Mean channel intensity (0-255)")
    ax1.set_title("Mean RGB Channel Values by Class")
    ax1.set_ylim(0, 255)
    ax1.legend()

    wb_pct = grouped["white_bg_border_ratio"].values * 100.0
    bars = ax2.barh(EXPECTED_CLASSES[::-1], wb_pct[::-1], color="#718096", edgecolor="black", linewidth=0.5)
    ax2.set_xlabel("Mean border white-background ratio (%)")
    ax2.set_title("White-Background Border Signal by Class\n(5% frame, R,G,B > 235)")
    for bar, val in zip(bars, wb_pct[::-1]):
        ax2.text(val + 1.0, bar.get_y() + bar.get_height() / 2, f"{val:.1f}%", va="center", fontsize=8.5)
    ax2.set_xlim(0, max(float(wb_pct.max()) * 1.25, 10.0))

    fig.tight_layout()
    _save_fig(fig, out_path)


def _plot_rgba_analysis(df: pd.DataFrame, out_path: Path) -> None:
    rgba_df = df[df["color_mode"] == "RGBA"]
    fig, axes = plt.subplots(1, 3, figsize=(16.5, 5.2))

    # Panel 1: RGBA counts by class and split
    ct = pd.crosstab(rgba_df["class_label"], rgba_df["split"]).reindex(columns=["train", "val", "test"], fill_value=0)
    if not ct.empty:
        ct.plot(kind="bar", stacked=True, ax=axes[0], color=[SPLIT_COLORS[s] for s in ["train", "val", "test"]], edgecolor="white")
        for idx, total in enumerate(ct.sum(axis=1).values):
            axes[0].text(idx, total + 4, f"{int(total)}", ha="center", va="bottom", fontsize=9)
        axes[0].set_ylim(0, int(ct.sum(axis=1).max()) * 1.18)
    axes[0].set_title(f"RGBA Images by Class & Split (Total={len(rgba_df)})")
    axes[0].set_xlabel("Class")
    axes[0].set_ylabel("Count")
    axes[0].tick_params(axis="x", rotation=20)

    # Panel 2: RGBA by source dataset
    if "source_dataset" in rgba_df.columns and not rgba_df.empty:
        src_counts = rgba_df["source_dataset"].value_counts()
        short_names = [s[:28] + ("..." if len(s) > 28 else "") for s in src_counts.index]
        bars = axes[1].barh(short_names[::-1], src_counts.values[::-1], color="#805ad5", edgecolor="black", linewidth=0.5)
        for bar, val in zip(bars, src_counts.values[::-1]):
            axes[1].text(val + 3, bar.get_y() + bar.get_height() / 2, f"{int(val)}", va="center", fontsize=9)
        axes[1].set_xlim(0, src_counts.max() * 1.2)
    axes[1].set_title("RGBA Images by Upstream Source")
    axes[1].set_xlabel("Count")

    # Panel 3: Transparent pixel ratio
    if not rgba_df.empty:
        has_real_trans = int((rgba_df["alpha_min"] < 255).sum())
        opaque_rgba = len(rgba_df) - has_real_trans
        labels = ["Opaque RGBA\n(alpha_min = 255)", "Transparent RGBA\n(alpha_min < 255)"]
        vals = [opaque_rgba, has_real_trans]
        bars = axes[2].bar(labels, vals, color=["#319795", "#c53030"], edgecolor="black", linewidth=0.6)
        for bar, val in zip(bars, vals):
            axes[2].text(bar.get_x() + bar.get_width() / 2, val + 4, f"{val}", ha="center", va="bottom", fontsize=9.5)
        axes[2].set_ylim(0, max(vals) * 1.2)
    axes[2].set_title("Alpha Channel Transparency Status")
    axes[2].set_ylabel("Number of RGBA images")

    fig.tight_layout()
    _save_fig(fig, out_path)


def generate_eda_figures(
    df: pd.DataFrame,
    intensity_hist16: np.ndarray,
    figures_dir: Path,
) -> dict[str, str]:
    """Génère les 12 figures EDA obligatoires et retourne leurs chemins."""
    _setup_style()
    figures_dir.mkdir(parents=True, exist_ok=True)
    outputs = {
        "class_distribution": figures_dir / "class_distribution.png",
        "class_distribution_by_split": figures_dir / "class_distribution_by_split.png",
        "image_width_distribution": figures_dir / "image_width_distribution.png",
        "image_height_distribution": figures_dir / "image_height_distribution.png",
        "aspect_ratio_distribution": figures_dir / "aspect_ratio_distribution.png",
        "image_format_distribution": figures_dir / "image_format_distribution.png",
        "color_mode_distribution": figures_dir / "color_mode_distribution.png",
        "brightness_distribution": figures_dir / "brightness_distribution.png",
        "contrast_distribution": figures_dir / "contrast_distribution.png",
        "sharpness_distribution": figures_dir / "sharpness_distribution.png",
        "rgb_distribution": figures_dir / "rgb_distribution.png",
        "rgba_analysis": figures_dir / "rgba_analysis.png",
    }

    _plot_class_distribution(df, outputs["class_distribution"])
    _plot_class_distribution_by_split(df, outputs["class_distribution_by_split"])
    _plot_dimension_hist(
        df["width"],
        "Image Width Distribution (Classification Subset)",
        "Width (px)",
        "#2b6cb0",
        outputs["image_width_distribution"],
    )
    _plot_dimension_hist(
        df["height"],
        "Image Height Distribution (Classification Subset)",
        "Height (px)",
        "#2f855a",
        outputs["image_height_distribution"],
    )
    _plot_aspect_ratio(df, outputs["aspect_ratio_distribution"])
    _plot_format_distribution(df, outputs["image_format_distribution"])
    _plot_color_mode_distribution(df, outputs["color_mode_distribution"])
    _plot_brightness_distribution(df, intensity_hist16, outputs["brightness_distribution"])
    _plot_contrast_distribution(df, outputs["contrast_distribution"])
    _plot_sharpness_distribution(df, outputs["sharpness_distribution"])
    _plot_rgb_distribution(df, outputs["rgb_distribution"])
    _plot_rgba_analysis(df, outputs["rgba_analysis"])

    return {k: str(v) for k, v in outputs.items()}


def _sample_class_rows(
    df: pd.DataFrame,
    cls_name: str,
    rng: np.random.Generator,
    per_split_quota: dict[str, int],
) -> list[dict[str, Any]]:
    sub = df[df["class_label"] == cls_name]
    chosen: list[dict[str, Any]] = []
    for split, quota in per_split_quota.items():
        part = sub[sub["split"] == split]
        if part.empty:
            continue
        take = min(quota, len(part))
        idxs = rng.choice(part.index.to_numpy(), size=take, replace=False)
        for idx in idxs:
            chosen.append(df.loc[idx].to_dict())
    return chosen


def _load_thumbnail_rgb(image_path: Path, thumb_size: tuple[int, int] = (224, 224)) -> np.ndarray:
    with Image.open(image_path) as img:
        rgb_arr, _ = prepare_rgb_and_alpha_stats(img)
    rgb_img = Image.fromarray(rgb_arr)
    fitted = ImageOps.pad(rgb_img, thumb_size, method=Image.Resampling.BILINEAR, color=(240, 240, 240))
    return np.asarray(fitted, dtype=np.uint8)


def generate_contact_sheets(
    df: pd.DataFrame,
    raw_root: Path,
    output_dir: Path,
    seed: int = 42,
) -> dict[str, str]:
    """Crée une vue d'ensemble 9x6 et 9 planches-contacts individuelles (3x4 par classe)."""
    _setup_style()
    output_dir.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(seed)
    outputs: dict[str, str] = {}

    # 1) Planche récapitulative 9 classes x 6 échantillons (4 train, 1 val, 1 test)
    fig, axes = plt.subplots(len(EXPECTED_CLASSES), 6, figsize=(14.5, 20.5))
    for row_idx, cls_name in enumerate(EXPECTED_CLASSES):
        samples = _sample_class_rows(df, cls_name, rng, {"train": 4, "val": 1, "test": 1})
        for col_idx in range(6):
            ax = axes[row_idx, col_idx]
            ax.set_xticks([])
            ax.set_yticks([])
            if col_idx < len(samples):
                rec = samples[col_idx]
                thumb = _load_thumbnail_rgb(raw_root / rec["relative_path"], (192, 192))
                ax.imshow(thumb)
                ax.set_title(
                    f"{rec['split']} | {rec['width']}x{rec['height']} {rec['color_mode']}",
                    fontsize=7.5,
                    pad=2,
                )
            if col_idx == 0:
                ax.set_ylabel(cls_name, fontsize=9.5, fontweight="bold", rotation=0, labelpad=78, va="center")

    fig.suptitle(
        "UMA Olive Leaf Classification — Representative Contact Sheet (9 Classes, seed=42)\n"
        "RGBA images composited over white strictly in memory for display",
        fontsize=13,
        fontweight="bold",
        y=0.995,
    )
    fig.tight_layout(rect=[0.07, 0.0, 1.0, 0.98])
    overview_path = output_dir / "overview_9classes_grid.png"
    _save_fig(fig, overview_path)
    outputs["overview_9classes_grid"] = str(overview_path)

    # 2) Planches individuelles par classe (3x4 = 12 échantillons : 8 train, 2 val, 2 test)
    for cls_name in EXPECTED_CLASSES:
        samples = _sample_class_rows(df, cls_name, rng, {"train": 8, "val": 2, "test": 2})
        fig_c, axes_c = plt.subplots(3, 4, figsize=(13.5, 10.2))
        for idx, ax in enumerate(axes_c.ravel()):
            ax.set_xticks([])
            ax.set_yticks([])
            if idx < len(samples):
                rec = samples[idx]
                thumb = _load_thumbnail_rgb(raw_root / rec["relative_path"], (256, 256))
                ax.imshow(thumb)
                ax.set_title(
                    f"{rec['split']} | {rec['width']}x{rec['height']} | {rec['image_format']} {rec['color_mode']}",
                    fontsize=8.5,
                )
        fig_c.suptitle(
            f"Contact Sheet — Class: {cls_name} (12 sampled images across train/val/test, seed={seed})",
            fontsize=13,
            fontweight="bold",
        )
        fig_c.tight_layout(rect=[0.0, 0.0, 1.0, 0.955])
        cls_path = output_dir / f"contact_sheet_{cls_name}.png"
        _save_fig(fig_c, cls_path)
        outputs[f"contact_sheet_{cls_name}"] = str(cls_path)

    return outputs
