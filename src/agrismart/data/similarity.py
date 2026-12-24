"""Détection efficace de quasi-doublons par hachage perceptuel (pHash/dHash + MIH)."""

from __future__ import annotations

from collections import defaultdict
from typing import Any

import numpy as np
from PIL import Image
from scipy.fft import dctn

# 7 tranches disjointes totalisant 64 bits : (9, 9, 9, 9, 9, 9, 10).
# Par le principe des tiroirs, toute paire avec distance de Hamming <= 6
# partage exactement au moins une tranche (rappel 100 % pour d <= 6).
_MIH_SLICES: tuple[tuple[int, int], ...] = (
    (0, (1 << 9) - 1),
    (9, (1 << 9) - 1),
    (18, (1 << 9) - 1),
    (27, (1 << 9) - 1),
    (36, (1 << 9) - 1),
    (45, (1 << 9) - 1),
    (54, (1 << 10) - 1),
)


def _bits_to_uint64(bits: np.ndarray) -> int:
    val = 0
    for bit in bits.ravel().tolist():
        val = (val << 1) | (1 if bit else 0)
    return int(val)


def compute_phash_uint64(pil_img: Image.Image) -> int:
    """Calcule un pHash 64 bits basé sur la DCT-II 2D du bloc basse fréquence 8x8."""
    gray = pil_img.convert("L").resize((32, 32), Image.Resampling.BILINEAR)
    arr = np.asarray(gray, dtype=np.float64)
    dct_coeffs = dctn(arr, type=2, norm="ortho")
    low_freq = dct_coeffs[:8, :8]
    # Exclure le coefficient DC [0,0] du calcul de la médiane.
    ac_vals = low_freq.ravel()[1:]
    median_val = float(np.median(ac_vals))
    bits = low_freq > median_val
    return _bits_to_uint64(bits)


def compute_dhash_uint64(pil_img: Image.Image) -> int:
    """Calcule un dHash 64 bits à partir des gradients horizontaux sur image 9x8."""
    gray = pil_img.convert("L").resize((9, 8), Image.Resampling.BILINEAR)
    arr = np.asarray(gray, dtype=np.int16)
    diff = arr[:, 1:] > arr[:, :-1]
    return _bits_to_uint64(diff)


def hamming_distance_uint64(h1: int, h2: int) -> int:
    """Retourne la distance de Hamming exacte entre deux entiers 64 bits."""
    return (int(h1) ^ int(h2)).bit_count()


