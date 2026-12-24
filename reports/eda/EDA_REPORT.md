# Exploratory Data Analysis (EDA) Report — UMA Olive Leaf Dataset (`EnfermedadesHoja_v1.0`)

**Project:** AgriSmart AI — Olive Leaf Disease Detection (Phase 3)  
**Scope:** Classification subset **only** (`dataset/{train,val,test}/<class>/`, **12,157 images**, **9 classes**). The 641 COCO object-detection images (`detection/`) are strictly excluded and never mixed with classification data.  
**Random seed (contact sheets):** `42`  
**Original files modified:** None (all alpha compositing / RGB conversions performed strictly in memory).

> **Epistemic distinction:** Every section clearly separates **Measured Results** (computed directly from the 12,157 files and internal metadata) from **Hypotheses / Risks** (engineering interpretations requiring agronomic or modeling validation in later phases). No image label is claimed to be medically or agronomically verified.

---

## 1. Executive Summary

- **Dataset integrity [Measured]:** All **12,157** classification images across 9 classes decode cleanly with zero corrupted files and zero exact SHA256 duplicates.
- **Split homogeneity [Measured]:** The existing `train`/`val`/`test` split (`9,809` / `1,178` / `1,170` = `80.69%` / `9.69%` / `9.62%`) is statistically homogeneous across classes (`chi2 = 8.9987`, `dof = 16`, `p = 0.9135`).
- **Severe class imbalance [Measured]:** Max/min ratio is **`16.49:1`** (`sano`: `3,908` vs `fumagina`: `237`). Five minority classes have only `237–253` images each (`19–30` in `val`/`test`).
- **Critical shortcut & leakage risks discovered [Measured]:**
  1. **Exact `224x224` resolution shortcut:** All **739** images at `224x224` belong **100%** to the three minority classes (`deficiencia_nutricional`: 253/253, `virosis`: 249/249, `fumagina`: 237/237) and come **100%** from `Olive Leaf Disease — Clean Unified Dataset`.
  2. **Exact `RGBA` panoramic shortcut:** All **321** PNG `RGBA` images have extreme panoramic dimensions (`1920x540`: 220; `1912x536`: 101; aspect ratio ≈ `3.56:1`), actual alpha transparency (`alpha_min < 255`), and belong exclusively to `sano` (`313`) and `repilo` (`8`).
  3. **Substantial perceptual near-duplicates & cross-split leakage candidates:** Multi-Index Hashing (pHash/dHash) flagged **`3,466` candidate pairs** involving **`4,601` unique images**, including **`1,140` cross-split pairs** (`train<->val`: 549, `train<->test`: 521, `val<->test`: 70) and **`1,007` cross-class pairs** (`cochinilla_tizne<->sano`: 618, `repilo<->sano`: 168). At `pHash d = 0` alone, there are `1,858` pairs (`600` cross-split, `253` cross-class).
  4. **Out-of-domain visual content in `antracnosis` and `tuberculosis`:** Visual inspection of contact sheets shows `antracnosis` samples are predominantly olive **fruits** (including sliced fruits with larvae, insects resembling flies, and a multi-panel labeled figure A/B/C/D), while `tuberculosis` samples depict outdoor branches/twigs/bark/knots rather than isolated leaves.

---

## 2. Dataset Description

- **Location:** `data/raw/uma_olive_leaf/EnfermedadesHoja_v1.0/dataset/`
- **Total classification images [Measured]:** `12,157` (`538,693,566` bytes on disk)
- **Classes (9):** `sano`, `repilo`, `aculus_olearius`, `cochinilla_tizne`, `deficiencia_nutricional`, `tuberculosis`, `virosis`, `antracnosis`, `fumagina`
- **Excluded detection subset:** `detection/{train,val,test}/images/` (`641` images with COCO JSON bounding boxes across 5 categories including `psila`).
- **Source attribution [Measured via `annotations/labels.csv`, 1-to-1 filename match]:**
  - `Olive Leaf Disease — Clean Unified Dataset`: `6,541` (`53.80%`)
  - `Olive's Leaf Diseases (Roboflow)`: `4,552` (`37.44%`)
  - `Olive Leaf Image Dataset`: `947` (`7.79%`)
  - `Olive Leaf Disease (Edincik)`: `117` (`0.96%`)

---

## 3. Class Distribution

### Measured Results

