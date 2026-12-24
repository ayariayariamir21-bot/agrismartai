# Dual Dataset Scope Report — AgriSmart AI (Phase 4C)

**Status:** **`PROVISIONAL_PENDING_HUMAN_REVIEW` (`finalized: false`)**  
**Scope configuration:** [configs/project_scope.yaml](../../configs/project_scope.yaml)  
**Original `manual_review_decisions.csv` modified:** **No** (preserved intact; extended via `dual_track_review_extension.csv`).

---

## 1. Resolution of Phase 4B Audit Discrepancies

Every discrepancy flagged at the start of Phase 4C was investigated directly against the Phase 4B CSVs and JSON artifacts without silently altering any record:

1. **`1,841` vs `1,840` image entries (`712 + 248 + 252 + 629 = 1,841`):**
   - **[Confirmed fact]** **Zero images are missing.** Exactly **one image** belongs to both **Group A** (`cross_class_clusters`) and **Group C** (`tuberculosis_all`):
     - `REV_1462` — `6aabacff7f8154b22e710d75.jpg` (`original_label: tuberculosis`, `original_split: train`, `cluster_id: CLU_0225`).
     - Partner in `CLU_0225`: `test/cochinilla_tizne/6aabad047f8154b22e716dfb.jpg` (`cochinilla_tizne;tuberculosis`, `test;train`).
     - `manual_review_decisions.csv` correctly deduplicated it into a single row with `review_category = A_cross_class_cluster;C_tuberculosis_full` (`union = 1,840`).
2. **Why the initial Phase 4B forensic audit exited with code `1`:**
   - **[Confirmed fact]** The initial ad-hoc inline Python script omitted `from collections import Counter`, raising `NameError: name 'Counter' is not defined` on line 92.
   - The immediate follow-up script and the permanent module `audit_phase4_curation_consistency()` in [src/agrismart/data/human_review.py](../../src/agrismart/data/human_review.py) (which imports `Counter`) resolved the bug completely and passed **`12 / 12` arithmetic checks** (`consistency_audit.json`).
3. **Verification of the `121` cross-class conflict clusters spanning multiple splits:**
   - **[Confirmed fact]** `121` clusters, **`333` total member images**.
   - Split combinations: `test;train` (`58`), `train;val` (`55`), `test;train;val` (`8`).
   - Class combinations: `cochinilla_tizne;sano` (`115`), `aculus_olearius;cochinilla_tizne` (`3`), `cochinilla_tizne;repilo` (`2`), `cochinilla_tizne;tuberculosis` (`1`, `CLU_0225`).
   - All `712` members of the `268` cross-class clusters (including all `121` cross-split ones) are now explicitly marked **`INELIGIBLE_UNRESOLVED_CONFLICT`** on **both** tracks.
4. **Verification of the `118` excluded images whose canonical reference is `NEEDS_MANUAL_REVIEW`:**
   - **[Confirmed fact]** `118` excluded rows pointing to **`116` unique canonical images**.
   - Breakdown by class: `sano: 69`, `repilo: 37`, `aculus_olearius: 6`, `tuberculosis: 6`.
   - Breakdown by split: `train: 112`, `val: 4`, `test: 2`.
   - All `118` are now explicitly marked **`INELIGIBLE_CANONICAL_DEPENDENCY`** on **both** tracks.
5. **Traceability of all `1,840` rows in `manual_review_decisions.csv`:**
   - **[Confirmed fact]** `0` missing filenames, `0` `original_label` mismatches, `0` `original_split` mismatches, `0` `cluster_id` mismatches against `curation_decisions.csv` and `duplicate_clusters.csv`.

---

## 2. Formal Definition of the Two Independent Dataset Tracks

