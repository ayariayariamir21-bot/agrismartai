# Manual Review Guide — AgriSmart AI Phase 4B

This guide explains how the project owner should review suspicious images and record traceable decisions in **`reports/curation/manual_review_decisions.csv`** before finalizing `data/processed/olive_leaf_v1/`.

> **Important:** No decision has been pre-approved. Every single row in `manual_review_decisions.csv` defaults to `approved_decision = NEEDS_MORE_INFORMATION`.

---

## 1. Review Materials Layout (`reports/curation/human_review/`)

| Group | Folder | Scope | Pages | Reference Index |
|---|---|---|---:|---|
| **A** | `human_review/cross_class_clusters/` | **All 268** cross-class conflict clusters (`712` images, incl. `121` cross-split) | **34** (`page_01.png`–`page_34.png`) | `clusters_index.csv` |
| **B** | `human_review/antracnosis_all/` | **All 248** `antracnosis` images | **13** (`page_01.png`–`page_13.png`) | `antracnosis_checklist.csv` |
| **C** | `human_review/tuberculosis_all/` | **All 252** `tuberculosis` images (`246` pending + `6` mono-class duplicate `EXCLUDE`) | **13** (`page_01.png`–`page_13.png`) | `tuberculosis_checklist.csv` |
| **D** | `human_review/other_suspicious/` | **All 629** remaining suspicious images grouped by `(original_label, conflict_type)` | **43** (`<class>__<type>_page_XX.png`) | `other_suspicious_index.csv` |

**Total:** **`103` paginated contact sheets** covering **`1,840` unique images** in `manual_review_decisions.csv`.

---

## 2. How to Review Each Group

### Group A — Cross-Class Conflicts (268 clusters, priority 1)
1. Open `human_review/cross_class_clusters/page_01.png` through `page_34.png`.
2. Each row shows one cluster (`CLU_XXXX`), its classes, splits, sources, similarity ranges (`MAE`, `RGB r`, `Grad r`), a blank human decision box, and **every** image in the cluster.
3. Decide **at cluster level** so conflicting duplicates are never left split across `train`/`val`/`test`:
   - If the photo is genuinely the same image with conflicting labels and you **cannot** verify which label is correct: mark all members `EXCLUDE` (or keep `NEEDS_MORE_INFORMATION` for an agronomist).
   - If an expert confirms the true class: mark the canonical copy `RECLASSIFY` (or `KEEP`) and redundant copies `EXCLUDE` (avoiding cross-split leakage).
   - **Check `CLU_0001` and `CLU_0055` carefully:** Both involve transitive Union-Find chaining (see `CONSISTENCY_AUDIT_REPORT.md`).

### Group B — All `antracnosis` Images (248 images, priority 2)
- Open `antracnosis_all/page_01.png`–`page_13.png` and use `antracnosis_checklist.csv` to classify each image visually: `Leaf`, `Fruit`, `Insect/Larva`, `Branch`, `Slide/Text`, or `Uncertain`.
- Decide the project scope first: **leaf-only** vs **multi-organ olive detector**. Exclude text slides/diagrams/watermarks regardless of scope.

### Group C — All `tuberculosis` Images (252 images, priority 3)
- Open `tuberculosis_all/page_01.png`–`page_13.png` and tag: `Leaf`, `Branch/Twig`, `Bark/Knot`, `Watermark` (e.g., `alamy stock photo` already spotted on page 1 `#017` and `shutterstock` in Phase 4), `Other`, or `Uncertain`.
- Note: 6 images are already marked `EXCLUDE` in Phase 4 as mono-class duplicates (`phase4_decision = EXCLUDE`).

### Group D — Other Suspicious Candidates (629 images, priority 4)
- Organized by `<class>__<conflict_type>_page_XX.png`:
  - `cross_class_visually_similar` (`rgb_corr >= 0.85`)
  - `cross_class_borderline_080_085` (`0.80 <= rgb_corr < 0.85`, closing the Phase 4 filter gap)
  - `cross_split_visually_similar` (mono-class cross-split review)
  - `excluded_dup_in_label_review` (`64` non-`tuberculosis` images reconciling the `70`-image precedence overlap)

---

## 3. Rules for Editing `reports/curation/manual_review_decisions.csv`

Columns:
- `image_id`, `filename`, `original_label`, `original_split`, `cluster_id`, `review_category`, `review_sheet_page`, `proposed_decision` — **do not alter these traceability columns**.
- `approved_decision` — allowed values **only**:
  - `KEEP`
  - `EXCLUDE`
  - `RECLASSIFY`
  - `NEEDS_MORE_INFORMATION` (default)
- `approved_new_label` — leave blank unless `approved_decision == RECLASSIFY`. **Must** be one of the 9 expected class names and different from `original_label`.
- `reviewer_notes` — **mandatory justification** whenever `RECLASSIFY` is chosen (recommended for every `EXCLUDE` too).
- `review_status` — update from `PENDING_REVIEW` to `REVIEWED` once decided.

### Validation Before Finalization
Run the automated validator (zero errors required before building the finalized dataset):
```powershell
$env:PYTHONPATH = "E:\agr1812\AgriSmartAI\src"
E:\agr1812\AgriSmartAI\.venv\Scripts\python.exe -c "
import pandas as pd
from agrismart.data.human_review import validate_manual_review_decisions
df = pd.read_csv(r'reports\curation\manual_review_decisions.csv')
errs = validate_manual_review_decisions(df, require_all_resolved=True)
print(f'Errors: {len(errs)}')
for e in errs[:20]: print(' -', e)
"
```

### Cascade Check Reminder
`118` Phase 4 `EXCLUDE` rows point to a canonical image currently marked `NEEDS_MANUAL_REVIEW`. If you mark any of those canonical images `EXCLUDE`, review its linked mono-class cluster in `duplicate_clusters.csv`.