| Class | Total | Share (%) | Published | Train | Val | Test | Train / Val / Test (%) |
|---|---:|---:|---:|---:|---:|---:|---|
| `sano` | 3,908 | 32.15% | 3,908 | 3,196 | 357 | 355 | 81.78 / 9.14 / 9.08 |
| `repilo` | 3,466 | 28.51% | 3,466 | 2,775 | 344 | 347 | 80.06 / 9.92 / 10.01 |
| `aculus_olearius` | 2,093 | 17.22% | 2,093 | 1,675 | 211 | 207 | 80.03 / 10.08 / 9.89 |
| `cochinilla_tizne` | 1,451 | 11.94% | 1,451 | 1,161 | 144 | 146 | 80.01 / 9.92 / 10.06 |
| `deficiencia_nutricional` | 253 | 2.08% | 253 | 201 | 27 | 25 | 79.45 / 10.67 / 9.88 |
| `tuberculosis` | 252 | 2.07% | 252 | 207 | 20 | 25 | 82.14 / 7.94 / 9.92 |
| `virosis` | 249 | 2.05% | 249 | 203 | 24 | 22 | 81.53 / 9.64 / 8.84 |
| `antracnosis` | 248 | 2.04% | 248 | 194 | 30 | 24 | 78.23 / 12.10 / 9.68 |
| `fumagina` | 237 | 1.95% | 237 | 197 | 21 | 19 | 83.12 / 8.86 / 8.02 |
| **Total** | **12,157** | **100.00%** | **12,157** | **9,809** | **1,178** | **1,170** | **80.69 / 9.69 / 9.62** |

- Majority class: **`sano`** (`3,908`, `32.15%`).
- Minority class: **`fumagina`** (`237`, `1.95%`).
- Imbalance ratio (max / min): **`16.49:1`**.
- The top 4 classes represent **`89.81%`** (`10,918`) of the classification dataset.

![Class Distribution](figures/class_distribution.png)

---

## 4. Train / Validation / Test Analysis

- **Measured Results:**
  - `train`: `9,809` (`80.69%`), `val`: `1,178` (`9.69%`), `test`: `1,170` (`9.62%`).
  - Chi-square homogeneity test across classes and splits: **`chi2 = 8.9987`**, `dof = 16`, **`p = 0.9135`** -> **statistically homogeneous** (`p >= 0.05`).
- **Hypotheses / Risks:** Although the marginal class proportions are stratified across splits, statistical homogeneity does **not** rule out perceptual leakage or source overlap across splits (see Sections 11 and 12). In addition, validation and test counts for minority classes are small (`19–30` images each), meaning a single misclassified image shifts class recall by `3.3%–5.3%`.

![Class Distribution by Split](figures/class_distribution_by_split.png)

---

## 5. Image Dimensions & Aspect Ratio Analysis

- **Measured Results (all 12,157 classification images):**
  - **Width (px):** min `224`, max `1,920`, mean `687.78`, median `640.0`, std `240.05`
  - **Height (px):** min `224`, max `640`, mean `602.20`, median `640.0`, std `98.77`
  - **Aspect ratio (W/H):** min `1.0000`, max `3.5672`, mean `1.1495`, median `1.0000`
  - **Exact resolution distribution (sums to 12,157):**
    - `640x640`: **`8,108`** (`66.69%`)
    - `800x600`: **`2,989`** (`24.59%`)
    - `224x224`: **`739`** (`6.08%`) — **100% of `deficiencia_nutricional`, `virosis`, and `fumagina`; 0 from any other class.**
    - `1920x540`: **`220`** (`1.81%`) — RGBA PNG only
    - `1912x536`: **`101`** (`0.83%`) — RGBA PNG only
- **Hypotheses / Risks:** Direct resizing of panoramic `1920x540` / `1912x536` (`3.56:1`) leaves into `224x224` (`1:1`) will heavily distort leaf geometry unless padding/letterboxing is used. More critically, upscaling `224x224` images vs downscaling `640x640`/`800x600` images introduces compression/interpolation cues strongly correlated with the three minority classes.

| Width Distribution | Height Distribution | Aspect Ratio |
|---|---|---|
| ![Width](figures/image_width_distribution.png) | ![Height](figures/image_height_distribution.png) | ![Aspect Ratio](figures/aspect_ratio_distribution.png) |

---

## 6. Image Formats & File Sizes

- **Measured Results:**
  - `JPEG` (`.jpg`): **`11,836`** (`97.36%`)
  - `PNG` (`.png`): **`321`** (`2.64%`)
  - File size (bytes): min `2,668`, max `1,025,742`, mean `44,311.39`, median `24,443.0`, total `538,693,566` (~`513.74 MiB`).
  - Zero extension/format mismatches (verified in Phase 2 and preserved).

