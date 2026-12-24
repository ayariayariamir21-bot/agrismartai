# Data Curation Report — AgriSmart AI (Phase 4, Part A)

**Project:** AgriSmart AI — Olive Leaf Disease Detection  
**Dataset audited:** `data/raw/uma_olive_leaf/EnfermedadesHoja_v1.0/dataset/` (`12,157` classification images, `9` classes; `641` detection images excluded).  
**Derived dataset state:** `data/processed/olive_leaf_v1/` — **`PENDING_MANUAL_REVIEW` (`finalized: false`)**. No original images were deleted or modified, no labels were invented (`RECLASSIFY = 0`), and no images were moved between splits.

> **Epistemic distinction:** Findings are labeled **[Confirmed / Measured]** (directly computed or visually verified on review sheets) or **[Hypothesis / Requires Expert Review]**.

---

## 1. Investigation of Suspicious Near-Duplicates (3,466 Pairs)

Starting from `reports/eda/near_duplicates_candidates.csv` (`3,466` pairs, `4,601` unique images), every pair was re-evaluated using decoded RGB pixel metrics (`128x128` MAE, RMSE, RGB Pearson correlation) and Sobel gradient correlation (`configs/curation.yaml`).

### Breakdown by Pair Category **[Confirmed / Measured]**

| Pair category | All pairs | Cross-split pairs | Cross-class pairs |
|---|---:|---:|---:|
| `exact_duplicate` (decoded RGB pixel-identical) | 0 | 0 | 0 |
| `confirmed_resized_or_reencoded_duplicate` (`MAE<=3.5, rgb_corr>=0.995, grad_corr>=0.980`) | **1,806** | **594** | **5** |
| `confirmed_transformed_duplicate` (`rgb_corr>=0.985, grad_corr>=0.950`) | **456** | **161** | **436** |
| `visually_similar_needs_review` (`rgb_corr>=0.800` or `grad_corr>=0.700`) | **892** | **280** | **394** |
| `false_positive_similarity` (`rgb_corr<0.800` and `grad_corr<0.700`) | **312** | **105** | **172** |
| **Total** | **3,466** | **1,140** | **1,007** |

### Connected Duplicate Clusters (Union-Find on Confirmed Pairs) **[Confirmed / Measured]**

- **Total confirmed clusters:** **`1,831`**
- **Mono-class cross-split leakage clusters:** **`522`** (confirmed identical/re-encoded/transformed photographs of the **same class** appearing across different splits).
- **Cross-class conflict clusters:** **`268`** (confirmed identical/transformed photographs assigned **conflicting labels** across sources; retained for manual review — not auto-excluded).
- **Residual confirmed mono-class cross-split leakage after canonical selection:** **`0`**.

### Visual Review Evidence

- Confirmed cross-split leakage: [cross_split_confirmed_duplicates.png](near_duplicate_review/cross_split_confirmed_duplicates.png) — visually identical photographs (e.g., `MAE = 0.0` to `0.31`, `corr = 0.9998–1.0`) appearing in both `test`/`val` and `train`.
- Cross-class conflicts (`cochinilla_tizne` vs `sano`): [cross_class_cochinilla_vs_sano.png](near_duplicate_review/cross_class_cochinilla_vs_sano.png) — identical rotated leaf photos (same specks and black corners, `MAE = 1.49–5.70`, `corr = 0.9994–0.9999`) labeled `cochinilla_tizne` in one source and `sano` in another, including `test` vs `train` pairs.
- Cross-class conflicts (`repilo` vs `sano`): [cross_class_repilo_vs_sano.png](near_duplicate_review/cross_class_repilo_vs_sano.png).
- Other cross-class conflicts: [cross_class_other_conflicts.png](near_duplicate_review/cross_class_other_conflicts.png).
- Transformed duplicates vs pHash false positives: [transformed_vs_false_positives.png](near_duplicate_review/transformed_vs_false_positives.png) — top 5 show true brightness/exposure-shifted copies (`corr >= 0.9996`), bottom 5 show visually similar but distinct leaves or slight framing shifts (`corr = 0.71–0.74`), confirming why pHash alone must **never** trigger automatic deletion.

Detailed CSVs: [near_duplicates_detailed.csv](near_duplicate_review/near_duplicates_detailed.csv) and [duplicate_clusters.csv](near_duplicate_review/duplicate_clusters.csv).

---

## 2. Investigation of Suspicious Labels

Manifest: [label_review_candidates.csv](label_review/label_review_candidates.csv) (**`1,560` candidates**, all `PENDING_HUMAN_REVIEW` / `NEEDS_MANUAL_REVIEW`, `0` invented relabels).

