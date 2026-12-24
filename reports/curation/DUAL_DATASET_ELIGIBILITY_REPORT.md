# Dual Dataset Eligibility Report — Track A & Track B (Phase 4C)

**Source of truth:** [dual_track_summary.json](dual_track_summary.json)  
**State of BOTH tracks:** **`PROVISIONAL_PENDING_HUMAN_REVIEW` (`finalized: false`, `approved_training_samples: 0`)**

> **Important distinction:**
> - **Confirmed facts:** counts directly read from Phase 4/4B CSVs and `consistency_audit.json`.
> - **Proposed annotations:** `proposed_condition` equals `original_label` (unverified).
> - **Human-approved annotations:** **`0`** (`approved_condition = ""` and `organ = "UNKNOWN"` on all `12,157` rows).
> - **Pending / Unverified:** never counted as approved training samples.
> - **Excluded / Ineligible:** duplicates, unresolved cross-class conflicts, canonical dependencies, watermarked stock photos, and (for Track A) unverified non-leaf candidates.

---

## 1. Eligibility Summary by Track (`N = 12,157` Each)

| Eligibility status | Track A (`olive_leaf`) | Track B (`olive_tree_health`) | Category |
|---|---:|---:|---|
| `ELIGIBLE` (human-approved for training) | **0** | **0** | Human-approved |
| `PROVISIONAL_LEAF_CANDIDATE_UNVERIFIED` | 8,881 | 8,881 | Unverified provisional (NOT approved) |
| `PENDING_REVIEW_TRACK_B_CANDIDATE` | 0 | 491 | Pending organ + condition review |
| `PENDING_HUMAN_REVIEW` | 476 | 476 | Pending review (Group D) |
| `INELIGIBLE_TRACK_A_UNVERIFIED_NON_LEAF` | 491 | 0 | Ineligible for Track A pending leaf check |
| `INELIGIBLE_UNRESOLVED_CONFLICT` | 712 | 712 | Ineligible (`268` cross-class clusters) |
| `INELIGIBLE_CANONICAL_DEPENDENCY` | 118 | 118 | Ineligible (excluded dup -> `NEEDS_MANUAL_REVIEW` canonical) |
| `INELIGIBLE_WATERMARK_LICENSE_PENDING` | 2 | 2 | Ineligible (`shutterstock`, `alamy`) |
| `EXCLUDED_DUPLICATE` | 1,477 | 1,477 | Excluded confirmed mono-class duplicate |
| **Total** | **12,157** | **12,157** | |

### Organ Distribution (Both Tracks) **[Confirmed]**
- `UNKNOWN`: **`12,157`** (`100.00%`) — zero organ labels guessed automatically.

### Review Status Distribution (Both Tracks) **[Confirmed]**
- `UNVERIFIED_PROVISIONAL`: `8,881`
- `EXCLUDED_MONO_CLASS_DUPLICATE`: `1,477`
- `PENDING_HUMAN_REVIEW`: `1,188` (`712` cross-class conflicts + `476` Group D)
- `PENDING_ORGAN_AND_CONDITION_REVIEW`: `491` (`antracnosis: 248`, `tuberculosis: 243`)
- `PENDING_CANONICAL_REVIEW`: `118`
- `PENDING_LICENSE_AND_HUMAN_REVIEW`: `2`

---

## 2. Breakdown by Original Split (`original_split` 100% Preserved)

| Track | Split | `EXCLUDED_DUP` | `INELIG_CANON_DEP` | `INELIG_CONFLICT` | `INELIG_WM` | `INELIG_NON_LEAF` / `TRACK_B_CAND` | `PENDING_REVIEW` | `PROV_LEAF_UNVER` | Total |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| **Track A** | `train` | 1,394 | 112 | 570 | 1 | 393 | 320 | 7,019 | **9,809** |
| **Track A** | `val` | 58 | 4 | 67 | 0 | 50 | 82 | 917 | **1,178** |
| **Track A** | `test` | 25 | 2 | 75 | 1 | 48 | 74 | 945 | **1,170** |
| **Track B** | `train` | 1,394 | 112 | 570 | 1 | 393 | 320 | 7,019 | **9,809** |
| **Track B** | `val` | 58 | 4 | 67 | 0 | 50 | 82 | 917 | **1,178** |
| **Track B** | `test` | 25 | 2 | 75 | 1 | 48 | 74 | 945 | **1,170** |

---

## 3. Breakdown by Original Class Label

### Track A — `olive_leaf`
| Original label | `EXCL_DUP` | `INELIG_CANON` | `INELIG_CONFLICT` | `INELIG_WM` | `INELIG_NON_LEAF` | `PENDING_REV` | `PROV_LEAF_UNVER` | Total |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `sano` | 537 | 69 | 421 | 0 | 0 | 195 | 2,686 | **3,908** |
| `repilo` | 770 | 37 | 9 | 0 | 0 | 89 | 2,561 | **3,466** |
| `aculus_olearius` | 170 | 6 | 13 | 0 | 0 | 46 | 1,858 | **2,093** |
| `cochinilla_tizne` | 0 | 0 | 268 | 0 | 0 | 82 | 1,101 | **1,451** |
| `deficiencia_nutricional` | 0 | 0 | 0 | 0 | 0 | 31 | 222 | **253** |
| `tuberculosis` | 0 | 6 | 1 | 2 | 243 | 0 | 0 | **252** |
| `virosis` | 0 | 0 | 0 | 0 | 0 | 0 | 249 | **249** |
| `antracnosis` | 0 | 0 | 0 | 0 | 248 | 0 | 0 | **248** |
| `fumagina` | 0 | 0 | 0 | 0 | 0 | 33 | 204 | **237** |

*(Track B is identical on all 7 leaf classes; for `antracnosis` and `tuberculosis`, the `248` and `243` rows carry `PENDING_REVIEW_TRACK_B_CANDIDATE` instead of `INELIGIBLE_TRACK_A_UNVERIFIED_NON_LEAF`.)*

---

## 4. Cross-Split Duplicate & Leakage Verification (Both Tracks)

| Leakage check | Track A (`olive_leaf`) | Track B (`olive_tree_health`) |
|---|---:|---:|
| Residual confirmed **mono-class** cross-split clusters in active pool | **`0`** | **`0`** |
| Residual confirmed **cross-class** cross-split clusters (`121` total) in active pool | **`0`** (all `712` members blocked as `INELIGIBLE_UNRESOLVED_CONFLICT`) | **`0`** (all `712` members blocked as `INELIGIBLE_UNRESOLVED_CONFLICT`) |
| Remaining unconfirmed `cross_split_visually_similar` pairs | Still in `PENDING_HUMAN_REVIEW` (Group D) | Still in `PENDING_HUMAN_REVIEW` (Group D) |