![Image Format Distribution](figures/image_format_distribution.png)

---

## 7. RGB / RGBA Analysis

- **Measured Results:**
  - `RGB`: **`11,836`** (`97.36%`) — all JPEG files
  - `RGBA`: **`321`** (`2.64%`) — all PNG files; **100% contain actual alpha transparency (`alpha_min < 255`)**
  - **RGBA by class:** `sano`: **`313`** (`97.51%` of RGBA; `8.01%` of `sano`), `repilo`: **`8`** (`2.49%` of RGBA; `0.23%` of `repilo`), all other 7 classes: **`0`**.
  - **RGBA by split:** `train`: `296`, `val`: `16`, `test`: `9`.
  - **RGBA by upstream source:**
    - `Olive Leaf Disease (Edincik)`: `117` (all `sano`)
    - `Olive Leaf Disease — Clean Unified Dataset`: `204` (`196` `sano`, `8` `repilo`)
  - **RGBA resolution & border white-ratio:** Exclusively `1920x540` (`220`) and `1912x536` (`101`); after in-memory compositing over white, mean `white_bg_border_ratio` is **`0.975`** (vs `0.168` for RGB images).
- **Hypotheses / Risks:** Standard PyTorch `Image.open(...).convert("RGB")` drops the alpha channel unpredictably (often exposing black or arbitrary hidden RGB pixels underneath transparent regions). Alpha must be explicitly composited onto a neutral background during preprocessing in Phase 4, and the strong correlation between RGBA/panoramic framing and `sano` must be tracked as a slice bias.

| Color Mode Distribution | RGBA Deep-Dive |
|---|---|
| ![Color Mode](figures/color_mode_distribution.png) | ![RGBA Analysis](figures/rgba_analysis.png) |

---

## 8. Image Quality Analysis (Heuristics)

> **Important:** These indicators are computational heuristics, not definitive agronomic or perceptual quality judgments. No images were deleted or altered.

- **Measured Global Distributions (`N = 12,157`):**
  - `brightness_mean` (0–255): min `12.99`, p1 `106.74`, median `185.35`, mean `185.66`, p99 `234.59`, max `246.34`
  - `contrast_std`: min `12.46`, p1 `17.23`, median `49.23`, mean `52.05`, p99 `96.32`, max `109.73`
  - `laplacian_variance`: min `3.14`, p1 `6.55`, median `103.31`, mean `213.33`, p99 `1,197.47`, max `7,713.63`
  - `tenengrad_sharpness`: min `80.33`, p1 `192.64`, median `1,596.62`, mean `2,552.96`, max `69,440.01`
  - `shannon_entropy` (bits): min `0.89`, p1 `1.95`, median `6.12`, mean `5.84`, max `7.97`
- **Heuristic Outlier Flags:**
  - Very dark (`brightness_mean < 45`): **`4`** (`0.033%`: `antracnosis`: 3, `tuberculosis`: 1)
  - Overexposed (`brightness_mean > 225`): **`579`** (`4.763%`: `sano`: 222, `cochinilla_tizne`: 76, `deficiencia_nutricional`: 73, `virosis`: 68, `repilo`: 63, `aculus_olearius`: 44, `fumagina`: 32, `antracnosis`: 1)
  - Potentially blurry (`laplacian_variance < 50`): **`4,081`** (`33.569%`: `repilo`: 1,922, `sano`: 1,428, `aculus_olearius`: 596, `cochinilla_tizne`: 119, `antracnosis`: 12, `tuberculosis`: 4)
  - Low contrast (`contrast_std < 25`): **`761`** (`6.260%`: `repilo`: 375, `sano`: 326, `aculus_olearius`: 48, `virosis`: 10, `deficiencia_nutricional`: 2)
  - Extreme aspect ratio (`< 0.6` or `> 1.8`): **`321`** (`2.640%`: `sano`: 313, `repilo`: 8 — exactly the 321 RGBA panoramic PNGs)
- **Technical Observation:** Many white-background leaf images trigger `laplacian_variance < 50` simply because large uniform studio backgrounds contribute near-zero second derivatives, **not** necessarily because the leaf itself is out of focus. Conversely, `tuberculosis` (`mean = 751.54`) and `antracnosis` (`mean = 489.73`) have much higher Laplacian variance and entropy (`7.47` and `7.07` bits) because they depict textured outdoor branches, bark, fruits, and foliage clutter.

