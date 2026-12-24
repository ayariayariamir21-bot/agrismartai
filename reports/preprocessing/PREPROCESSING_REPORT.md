# Image Preprocessing & Imbalance Strategy Report — AgriSmart AI (Phase 4, Part B)

**Target model:** `torchvision.models.efficientnet_b0` (`224x224`, 3-channel RGB, ImageNet-normalized)  
**Configuration file:** [configs/preprocessing.yaml](../../configs/preprocessing.yaml)  
**Modules:** `src/agrismart/data/preprocessing.py`, `src/agrismart/data/transforms.py`, `src/agrismart/data/dataset.py`  
**Original files modified:** None. All transformations execute dynamically in memory in read-only mode.

---

## 1. Deterministic Preprocessing Specifications (`val` / `test` & base pipeline)

| Step | Specification | Technical Rationale |
|---|---|---|
| **1. Safe loading** | `Image.open` -> `.load()` -> `ImageOps.exif_transpose()` (read-only) | Detects decode failures cleanly and honors EXIF rotation without modifying `data/raw/`. |
| **2. RGBA / LA / Palette -> RGB** | Explicit `Image.alpha_composite` onto **`(124, 116, 104)`** | All **321/321** RGBA PNGs contain **non-white hidden RGB pixels beneath `alpha == 0`**. Compositing over ImageNet-mean neutral gray avoids arbitrary hidden background artifacts and eliminates hard seams with letterbox padding. |
| **3. Grayscale -> RGB** | `Image.merge("RGB", (L, L, L))` | Produces 3 identical luminance channels for `L`/`I`/`F`/`1` inputs without altering tonal distribution. |
| **4. Aspect-ratio-preserving resize** | `scale = min(224/W, 224/H)` with **`BICUBIC`** interpolation | **Zero stretching.** `640x640` -> `224x224` (no pad); `800x600` -> `224x168` (+28 px top/bottom pad); `1920x540` -> `224x63` (+80/81 px top/bottom pad). |
| **5. Symmetric padding** | Centered onto `224x224` canvas filled with **`(124, 116, 104)`** | Neutral gray equals `round(255 * [0.485, 0.456, 0.406])`, which maps to **`~0.0`** after ImageNet normalization — preventing high-energy artificial border edges in early CNN convolutions. |
| **6. Normalization** | Float32 `(3, 224, 224)`, `(x / 255 - mean) / std` | Official ImageNet stats: `mean = [0.485, 0.456, 0.406]`, `std = [0.229, 0.224, 0.225]`. |

### Handling Panoramic Images & Existing Black Borders

- **Panoramic `1920x540` / `1912x536` RGBA PNGs (`321` images, ratio `~3.56:1`):** Composited over `(124, 116, 104)` and letterboxed to `224x63` inside `224x224` rather than stretched vertically by `3.56x`.
- **Pre-existing black rotation corners (`1,865` images, `15.34%`):** Original pixels are **not** cropped automatically (risk of clipping leaf tips near edges). Instead, training uses neutral-gray affine fill to avoid introducing *additional* black corners during dynamic augmentation.

---

## 2. Dynamic Training Augmentations (Implemented Separately, Never Saved to Disk)

`DynamicTrainTransform` (`src/agrismart/data/transforms.py`) executes strictly in memory on the `train` split only:
- `horizontal_flip_p = 0.5`, `vertical_flip_p = 0.5` (leaves are orientation-invariant).
- Isotropic affine rotation `[-15°, +15°]` and scale `[0.92, 1.08]` filled with neutral gray `(124, 116, 104)` (preserves aspect ratio).
- Moderate photometric jitter: `brightness ±10%`, `contrast ±10%`, `saturation ±8%`.
- **`hue_jitter = 0.0` (strictly disabled):** Prevents corrupting biologically meaningful yellow/brown/chlorotic lesion colors.
- **Validation & Test (`DeterministicEvalTransform`):** Zero randomness; repeated calls produce bit-identical tensors (`torch.equal == True`).

