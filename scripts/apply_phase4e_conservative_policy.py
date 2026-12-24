"""Phase 4E — application traçable de la politique conservatrice approuvée par le propriétaire.

Politique (décidée par le propriétaire le 2026-12-21) :
  1. EXCLUDE tous les membres des 268 clusters de conflit inter-classes ;
  2. EXCLUDE les copies de split inférieur des paires cross-split douteuses
     (priorité test > val > train, comme la déduplication Phase 4) ;
  3. EXCLUDE les filigranes de stock et diapositives vérifiés visuellement ;
  4. RECLASSIFY = 0, aucun APPROVE, aucun organe deviné, aucune maladie confirmée.

Toutes les décisions passent par ReviewService (mêmes validateurs et même journal d'audit que
l'interface). Utiliser --dry-run pour répéter sur un magasin temporaire sans toucher au vrai.
"""

from __future__ import annotations

import argparse
import sys
import tempfile
from collections import Counter
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from agrismart.review_app.review_service import ReviewService  # noqa: E402
from agrismart.review_app.validators import (  # noqa: E402
    ClusterDecisionPayload,
    ImageDecisionPayload,
)

PREFIX = (
    "[Politique conservatrice Phase 4E approuvée par le propriétaire le 2026-12-21 ; "
    "appliquée par l'assistant IA ; aucune validation diagnostique] "
)

# Index des checklists de planches-contacts (Groupes B et C) vérifiés visuellement.
VISUAL_SLIDES = {"B": [5, 16, 72, 141, 171, 181, 207, 247], "C": [90]}
VISUAL_STOCK_WATERMARKS = {"B": [79], "C": [17, 53, 58, 149]}
CHECKLISTS = {
    "B": ROOT / "reports/curation/human_review/antracnosis_all/antracnosis_checklist.csv",
    "C": ROOT / "reports/curation/human_review/tuberculosis_all/tuberculosis_checklist.csv",
}
SPLIT_PRIORITY = {"test": 0, "val": 1, "train": 2}


def _ids_from_checklist(svc: ReviewService, group: str, indexes: list[int]) -> list[str]:
    df = pd.read_csv(CHECKLISTS[group]).set_index("index")
    return [svc.id_by_path[df.loc[i, "source_image_path"]] for i in indexes]


def _exclude_payload(
    organ_tags: list[str], cond: str, justification: str
) -> ImageDecisionPayload:
    return ImageDecisionPayload(
        visible_organ="UNKNOWN",
        non_organ_tags=organ_tags,
        condition_review=cond,
        approved_decision="EXCLUDE",
        track_a_eligibility="REJECT",
        track_b_eligibility="REJECT",
        reviewer_justification=PREFIX + justification,
    )


def build_plan(svc: ReviewService) -> tuple[list[dict], dict]:
    plan: list[dict] = []
    planned: set[str] = set()

    def add(img_id: str, category: str, payload: ImageDecisionPayload) -> None:
        if img_id in planned:
            return
        planned.add(img_id)
        plan.append({"image_id": img_id, "category": category, "payload": payload})

    # 1. Filigranes de stock (vérifiés en pleine résolution) + 2 déjà signalés dans la config.
    wm_ids = [i for g, idx in VISUAL_STOCK_WATERMARKS.items() for i in _ids_from_checklist(svc, g, idx)]
    wm_ids += [svc.id_by_path[p] for p in svc.watermarks]
    for img_id in dict.fromkeys(wm_ids):
        add(
            img_id,
            "WATERMARK_STOCK",
            _exclude_payload(
                ["WATERMARKED"],
                "PENDING_EXPERT_REVIEW",
                "Filigrane de banque d'images (alamy/shutterstock) : droits d'usage non vérifiés.",
            ),
        )

    # 2. Diapositives / planches de figures.
    for g, idx in VISUAL_SLIDES.items():
        for img_id in _ids_from_checklist(svc, g, idx):
            add(
                img_id,
                "SLIDE_OR_FIGURE",
                _exclude_payload(
                    ["DIAGRAM_OR_SLIDE"],
                    "NOT_ASSESSABLE",
                    "Diapositive texte ou planche de figure, pas une photographie exploitable.",
                ),
            )

    # 3. Conflits inter-classes (268 clusters).
    cluster_of: dict[str, str] = {}
    for cid, c in svc.cross_class_clusters.items():
        for m in c["member_ids"]:
            cluster_of[m] = cid
    for img_id in sorted(svc.cross_class_member_ids):
        c = svc.cross_class_clusters[cluster_of[img_id]]
        add(
            img_id,
            "CROSS_CLASS_CONFLICT",
            _exclude_payload(
                [],
                "UNCERTAIN",
                f"Cluster {c['cluster_id']} : photo identique ou quasi identique étiquetée "
                f"{'/'.join(c['classes'])} ; vraie classe indéterminable sans expert.",
            ),
        )

    # 4. Paires cross-split douteuses (mono-classe, non confirmées) : on garde le split prioritaire.
    active = {
        i
        for i, m in svc.items_by_id.items()
        if m["phase4_decision"] != "EXCLUDE" and i not in planned
    }
    parent: dict[str, str] = {}

    def find(x: str) -> str:
        parent.setdefault(x, x)
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    for info in svc.pair_lookup.values():
        if (
            info["pair_category"] == "visually_similar_needs_review"
            and info["is_cross_split"]
            and not info["is_cross_class"]
            and info["image_id_a"] in active
            and info["image_id_b"] in active
        ):
            parent[find(info["image_id_a"])] = find(info["image_id_b"])
    comps: dict[str, list[str]] = {}
    for node in list(parent):
        comps.setdefault(find(node), []).append(node)
    leak_nodes = 0
    for members in comps.values():
        if len({svc.items_by_id[m]["original_split"] for m in members}) < 2:
            continue
        best = min(SPLIT_PRIORITY[svc.items_by_id[m]["original_split"]] for m in members)
        for m in sorted(members):
            leak_nodes += 1
            split = svc.items_by_id[m]["original_split"]
            if SPLIT_PRIORITY[split] > best:
                add(
                    m,
                    "CROSS_SPLIT_DOUBTFUL_LOWER_SPLIT",
                    _exclude_payload(
                        [],
                        "PENDING_EXPERT_REVIEW",
                        f"Paire cross-split douteuse (similarité non confirmée) : copie du split "
                        f"'{split}' exclue, copie du split prioritaire conservée en attente.",
                    ),
                )
    return plan, {"leak_component_nodes": leak_nodes, "leak_components": sum(
        1 for ms in comps.values() if len({svc.items_by_id[m]['original_split'] for m in ms}) > 1
    )}