| Brightness | Contrast & Entropy | Sharpness (Laplacian) |
|---|---|---|
| ![Brightness](figures/brightness_distribution.png) | ![Contrast](figures/contrast_distribution.png) | ![Sharpness](figures/sharpness_distribution.png) |

---

## 9. Color Analysis

- **Measured Mean RGB & Border White-Background Signal by Class:**
  - `tuberculosis`: darkest (`mean_r=129.9`, `mean_g=126.8`, `mean_b=106.5`, `white_bg_border_ratio=4.6%`) — outdoor bark/branch scenes.
  - `antracnosis`: second darkest (`mean_r=145.6`, `mean_g=145.2`, `mean_b=111.7`, `white_bg_border_ratio=13.4%`) — green fruits and field backgrounds.
  - `deficiencia_nutricional` (`R=206.6, G=212.1, B=223.6`), `virosis` (`R=214.7, G=217.8, B=222.5`), `fumagina` (`R=199.6, G=206.7, B=220.5`): notably **blue-shifted** (`B > G > R`) high-brightness studio backgrounds (`brightness_mean: 206.2–217.4`), matching their exclusive `224x224` origin.
  - `white_bg_border_ratio >= 0.80`: **`370`** images in `sano` (`9.47%` of `sano`, driven heavily by the 313 RGBA PNGs), vs `0–21` in every other class.
- **By Upstream Source [Measured]:**
  - `Olive Leaf Disease (Edincik)` (`n=117`): `white_bg_border_ratio = 0.976` (all RGBA white-composited panoramas)
  - `Clean Unified Dataset` (`n=6,541`): `white_bg_border_ratio = 0.221`
  - `Olive's Leaf Diseases (Roboflow)` (`n=4,552`): `white_bg_border_ratio = 0.157`
  - `Olive Leaf Image Dataset` (`n=947`): `white_bg_border_ratio = 0.024`
- **Hypotheses / Risks:** Differences in RGB channel means strongly reflect **acquisition background, illumination cast, and upstream source** rather than biological disease color alone. A CNN trained without color/background regularization could exploit background tint (e.g., bluish studio backdrop for `deficiencia_nutricional`/`virosis`/`fumagina`) as a shortcut.

![RGB Distribution](figures/rgb_distribution.png)

---

## 10. Contact Sheet References & Visual Observations

Representative contact sheets (fixed `seed = 42`, RGB converted in memory) are saved in `reports/eda/figures/contact_sheets/`:

- Overview grid (9 classes x 6 samples): [overview_9classes_grid.png](figures/contact_sheets/overview_9classes_grid.png)
- Individual class sheets (12 samples each, `8 train / 2 val / 2 test`):
  - [sano](figures/contact_sheets/contact_sheet_sano.png)
  - [repilo](figures/contact_sheets/contact_sheet_repilo.png)
  - [aculus_olearius](figures/contact_sheets/contact_sheet_aculus_olearius.png)
  - [cochinilla_tizne](figures/contact_sheets/contact_sheet_cochinilla_tizne.png)
  - [deficiencia_nutricional](figures/contact_sheets/contact_sheet_deficiencia_nutricional.png)
  - [tuberculosis](figures/contact_sheets/contact_sheet_tuberculosis.png)
  - [virosis](figures/contact_sheets/contact_sheet_virosis.png)
  - [antracnosis](figures/contact_sheets/contact_sheet_antracnosis.png)
  - [fumagina](figures/contact_sheets/contact_sheet_fumagina.png)

### Visual Inspection Notes (Observational Only — Not Agronomic Confirmation)

- **`sano`:** Mix of single olive leaves on white paper/studio backgrounds, **wooden desk surfaces**, heavily rotated `640x640` images with **black triangular padding corners** baked into the image, and elongated horizontal `1920x540` RGBA cutouts.
- **`repilo`:** Predominantly single leaves on white/off-white paper showing circular dark/yellowing spots in several samples, plus pre-augmented black-corner rotations and some darker/dustier or speckled leaves.
- **`aculus_olearius`:** Isolated leaves on varied light gray/lavender/white studio backgrounds, some curled/deformed, including rotated black-corner frames.
- **`cochinilla_tizne`:** Highly heterogeneous: isolated leaves on white paper, **leaves on brown wooden tables visually resembling `sano` wooden-table images**, rotated black-corner frames, and at least one close-up **branch with dark dome-shaped scale-like structures** (`test` row 3 col 3).
- **`deficiencia_nutricional`, `virosis`, `fumagina`:** Visually uniform `224x224` single leaves on cool pale-blue/white backgrounds (often shriveled/curled dark leaves in `virosis`/`fumagina`, yellowing/brown tips in `deficiencia_nutricional`).
- **`tuberculosis`:** Predominantly outdoor **branches, twigs, and bark knots** (including a hand holding a twig and a red tag), not isolated leaf photos.
- **`antracnosis`:** **Major visual anomaly:** All 12 sampled images in `contact_sheet_antracnosis.png` (across `train`, `val`, and `test`) depict **olive fruits** (not leaves), including olives with dark sunken lesions, **insects resembling olive fruit flies**, **sliced fruits containing larvae**, hands holding olives, and in the overview grid a **multi-panel labeled figure (A/B/C/D)**. Expert agronomic review is required before treating `antracnosis` as a leaf-disease class.