def find_near_duplicates_mih(
    records: list[dict[str, Any]],
    max_phash_distance: int = 4,
    max_dhash_distance_for_loose: int = 10,
) -> dict[str, Any]:
    """Identifie les paires perceptuellement similaires via Multi-Index Hashing (MIH).

    Règle de filtrage conservatrice :
    - pHash d <= 2 : retenu directement.
    - 3 <= pHash d <= max_phash_distance : retenu si dHash d <= max_dhash_distance_for_loose.
    """
    if max_phash_distance > 6:
        raise ValueError("L'index MIH à 7 tranches garantit un rappel exact jusqu'à d <= 6.")

    buckets: list[dict[int, list[int]]] = [defaultdict(list) for _ in _MIH_SLICES]
    for idx, rec in enumerate(records):
        ph = int(rec["phash_uint64"])
        for slice_idx, (shift, mask) in enumerate(_MIH_SLICES):
            key = (ph >> shift) & mask
            buckets[slice_idx][key].append(idx)

    # Comptages bruts (pHash seul) aux seuils d==0, d<=2, d<=4 pour transparence scientifique.
    raw_counts = {
        "d0": {"pairs": 0, "cross_class": 0, "cross_split": 0},
        "d_le_2": {"pairs": 0, "cross_class": 0, "cross_split": 0},
        "d_le_4": {"pairs": 0, "cross_class": 0, "cross_split": 0},
    }

    flagged_pairs: list[dict[str, Any]] = []
    seen_pairs: set[tuple[int, int]] = set()
    compared_candidate_pairs = 0
    unique_images_flagged: set[str] = set()
    cross_class_flagged = 0
    cross_split_flagged = 0
    same_class_same_split_flagged = 0

    for idx_a, rec_a in enumerate(records):
        ph_a = int(rec_a["phash_uint64"])
        dh_a = int(rec_a["dhash_uint64"])
        candidate_indices: set[int] = set()
        for slice_idx, (shift, mask) in enumerate(_MIH_SLICES):
            key = (ph_a >> shift) & mask
            for idx_b in buckets[slice_idx][key]:
                if idx_b > idx_a:
                    candidate_indices.add(idx_b)

        for idx_b in candidate_indices:
            pair_key = (idx_a, idx_b)
            if pair_key in seen_pairs:
                continue
            seen_pairs.add(pair_key)
            compared_candidate_pairs += 1

            rec_b = records[idx_b]
            ph_dist = hamming_distance_uint64(ph_a, int(rec_b["phash_uint64"]))
            if ph_dist > max_phash_distance:
                continue

            is_cross_class = rec_a["class_label"] != rec_b["class_label"]
            is_cross_split = rec_a["split"] != rec_b["split"]

            if ph_dist == 0:
                raw_counts["d0"]["pairs"] += 1
                raw_counts["d0"]["cross_class"] += int(is_cross_class)
                raw_counts["d0"]["cross_split"] += int(is_cross_split)
            if ph_dist <= 2:
                raw_counts["d_le_2"]["pairs"] += 1
                raw_counts["d_le_2"]["cross_class"] += int(is_cross_class)
                raw_counts["d_le_2"]["cross_split"] += int(is_cross_split)
            if ph_dist <= 4:
                raw_counts["d_le_4"]["pairs"] += 1
                raw_counts["d_le_4"]["cross_class"] += int(is_cross_class)
                raw_counts["d_le_4"]["cross_split"] += int(is_cross_split)

            dh_dist = hamming_distance_uint64(dh_a, int(rec_b["dhash_uint64"]))
            keep = (ph_dist <= 2) or (dh_dist <= max_dhash_distance_for_loose)
            if not keep:
                continue

            if is_cross_class:
                cross_class_flagged += 1
            if is_cross_split:
                cross_split_flagged += 1
            if not is_cross_class and not is_cross_split:
                same_class_same_split_flagged += 1

            unique_images_flagged.add(rec_a["relative_path"])
            unique_images_flagged.add(rec_b["relative_path"])

            similarity_score = round(1.0 - (ph_dist / 64.0), 4)
            class_tag = "cross_class" if is_cross_class else "same_class"
            split_tag = "cross_split" if is_cross_split else "same_split"
            reason = f"phash_d={ph_dist};dhash_d={dh_dist};{class_tag};{split_tag}"

            flagged_pairs.append(
                {
                    "image_path_a": rec_a["relative_path"],
                    "image_path_b": rec_b["relative_path"],
                    "class_a": rec_a["class_label"],
                    "class_b": rec_b["class_label"],
                    "split_a": rec_a["split"],
                    "split_b": rec_b["split"],
                    "similarity_score": similarity_score,
                    "reason_for_flagging": reason,
                    "_phash_d": ph_dist,
                    "_dhash_d": dh_dist,
                }
            )

    flagged_pairs.sort(
        key=lambda r: (
            r["_phash_d"],
            r["_dhash_d"],
            r["image_path_a"],
            r["image_path_b"],
        )
    )
    for row in flagged_pairs:
        row.pop("_phash_d", None)
        row.pop("_dhash_d", None)

    return {
        "method": "pHash_64bit_DCT + dHash_64bit + MultiIndexHashing_7slices",
        "max_phash_distance": max_phash_distance,
        "max_dhash_distance_for_loose": max_dhash_distance_for_loose,
        "total_images_indexed": len(records),
        "mih_candidate_pairs_compared": compared_candidate_pairs,
        "brute_force_pairs_avoided": max(
            0, (len(records) * (len(records) - 1)) // 2 - compared_candidate_pairs
        ),
        "raw_phash_counts": raw_counts,
        "flagged_pairs_count": len(flagged_pairs),
        "unique_images_flagged_count": len(unique_images_flagged),
        "cross_class_flagged_pairs": cross_class_flagged,
        "cross_split_flagged_pairs": cross_split_flagged,
        "same_class_same_split_flagged_pairs": same_class_same_split_flagged,
        "pairs": flagged_pairs,
    }