| Aspect | Track A — `olive_leaf` | Track B — `olive_tree_health` |
|---|---|---|
| **Purpose** | Olive **leaf** disease diagnosis | General **olive tree** health diagnosis (multi-organ) |
| **Manifest path** | `data/processed/olive_leaf_v1/olive_leaf_manifest.csv` | `data/processed/olive_tree_health_v1/olive_tree_health_manifest.csv` |
| **Eligible organs (after human approval)** | `LEAF` **only** | `LEAF`, `FRUIT`, `BRANCH`, `TRUNK`, `MULTIPLE` |
| **Excluded organs / content** | `FRUIT`, `BRANCH`, `TRUNK`, `MULTIPLE`, `UNKNOWN`, `INSECT_OR_LARVA`, `DIAGRAM_OR_SLIDE`, `WATERMARKED` | `UNKNOWN`, `INSECT_OR_LARVA`, `DIAGRAM_OR_SLIDE`, `WATERMARKED` |
| **Organ vs condition separation** | Both required; `approved_condition` empty until approved | Separate `organ` and `approved_condition` fields; never infer diagnosis from organ |
| **Overlap policy** | Valid verified `LEAF` images may appear in both tracks with identical `image_id`, `source_image_path`, and `original_split` | Same |
| **Auto-approval / auto-RECLASSIFY** | Strictly forbidden (`0` approved) | Strictly forbidden (`0` approved) |

### Handling of `antracnosis`, `tuberculosis`, and Watermarked Images
- **`antracnosis` (`248`):** Marked `INELIGIBLE_TRACK_A_UNVERIFIED_NON_LEAF` in Track A and `PENDING_REVIEW_TRACK_B_CANDIDATE` in Track B. Fruit images, larvae/fly photos, and text slides (`#005`, `#016`, etc.) require explicit human organ & diagnosis verification (or exclusion).
- **`tuberculosis` (`252`):** `243` marked `INELIGIBLE_TRACK_A_UNVERIFIED_NON_LEAF` (Track A) / `PENDING_REVIEW_TRACK_B_CANDIDATE` (Track B), `6` `INELIGIBLE_CANONICAL_DEPENDENCY`, `1` `INELIGIBLE_UNRESOLVED_CONFLICT` (`CLU_0225`), and **`2` `INELIGIBLE_WATERMARK_LICENSE_PENDING`**.
- **Watermarked images blocked on both tracks pending legal clearance:**
  - `EnfermedadesHoja_v1.0/dataset/train/tuberculosis/6aabad027f8154b22e71549a.jpg` (`shutterstock`)
  - `EnfermedadesHoja_v1.0/dataset/test/tuberculosis/6aabad027f8154b22e7154b1.jpg` (`alamy stock photo`)

---

## 3. Acquisition Shortcut Controls by Track

Resizing to `224x224` does **not** eliminate acquisition shortcuts (see [ACQUISITION_SHORTCUTS_REPORT.md](ACQUISITION_SHORTCUTS_REPORT.md)):

| Shortcut | Track A (`olive_leaf`) Exposure (candidate/pending pool `N=9,357`) | Track B (`olive_tree_health`) Exposure (candidate/pending pool `N=9,848`) | Mitigation Strategy (non-destructive) |
|---|---|---|---|
| **Native `224x224` (`deficiencia_nutricional`, `virosis`, `fumagina`)** | **`739` / `9,357` (`7.90%`)** — 100% from `Clean Unified`, blue-tinted studio bg, `0` downsampling | **`739` / `9,848` (`7.50%`)** — identical shortcut | Slice metrics by native resolution; collect field images for minority classes |
| **Panoramic `RGBA` PNGs (`1920x540` / `1912x536`)** | **`321` / `9,357` (`3.43%`)** — `97.5%` `sano`, `71.9%` neutral-gray letterbox area | **`321` / `9,848` (`3.26%`)** — identical shortcut | Explicit alpha compositing over `(124, 116, 104)` + RGB vs RGBA slice evaluation |
| **Black rotation-padding corners** | Present in `Clean Unified` and `Roboflow` (`0` in the 3 `224x224` classes and `Edincik`) | Same + additional `antracnosis`/`tuberculosis` rotated samples | Preserve originals; track `has_black_padding_corners` slice; avoid adding new black corners |
| **Organ–Class Confounding (Track B critical risk)** | Mitigated once non-leaf images are excluded | **SEVERE**: No `sano` images of **fruits** or **branches** exist in UMA; a Track B model can trivially predict `antracnosis` from "fruit" and `tuberculosis` from "branch" rather than disease | Keep Track B experimental until healthy fruit/branch controls are added, or design a two-stage `(organ -> condition)` pipeline |