---

## 11. Near-Duplicate Investigation (Perceptual Hashing)

- **Method [Measured]:** 64-bit DCT **pHash** + 64-bit gradient **dHash** indexed with **7-slice Multi-Index Hashing (MIH)** (`9,9,9,9,9,9,10` bits; exact recall for Hamming distance `d <= 6`).
  - Brute-force pairs avoided: **`71,535,852`** out of `73,890,246` possible pairs (`2,354,394` candidate pairs actually compared).
  - Flagging rule (conservative): `pHash d <= 2` unconditionally, OR `3 <= pHash d <= 4` AND `dHash d <= 10`.
  - Saved to: `reports/eda/near_duplicates_candidates.csv` (**candidates only — not confirmed duplicates, none deleted**).

| Threshold / Subset | Pairs | Cross-class pairs | Cross-split pairs |
|---|---:|---:|---:|
| Raw `pHash d = 0` | 1,858 | 253 | 600 |
| Raw `pHash d <= 2` | 2,551 | 586 | 840 |
| Raw `pHash d <= 4` | 4,348 | 1,585 | 1,409 |
| **Filtered candidates (`near_duplicates_candidates.csv`)** | **3,466** | **1,007** | **1,140** |

- **Unique images involved in flagged pairs:** **`4,601`** (`37.85%` of the classification dataset!).
- **Breakdown of 3,466 flagged pairs by `pHash` distance:** `d=0`: `1,858`, `d=2`: `693`, `d=4`: `915`.
- **Breakdown by split pair:**
  - `train <-> train`: `2,238`
  - `train <-> val`: **`549`**
  - `train <-> test`: **`521`**
  - `val <-> test`: **`70`**
  - `test <-> test`: `49`
  - `val <-> val`: `39`
- **Top cross-class candidate pairs (1,007 total):**
  - `cochinilla_tizne <-> sano`: **`618`**
  - `repilo <-> sano`: **`168`**
  - `aculus_olearius <-> repilo`: `61`
  - `aculus_olearius <-> sano`: `38`
  - `deficiencia_nutricional <-> fumagina`: `31`
  - `cochinilla_tizne <-> repilo`: `24`
  - `aculus_olearius <-> cochinilla_tizne`: `21`
  - `fumagina <-> repilo`: `17`
  - `fumagina <-> sano`: `12`
  - `deficiencia_nutricional <-> repilo`: `6`
- **Spot-check [Measured]:** Multiple `cochinilla_tizne (test, Clean Unified)` <-> `sano (train, Roboflow)` pairs share **`pHash d = 0; dHash d = 0`**, strongly indicating upstream label disagreement on visually identical or near-identical recompressed/resized images across sources.

---

## 12. Data Leakage and Split Quality Investigation

- **Measured Findings:**
  1. **SHA256 exact overlap across splits:** `0` groups.
  2. **Perceptual near-duplicate overlap across splits:** **`1,140` candidate pairs** (`549` `train<->val`, `521` `train<->test`, `70` `val<->test`), including **`600` cross-split pairs with `pHash d = 0`**.
  3. **Source-to-image mapping limitation:** `annotations/labels.csv` provides a 1-to-1 mapping to the 4 aggregated source entries (`Clean Unified`, `Roboflow`, `Olive Leaf Image Dataset`, `Edincik`). **Limitation:** `Clean Unified Dataset` (`6,541` images, `53.8%`) is itself a secondary compilation; its original primary source per image is unavailable, preventing full primary-source group isolation without perceptual clustering.
  4. **Background & acquisition shortcuts:** Wooden-table backgrounds appear heavily in `sano` and `cochinilla_tizne`; blue-tinted `224x224` studio backgrounds appear 100% in 3 minority classes; RGBA panoramic cutouts appear 97.5% in `sano`.