| Class | Candidates | Confidence breakdown / Visual observation |
|---|---:|---|
| `sano` | 574 | Cross-class duplicate/similarity conflicts (mainly vs `cochinilla_tizne` and `repilo`). |
| `cochinilla_tizne` | 329 | Cross-class conflicts with `sano` (see [suspicious_cochinilla_sano_conflicts.png](label_review/suspicious_cochinilla_sano_conflicts.png)). |
| `tuberculosis` | 252 | **[Confirmed visually]** Sampled images show outdoor **branches/twigs/bark knots** (not isolated leaves), **including a watermarked Shutterstock image (`6aabad027f8154b22e71549a.jpg`)** and rotated duplicates of the same branch. See [suspicious_tuberculosis_samples.png](label_review/suspicious_tuberculosis_samples.png). |
| `antracnosis` | 248 | **[Confirmed visually]** All 16 sampled images depict **olive fruits** (not leaves), including cut-open fruits with **larvae**, an **insect resembling an olive fruit fly**, and a **text-overlaid French slide (`Anthracnose / Facteurs favorables / Un excès de fumure azotée.`)**. See [suspicious_antracnosis_samples.png](label_review/suspicious_antracnosis_samples.png). |
| `repilo` | 81 | Cross-class conflicts with `sano` / others (see [suspicious_repilo_sano_conflicts.png](label_review/suspicious_repilo_sano_conflicts.png)). |
| `aculus_olearius` | 47 | Cross-class conflicts. |
| `fumagina` | 17 | Cross-class conflicts. |
| `deficiencia_nutricional` | 12 | Cross-class conflicts. |

- Visual assessment confidence counts: **`HIGH`: `1,210`**, **`MEDIUM`: `350`**.
- **[Hypothesis / Requires Expert Review]:** `antracnosis` and `tuberculosis` require an agronomic scope decision (leaf-only vs multi-organ olive classifier) and manual cleanup of non-photographic slides, watermarked stock photos, and insect-damaged fruit images.

---

## 3. Resolution, RGBA, Background & Padding Shortcuts **[Confirmed / Measured]**

1. **Exact `224x224` resolution shortcut (`739` images):** `100%` of `deficiencia_nutricional` (`253`), `virosis` (`249`), and `fumagina` (`237`) — `0` images from any other class — all sourced from `Clean Unified Dataset` with blue-tinted studio backgrounds.
2. **Panoramic `RGBA` PNG shortcut (`321` images):** Exclusively `1920x540` (`220`) and `1912x536` (`101`) (~`3.56:1` aspect ratio), **`313` `sano` / `8` `repilo`**. **All `321 / 321` RGBA images have non-white hidden RGB pixels beneath `alpha == 0`**, empirically proving blind `.convert("RGB")` would inject corrupted background pixels.
3. **Baked-in black rotation padding corners (`1,865` images, `15.34%`):**
   - By source: `Clean Unified Dataset`: `1,422`, `Roboflow`: `443`, `Olive Leaf Image Dataset`: **`0`**, `Edincik`: **`0`**.
   - By class: `repilo`: `566`, `aculus_olearius`: `442`, `cochinilla_tizne`: `402`, `sano`: `349`, `antracnosis`: `55`, `tuberculosis`: `51`, `deficiencia_nutricional`: **`0`**, `fumagina`: **`0`**, `virosis`: **`0`**.
   - **[Hypothesis / Risk]:** Black padding corners and `224x224` resolution/background tint allow CNNs to distinguish source domains rather than foliar pathology.

---

## 4. Curation Decisions & Provisional Derived Dataset

Full audit log: [curation_decisions.csv](curation_decisions.csv) (`12,157` rows).

| Decision | Count | Share (%) | Policy applied |
|---|---:|---:|---|
| `KEEP` | **8,881** | 73.05% | No confirmed duplicate or label conflict detected. |
| `NEEDS_MANUAL_REVIEW` | **1,681** | 13.83% | **Retained in provisional manifest** — cross-class conflicts, ambiguous cross-split pairs, `antracnosis`, `tuberculosis`, extreme dark outliers. |
| `EXCLUDE` | **1,595** | 13.12% | Redundant copies **strictly inside confirmed mono-class duplicate clusters** (canonical kept by priority `test > val > train`, then highest resolution; zero split moves). |
| `RECLASSIFY` | **0** | 0.00% | No automatic relabeling performed. |
| **Total** | **12,157** | **100.00%** | |

### Provisional Manifest State (`data/processed/olive_leaf_v1/`)

- `finalized`: **`false`** | `status`: **`PENDING_MANUAL_REVIEW`** (no images copied or preprocessed onto disk yet).
- **Retained (`dataset_manifest.csv`):** **`10,562`** (`train`: `8,303`, `val`: `1,116`, `test`: `1,143`)
- **Excluded (`exclusions_manifest.csv`):** **`1,595`** (`train`: `1,506`, `val`: `62`, `test`: `27` — `repilo`: `807`, `sano`: `606`, `aculus_olearius`: `176`, `tuberculosis`: `6`)
- **Pending manual review (`pending_manual_review.csv`):** **`1,681`**

---

## 5. Remaining Manual Review Requirements

Before finalizing `data/processed/olive_leaf_v1/` and training EfficientNet-B0:
1. Resolve the **`268` cross-class conflict clusters** (especially `cochinilla_tizne <-> sano` and `repilo <-> sano`).
2. Review the **`280` ambiguous cross-split `visually_similar` pairs** to decide whether any additional copies should be excluded or grouped.
3. Make an agronomic scope decision on **`antracnosis` (`248`)** and **`tuberculosis` (`252`)**, removing non-photographic slides (French text overlay) and watermarked images (`shutterstock`).
4. Confirm copyright/licensing clearance (per Phase 2 `license_review.md`) regarding `Edincik` (`Unknown` license) and the newly spotted Shutterstock-watermarked `tuberculosis` image.