def run(
    project_root: Path, store_dir: Path | None, apply_real: bool, plan_only: bool = False
) -> int:
    svc = ReviewService(project_root=project_root, store_dir=store_dir)
    plan, info = build_plan(svc)
    print(f"Magasin cible : {svc.store.store_dir}")
    print(f"Décisions planifiées : {len(plan)}  ({info})")
    by_cat = Counter(p["category"] for p in plan)
    print("Par catégorie :", dict(by_cat))
    print(
        "Par classe :",
        dict(Counter(svc.items_by_id[p["image_id"]]["original_label"] for p in plan)),
    )
    print(
        "Par split :",
        dict(Counter(svc.items_by_id[p["image_id"]]["original_split"] for p in plan)),
    )

    if plan_only:
        return 0

    done, skipped, failed = 0, 0, []
    rows = []
    for p in plan:
        detail = svc.get_image_detail(p["image_id"])
        if detail and detail["review"]["approved_decision"] == "EXCLUDE":
            skipped += 1
            continue
        ok, errors, _ = svc.submit_image_decision(p["image_id"], p["payload"])
        if ok:
            done += 1
            rows.append(
                {
                    "image_id": p["image_id"],
                    "filename": svc.items_by_id[p["image_id"]]["filename"],
                    "original_label": svc.items_by_id[p["image_id"]]["original_label"],
                    "original_split": svc.items_by_id[p["image_id"]]["original_split"],
                    "category": p["category"],
                    "decision": "EXCLUDE",
                }
            )
        else:
            failed.append((p["image_id"], errors))
    print(f"Images enregistrées : {done} | déjà EXCLUDE : {skipped} | refusées : {len(failed)}")
    for fid, errs in failed[:10]:
        print("  REFUS", fid, errs)

    clu_done = 0
    for cid in svc.cluster_ids_ordered:
        ok, errors, _ = svc.submit_cluster_decision(
            cid,
            ClusterDecisionPayload(
                cluster_resolution_status="UNRESOLVED",
                cluster_decision="CANNOT_DETERMINE",
                reviewer_notes=PREFIX
                + "Vraie condition indéterminable ; tous les membres sont EXCLUDE par politique "
                "conservatrice. Cluster non résolu scientifiquement.",
            ),
        )
        clu_done += int(ok)
    print(f"Clusters annotés CANNOT_DETERMINE/UNRESOLVED : {clu_done}/{len(svc.cluster_ids_ordered)}")

    d = svc.get_dashboard_stats()
    print(
        "Dashboard :",
        {k: d[k] for k in ("track_a_approved", "track_b_approved", "human_excluded_count", "reclassified_count")},
    )
    if apply_real and rows:
        out = project_root / "reports" / "curation" / "PHASE4E_applied_decisions.csv"
        pd.DataFrame(rows).to_csv(out, index=False, encoding="utf-8")
        print("Journal des décisions appliquées :", out)
    return 1 if failed else 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--apply", action="store_true", help="Écrit dans le vrai magasin human_review_v2/")
    ap.add_argument("--plan-only", action="store_true", help="Affiche le plan sans rien enregistrer")
    args = ap.parse_args()
    if args.plan_only:
        with tempfile.TemporaryDirectory() as tmp:
            return run(ROOT, Path(tmp) / "hr_v2_plan", False, plan_only=True)
    if args.apply:
        return run(ROOT, None, True)
    with tempfile.TemporaryDirectory() as tmp:
        print("MODE RÉPÉTITION (magasin temporaire, rien n'est écrit dans le projet)")
        return run(ROOT, Path(tmp) / "hr_v2_dry", False)


if __name__ == "__main__":
    raise SystemExit(main())