---

## 3. Split Integrity & Leakage-Prevention Policy

- Original `train` / `val` / `test` assignments are **100% preserved** (zero silent moves between splits).
- In `data/processed/olive_leaf_v1/` (provisional, `PENDING_MANUAL_REVIEW`):
  - **1,595** redundant copies belonging to confirmed **mono-class** duplicate clusters were marked `EXCLUDE` using canonical priority `test > val > train`, reducing confirmed mono-class cross-split leakage clusters from **`522` -> `0`**.
  - **268** cross-class conflict clusters and **280** ambiguous cross-split pairs remain retained with status `NEEDS_MANUAL_REVIEW` awaiting human decision.
- All normalization, sampling, and class-weighting statistics are computed strictly from the **`train` split only** (`N = 8,303`).

---

## 4. Class Imbalance Strategy Evaluation (No Final Strategy Locked Yet)

On the provisional `train` split (`N = 8,303`, imbalance ratio **`13.55:1`** after excluding mono-class duplicates in majority classes vs `16.49:1` raw):

| Class | Train count | `balanced` weight | `sqrt_inv` weight | `effective_num` (`β=0.999`) | Expected draws/epoch (`sqrt_inv` sampler) |
|---|---:|---:|---:|---:|---:|
| `sano` | 2,629 | 0.1244 | 0.3890 | 0.2971 | 1,777.0 |
| `repilo` | 2,002 | 0.1634 | 0.4458 | 0.3187 | 1,550.7 |
| `aculus_olearius` | 1,515 | 0.2160 | 0.5125 | 0.3533 | 1,348.9 |
| `cochinilla_tizne` | 1,161 | 0.2818 | 0.5854 | 0.4013 | 1,180.9 |
| `virosis` | 203 | 1.6117 | 1.4000 | 1.4998 | 493.8 |
| `deficiencia_nutricional` | 201 | 1.6277 | 1.4070 | 1.5132 | 491.3 |
| `tuberculosis` | 201 | 1.6277 | 1.4070 | 1.5132 | 491.3 |
| `fumagina` | 197 | 1.6608 | 1.4212 | 1.5410 | 486.4 |
| `antracnosis` | 194 | 1.6865 | 1.4321 | 1.5625 | 482.7 |

### Comparative Trade-offs (Pros & Cons)

| Strategy | Advantages | Disadvantages / Risks |
|---|---|---|
| **1. `WeightedRandomSampler`** | Balances gradient updates per batch directly; stabilizes mini-batch BatchNorm exposure for rare classes without editing files. | Aggressive `balanced` sampling repeats minority images ~4.8× per epoch, risking rapid memorization/overfitting (especially on `224x224` shortcut classes). |
| **2. Class-weighted `CrossEntropyLoss`** | Simple, reproducible, sees every training image exactly once per epoch (CPU-friendly on this machine). | Extreme `balanced` weights (`13.6×` spread) can inflate false positives on minority classes and destabilize gradients; `sqrt_inv` or `effective_num` are gentler. |
| **3. Moderate dynamic augmentation for minority classes** | Increases visual diversity in memory without duplicating files on disk; lowers memorization risk. | Cannot invent genuine biological pathology diversity; aggressive color/crop transforms could destroy subtle lesions. |
| **4. Stratified sampling** | Guarantees representative `val`/`test` splits and balanced evaluation metrics. | By itself does not alter the training loss/gradient imbalance (must be paired with weighting/sampling/metrics). |

**Recommendation for Phase 5 experiments (pending manual curation sign-off):** Compare (a) unweighted baseline, (b) `sqrt_inv` class-weighted `CrossEntropyLoss`, and (c) `sqrt_inv` `WeightedRandomSampler` + moderate dynamic augmentation, using **Macro-F1**, **Balanced Accuracy**, **per-class recall**, and **slice metrics** (RGB vs RGBA, `224x224` vs `640x640`/`800x600`). Do not duplicate minority image files manually.