---

## 13. Potential Dataset Biases (Analysis of All 7 Known Issues)

1. **Severe class imbalance (`16.49:1`) [Measured]:** Standard cross-entropy without weighting/sampling will bias predictions toward `sano`/`repilo` and hurt macro-F1 and minority recall.
2. **321 RGBA images concentrated in `sano` (`313/321`) [Measured]:** Format, alpha transparency, `1920x540`/`1912x536` panoramic aspect ratio, and white background jointly act as a strong spurious predictor for `sano`.
3. **Heterogeneous acquisition conditions [Measured + Observed]:** Studio white paper, wooden tables, blue-tinted `224x224` captures, pre-rotated black-corner augmentations, and outdoor orchard scenes mix domain variance directly with class identity.
4. **High near-duplicate / cross-split candidate volume (`3,466` pairs, `1,140` cross-split) [Measured]:** Risks inflated validation/test metrics if near-duplicates or augmented siblings appear in both `train` and `val`/`test`.
5. **Small minority class counts (`237–253` total; `19–30` in val/test) [Measured]:** High statistical uncertainty on minority evaluation metrics and overfitting risk during fine-tuning.
6. **Unverified upstream label accuracy [Measured anomalies + Unverified]:** `1,007` cross-class near-duplicate candidates (especially `618` `cochinilla_tizne<->sano`) and out-of-domain images in `antracnosis` (olive fruits/larvae/fly/figure) suggest material label noise.
7. **Separate detection subset inconsistency [Measured in Phase 2]:** Excluded from this EDA; `annotations/labels.csv` lists 899 detection rows all mislabeled `sano`, while only 641 detection images exist on disk matching COCO `labels.json`.

---

## 14. Main Technical Limitations

1. **No ground-truth agronomic re-labeling** was performed; visual anomalies remain flagged observations pending expert review.
2. **Perceptual hash sensitivity:** pHash/dHash detect resized/recompressed/near-identical images reliably but may miss 90°/180° rotations, heavy crops, or strong color shifts (and may also occasionally match two different simple leaves centered on uniform backgrounds).
3. **Secondary provenance opacity:** Primary origin of individual images inside `Olive Leaf Disease — Clean Unified Dataset` (`6,541` images) is unknown.
4. **Heuristic quality metrics:** Laplacian variance favors cluttered outdoor scenes (`tuberculosis`, `antracnosis`) and penalizes clean studio backgrounds (`sano`, `repilo`).

---

## 15. Recommendations for Phase 4 (Preparation & Modeling Strategy — Do Not Execute Yet)

1. **Manual review & clustering before splitting:** Inspect the `600` `pHash d = 0` cross-split candidates and `253` `pHash d = 0` cross-class candidates (especially `cochinilla_tizne <-> sano`). Consider grouping perceptually connected components into **leakage-free GroupStratified splits** (or keeping an audited hold-out test set free of near-duplicate clusters).
2. **Agronomic scope decision on `antracnosis` & `tuberculosis`:** Decide explicitly whether AgriSmart AI is a **leaf-only** classifier or a **multi-organ olive (leaf + branch + fruit)** classifier, and remove/flag multi-panel figures (e.g., A/B/C/D) and insect/fruit-mislabeled samples after expert review.
3. **Deterministic RGBA handling & aspect-ratio preservation:** Explicitly composite RGBA PNGs over a consistent background (e.g., white or neutral gray) instead of blind `.convert("RGB")`, and evaluate letterboxing/padding vs random resized crop for the `3.56:1` panoramic images.
4. **Shortcut-mitigation baseline & diagnostics:** Train a baseline EfficientNet-B0 on CPU/cloud only after cleaning, and evaluate **Macro-F1**, **per-class recall**, **balanced accuracy**, **confusion matrices**, and **slice metrics** (by source, resolution `224x224` vs `640x640`/`800x600`, RGB vs RGBA). Use background/color/affine augmentations carefully (noting that many `640x640` images already contain baked-in black rotation padding).
5. **Imbalance handling:** Use class-weighted loss, focal loss, or stratified oversampling strictly inside the **training** split only (never on `val`/`test`).
6. **Legal clearance before commercial deployment:** Retain the Phase 2 restriction regarding `Olive Leaf Disease (Edincik)` (`Unknown` Kaggle license) and unverified Roboflow provenance.
