"""Service métier de lecture, filtrage, métriques et sauvegarde (Phase 4D)."""

from __future__ import annotations

import math
import re
from collections import defaultdict
from pathlib import Path
from typing import Any

import pandas as pd
import yaml

from agrismart.data.audit import EXPECTED_CLASSES
from agrismart.review_app.storage import HumanReviewStore
from agrismart.review_app.validators import (
    ClusterDecisionPayload,
    ImageDecisionPayload,
    validate_cluster_decision,
    validate_image_decision,
)

_IMAGE_ID_RE = re.compile(r"^(REV_\d{4}|IMG_\d{5})$")
_CLUSTER_ID_RE = re.compile(r"^CLU_\d{4}$")
_CONFIRMED_CATS = frozenset(
    {
        "exact_duplicate",
        "confirmed_resized_or_reencoded_duplicate",
        "confirmed_transformed_duplicate",
    }
)


class ReviewService:
    """Index lecture seule du dataset + couche transactionnelle human_review_v2."""

    def __init__(self, project_root: Path, store_dir: Path | None = None) -> None:
        self.project_root = project_root.resolve()
        scope_cfg = yaml.safe_load(
            (self.project_root / "configs" / "project_scope.yaml").read_text(encoding="utf-8")
        )
        self.raw_root = (self.project_root / scope_cfg["paths"]["raw_root"]).resolve()
        self.watermarks: dict[str, str] = scope_cfg.get("flagged_watermarked_images", {})
        self.store = HumanReviewStore(self.project_root, store_dir=store_dir)
        self._load_readonly_indexes()

    def _load_readonly_indexes(self) -> None:
        # 1. Manifestes de référence (12 157 lignes)
        manifest = pd.read_csv(
            self.project_root / "data" / "processed" / "olive_leaf_v1" / "olive_leaf_manifest.csv",
            dtype=str,
            keep_default_na=False,
        )
        features = pd.read_csv(
            self.project_root / "reports" / "eda" / "classification_image_features.csv"
        ).set_index("relative_path")
        p4_dec = pd.read_csv(
            self.project_root / "reports" / "curation" / "curation_decisions.csv",
            dtype=str,
            keep_default_na=False,
        ).set_index("source_image_path")
        exclusions = pd.read_csv(
            self.project_root / "data" / "processed" / "olive_leaf_v1" / "exclusions_manifest.csv",
            dtype=str,
            keep_default_na=False,
        )
        clusters = pd.read_csv(
            self.project_root / "reports" / "curation" / "near_duplicate_review" / "duplicate_clusters.csv",
            dtype=str,
            keep_default_na=False,
        )
        nd_det = pd.read_csv(
            self.project_root / "reports" / "curation" / "near_duplicate_review" / "near_duplicates_detailed.csv"
        )
        mrd_orig = pd.read_csv(
            self.project_root / "reports" / "curation" / "manual_review_decisions.csv",
            dtype=str,
            keep_default_na=False,
        )
        gd_idx_path = (
            self.project_root / "reports" / "curation" / "human_review" / "other_suspicious" / "other_suspicious_index.csv"
        )
        gd_df = pd.read_csv(gd_idx_path, dtype=str, keep_default_na=False)

        self.gd_subtype_by_path: dict[str, str] = dict(
            zip(gd_df["source_image_path"], gd_df["conflict_type"])
        )
        self.review_category_by_id: dict[str, str] = dict(
            zip(mrd_orig["image_id"], mrd_orig["review_category"])
        )

        # 2. Index principal par image_id et par source_image_path
        self.items_by_id: dict[str, dict[str, Any]] = {}
        self.id_by_path: dict[str, str] = {}
        self.ordered_ids: list[str] = []

        for _, r in manifest.iterrows():
            img_id = r["image_id"]
            rel_p = r["source_image_path"]
            feat = features.loc[rel_p]
            p4 = p4_dec.loc[rel_p]
            width = int(feat["width"])
            height = int(feat["height"])
            color_mode = str(feat["color_mode"])
            self.items_by_id[img_id] = {
                "image_id": img_id,
                "filename": r["filename"],
                "source_image_path": rel_p,
                "original_label": r["original_label"],
                "original_split": r["original_split"],
                "source": r["source"],
                "cluster_id": r["cluster_id"],
                "width": width,
                "height": height,
                "color_mode": color_mode,
                "has_alpha": bool(feat["has_alpha"]),
                "file_size_bytes": int(feat["file_size_bytes"]),
                "is_native_224": (width == 224 and height == 224),
                "is_rgba": (color_mode == "RGBA"),
                "phase4_decision": p4["decision"],
                "phase4_reason": p4["reason"],
                "phase4_canonical_path": p4["canonical_image_path"],
                "watermark_flag": self.watermarks.get(rel_p, ""),
                "review_category": self.review_category_by_id.get(img_id, ""),
                "group_d_subtype": self.gd_subtype_by_path.get(rel_p, ""),
                "canonical_image_id": "",
                "canonical_dependency_flag": False,
            }
            self.id_by_path[rel_p] = img_id
            self.ordered_ids.append(img_id)

        # 3. Dépendances canoniques (118 lignes où le canonique a décision Phase 4 NEEDS_MANUAL_REVIEW)
        self.canonical_dep_ids: set[str] = set()
        self.canonical_ref_by_id: dict[str, str] = {}
        self.dependents_by_canonical: dict[str, list[str]] = defaultdict(list)
        for _, ex in exclusions.iterrows():
            dep_path = ex["source_image_path"]
            canon_path = ex["canonical_image_path"]
            dep_id = self.id_by_path[dep_path]
            canon_id = self.id_by_path[canon_path]
            self.canonical_ref_by_id[dep_id] = canon_id
            self.dependents_by_canonical[canon_id].append(dep_id)
            self.items_by_id[dep_id]["canonical_image_id"] = canon_id
            if p4_dec.loc[canon_path, "decision"] == "NEEDS_MANUAL_REVIEW":
                self.canonical_dep_ids.add(dep_id)
                self.items_by_id[dep_id]["canonical_dependency_flag"] = True
        for deps in self.dependents_by_canonical.values():
            deps.sort()

        # 4. Paires de similarité détaillées
        self.pair_lookup: dict[tuple[str, str], dict[str, Any]] = {}
        self.partners_by_id: dict[str, list[dict[str, Any]]] = defaultdict(list)
        for _, pr in nd_det.iterrows():
            pa = str(pr["image_path_a"])
            pb = str(pr["image_path_b"])
            ida = self.id_by_path[pa]
            idb = self.id_by_path[pb]
            metrics = {
                "image_id_a": ida,
                "image_id_b": idb,
                "filename_a": Path(pa).name,
                "filename_b": Path(pb).name,
                "class_a": str(pr["class_a"]),
                "class_b": str(pr["class_b"]),
                "split_a": str(pr["split_a"]),
                "split_b": str(pr["split_b"]),
                "pair_category": str(pr["pair_category"]),
                "is_cross_class": bool(pr["is_cross_class"]),
                "is_cross_split": bool(pr["is_cross_split"]),
                "mae_128": float(pr["mae_128"]),
                "rmse_128": float(pr["rmse_128"]),
                "rgb_pearson_corr": float(pr["rgb_pearson_corr"]),
                "grad_pearson_corr": float(pr["grad_pearson_corr"]),
            }
            self.pair_lookup[tuple(sorted([ida, idb]))] = metrics
            self.partners_by_id[ida].append({"partner_id": idb, **metrics})
            self.partners_by_id[idb].append({"partner_id": ida, **metrics})

        # 5. Clusters inter-classes (268) + détection de chaînage transitif non-clique
        self.cross_class_clusters: dict[str, dict[str, Any]] = {}
        self.cluster_ids_ordered: list[str] = []
        self.cross_class_member_ids: set[str] = set()
        self.sources_list: list[str] = sorted({v["source"] for v in self.items_by_id.values()})

        cc_df = clusters[clusters["is_cross_class"].str.lower() == "true"].sort_values("cluster_id")
        for _, clu in cc_df.iterrows():
            cid = clu["cluster_id"]
            member_paths = clu["member_paths"].split(";")
            member_ids = [self.id_by_path[m] for m in member_paths]
            self.cross_class_member_ids.update(member_ids)
            pairs_in_cluster: list[dict[str, Any]] = []
            non_clique = False
            for i in range(len(member_ids)):
                for j in range(i + 1, len(member_ids)):
                    key = tuple(sorted([member_ids[i], member_ids[j]]))
                    info = self.pair_lookup.get(key)
                    if info is not None:
                        pairs_in_cluster.append(info)
                        if info["pair_category"] not in _CONFIRMED_CATS:
                            non_clique = True
                    else:
                        non_clique = True
            self.cross_class_clusters[cid] = {
                "cluster_id": cid,
                "cluster_size": int(clu["cluster_size"]),
                "is_cross_split": clu["is_cross_split"].lower() == "true",
                "classes": clu["classes"].split(";"),
                "splits": clu["splits"].split(";"),
                "member_ids": member_ids,
                "pairs": pairs_in_cluster,
                "is_transitive_non_clique": non_clique,
            }
            self.cluster_ids_ordered.append(cid)

        # Group sets for fast filtering
        self.priority_review_ids = set(mrd_orig["image_id"].tolist())
        self.group_b_ids = {i for i, v in self.items_by_id.items() if v["original_label"] == "antracnosis"}
        self.group_c_ids = {i for i, v in self.items_by_id.items() if v["original_label"] == "tuberculosis"}
        self.group_d_ids = {self.id_by_path[p] for p in self.gd_subtype_by_path}

    def resolve_trusted_image_path(self, image_id: str) -> Path | None:
        """Résout un image_id de confiance vers un chemin strictement sous raw_root."""
        if not image_id or not _IMAGE_ID_RE.match(image_id):
            return None
        meta = self.items_by_id.get(image_id)
        if meta is None:
            return None
        candidate = (self.raw_root / meta["source_image_path"]).resolve()
        if not candidate.is_relative_to(self.raw_root):
            return None
        if not candidate.is_file():
            return None
        return candidate

    def _current_maps(self) -> tuple[dict[str, dict[str, str]], dict[str, dict[str, str]]]:
        _, ext_df, clu_df = self.store.load_tables()
        ext_map = {r["image_id"]: r.to_dict() for _, r in ext_df.iterrows()}
        clu_map = {r["cluster_id"]: r.to_dict() for _, r in clu_df.iterrows()}
        return ext_map, clu_map

    def _merged_item(
        self,
        image_id: str,
        ext_map: dict[str, dict[str, str]],
        clu_map: dict[str, dict[str, str]],
        include_partners: bool = False,
    ) -> dict[str, Any]:
        base = dict(self.items_by_id[image_id])
        ext = ext_map.get(image_id)
        if ext is not None:
            raw_tags = ext.get("non_organ_tags", "")
            tags = [t for t in raw_tags.split(";") if t]
            review = {
                "visible_organ": ext.get("visible_organ", "UNKNOWN") or "UNKNOWN",
                "non_organ_tags": tags,
                "condition_review": ext.get("condition_review", "PENDING_EXPERT_REVIEW") or "PENDING_EXPERT_REVIEW",
                "approved_decision": ext.get("approved_decision", "NEEDS_MORE_INFORMATION") or "NEEDS_MORE_INFORMATION",
                "approved_new_label": (
                    ext.get("approved_condition", "")
                    if ext.get("approved_decision") == "RECLASSIFY"
                    else ""
                ),
                "approved_condition": ext.get("approved_condition", ""),
                "track_a_eligibility": ext.get("track_a_eligibility", "PENDING") or "PENDING",
                "track_b_eligibility": ext.get("track_b_eligibility", "PENDING") or "PENDING",
                "reviewer_justification": ext.get("reviewer_justification", ""),
                "review_status": ext.get("review_status", "PENDING_REVIEW") or "PENDING_REVIEW",
                "updated_at_utc": ext.get("updated_at_utc", ""),
            }
        else:
            review = {
                "visible_organ": "UNKNOWN",
                "non_organ_tags": [],
                "condition_review": "PENDING_EXPERT_REVIEW",
                "approved_decision": "NEEDS_MORE_INFORMATION",
                "approved_new_label": "",
                "approved_condition": "",
                "track_a_eligibility": "PENDING",
                "track_b_eligibility": "PENDING",
                "reviewer_justification": "",
                "review_status": "UNREVIEWED",
                "updated_at_utc": "",
            }

        # Blocking flags computed live from current store state
        cid = base["cluster_id"]
        in_unresolved_cc = False
        if cid in self.cross_class_clusters:
            c_state = clu_map.get(cid, {})
            in_unresolved_cc = c_state.get("cluster_resolution_status", "UNRESOLVED") != "RESOLVED"

        canonical_is_pending = False
        canonical_is_active = False
        canonical_is_excluded = False
        canon_info = None
        if base["canonical_image_id"]:
            canon_id = base["canonical_image_id"]
            c_meta = self.items_by_id[canon_id]
            c_ext = ext_map.get(canon_id, {})
            default_canon_status = (
                "PENDING_REVIEW" if canon_id in self.priority_review_ids else "UNREVIEWED"
            )
            canon_status = c_ext.get("review_status", default_canon_status) or default_canon_status
            canon_dec = c_ext.get("approved_decision", "NEEDS_MORE_INFORMATION") or "NEEDS_MORE_INFORMATION"
            canon_reviewed = (canon_status == "REVIEWED") and (canon_dec != "NEEDS_MORE_INFORMATION")
            canonical_is_excluded = canon_reviewed and (canon_dec == "EXCLUDE")
            canonical_is_pending = (c_meta["phase4_decision"] == "NEEDS_MANUAL_REVIEW") and (not canon_reviewed)
            canonical_is_active = (not canonical_is_pending) and (not canonical_is_excluded)
            canon_info = {
                "image_id": canon_id,
                "filename": c_meta["filename"],
                "original_label": c_meta["original_label"],
                "original_split": c_meta["original_split"],
                "source": c_meta["source"],
                "phase4_decision": c_meta["phase4_decision"],
                "review_status": canon_status,
                "approved_decision": canon_dec,
                "canonical_is_pending": canonical_is_pending,
                "canonical_is_active": canonical_is_active,
                "canonical_is_excluded": canonical_is_excluded,
            }

        def _is_human_active(other_id: str) -> bool:
            o_ext = ext_map.get(other_id, {})
            return (
                o_ext.get("review_status") == "REVIEWED"
                and o_ext.get("approved_decision") in {"KEEP", "RECLASSIFY"}
            )

        active_rescued_siblings = (
            [
                sid
                for sid in self.dependents_by_canonical.get(base["canonical_image_id"], [])
                if sid != image_id and _is_human_active(sid)
            ]
            if base["canonical_image_id"]
            else []
        )
        active_rescued_dependents = [
            did
            for did in self.dependents_by_canonical.get(image_id, [])
            if _is_human_active(did)
        ]

        base["review"] = review
        base["blocks"] = {
            "in_unresolved_cross_class_cluster": in_unresolved_cc,
            "has_unresolved_canonical_dependency": canonical_is_pending,
            "canonical_is_pending": canonical_is_pending,
            "canonical_is_active": canonical_is_active,
            "canonical_is_excluded": canonical_is_excluded,
            "active_rescued_siblings": active_rescued_siblings,
            "active_rescued_dependents": active_rescued_dependents,
            "watermark_flagged": bool(base["watermark_flag"]),
        }
        base["canonical_reference"] = canon_info
        if include_partners:
            partners_enriched = []
            for p in self.partners_by_id.get(image_id, [])[:12]:
                p_meta = self.items_by_id[p["partner_id"]]
                partners_enriched.append(
                    {
                        **p,
                        "partner_filename": p_meta["filename"],
                        "partner_label": p_meta["original_label"],
                        "partner_split": p_meta["original_split"],
                        "partner_source": p_meta["source"],
                        "partner_size": f"{p_meta['width']}x{p_meta['height']}",
                    }
                )
            base["similarity_partners"] = partners_enriched
        return base

    def get_dashboard_stats(self) -> dict[str, Any]:
        ext_map, clu_map = self._current_maps()
        total_images = len(self.items_by_id)
        priority_total = len(self.priority_review_ids)

        reviewed_priority = 0
        pending_priority = 0
        reclassified_count = 0
        human_excluded_count = 0
        track_a_approved = 0
        track_b_approved = 0
        canonical_unresolved = 0

        for img_id, meta in self.items_by_id.items():
            ext = ext_map.get(img_id)
            if ext:
                is_rev = ext.get("review_status") == "REVIEWED"
                dec = ext.get("approved_decision", "NEEDS_MORE_INFORMATION")
                if img_id in self.priority_review_ids:
                    if is_rev:
                        reviewed_priority += 1
                    else:
                        pending_priority += 1
                if dec == "RECLASSIFY":
                    reclassified_count += 1
                if dec == "EXCLUDE":
                    human_excluded_count += 1
                if ext.get("track_a_eligibility") == "APPROVE":
                    track_a_approved += 1
                if ext.get("track_b_eligibility") == "APPROVE":
                    track_b_approved += 1
            elif img_id in self.priority_review_ids:
                pending_priority += 1

            if img_id in self.canonical_dep_ids:
                canon_id = meta["canonical_image_id"]
                c_ext = ext_map.get(canon_id, {})
                if c_ext.get("review_status") != "REVIEWED" or c_ext.get("approved_decision", "NEEDS_MORE_INFORMATION") == "NEEDS_MORE_INFORMATION":
                    canonical_unresolved += 1

        phase4_excluded = sum(
            1 for v in self.items_by_id.values() if v["phase4_decision"] == "EXCLUDE"
        )
        cc_total = len(self.cross_class_clusters)
        cc_cross_split = sum(1 for c in self.cross_class_clusters.values() if c["is_cross_split"])
        cc_resolved = sum(
            1 for cid in self.cross_class_clusters if clu_map.get(cid, {}).get("cluster_resolution_status") == "RESOLVED"
        )

        def _group_prog(ids: set[str]) -> dict[str, int]:
            done = sum(1 for i in ids if ext_map.get(i, {}).get("review_status") == "REVIEWED")
            return {"reviewed": done, "total": len(ids)}

        state = self.store.get_state()
        return {
            "total_classification_images": total_images,
            "priority_review_total": priority_total,
            "reviewed_priority": reviewed_priority,
            "pending_priority": pending_priority,
            "phase4_mono_class_excluded": phase4_excluded,
            "human_excluded_count": human_excluded_count,
            "reclassified_count": reclassified_count,
            "cross_class_clusters_total": cc_total,
            "cross_class_clusters_cross_split": cc_cross_split,
            "cross_class_clusters_resolved": cc_resolved,
            "cross_class_clusters_unresolved": cc_total - cc_resolved,
            "canonical_dependencies_total": len(self.canonical_dep_ids),
            "canonical_dependencies_unresolved": canonical_unresolved,
            "watermarked_flagged_total": len(self.watermarks),
            "track_a_approved": track_a_approved,
            "track_b_approved": track_b_approved,
            "progress": {
                "group_a_clusters": {"reviewed": cc_resolved, "total": cc_total},
                "group_a_images": _group_prog(self.cross_class_member_ids),
                "group_b_antracnosis": _group_prog(self.group_b_ids),
                "group_c_tuberculosis": _group_prog(self.group_c_ids),
                "group_d_other": _group_prog(self.group_d_ids),
                "canonical_dependencies": {
                    "reviewed": len(self.canonical_dep_ids) - canonical_unresolved,
                    "total": len(self.canonical_dep_ids),
                },
            },
            "meta": {
                "classes": EXPECTED_CLASSES,
                "sources": self.sources_list,
                "group_d_subtypes": sorted({v for v in self.gd_subtype_by_path.values() if v}),
            },
            "session_state": state,
        }

    def list_images(
        self,
        section: str = "all_images",
        original_label: str = "",
        original_split: str = "",
        source: str = "",
        visible_organ: str = "",
        review_status: str = "",
        cluster_id: str = "",
        approved_decision: str = "",
        track_a: str = "",
        track_b: str = "",
        group_d_subtype: str = "",
        shortcut_flag: str = "",
        search: str = "",
        page: int = 1,
        page_size: int = 24,
    ) -> dict[str, Any]:
        ext_map, clu_map = self._current_maps()
        if section == "group_a":
            pool = sorted(self.cross_class_member_ids)
        elif section == "group_b":
            pool = sorted(self.group_b_ids)
        elif section == "group_c":
            pool = sorted(self.group_c_ids)
        elif section == "group_d":
            pool = sorted(self.group_d_ids)
        elif section == "canonical_dependencies":
            pool = sorted(self.canonical_dep_ids)
        elif section == "priority":
            pool = sorted(self.priority_review_ids)
        else:
            pool = self.ordered_ids

        q = search.strip().lower()
        filtered: list[dict[str, Any]] = []
        for img_id in pool:
            meta = self.items_by_id[img_id]
            if original_label and meta["original_label"] != original_label:
                continue
            if original_split and meta["original_split"] != original_split:
                continue
            if source and meta["source"] != source:
                continue
            if cluster_id and meta["cluster_id"] != cluster_id:
                continue
            if group_d_subtype and meta["group_d_subtype"] != group_d_subtype:
                continue
            if shortcut_flag == "224x224" and not meta["is_native_224"]:
                continue
            if shortcut_flag == "RGBA" and not meta["is_rgba"]:
                continue
            if shortcut_flag == "WATERMARK" and not meta["watermark_flag"]:
                continue
            if q and (q not in meta["filename"].lower() and q not in img_id.lower()):
                continue

            merged = self._merged_item(img_id, ext_map, clu_map, include_partners=False)
            rev = merged["review"]
            if visible_organ and rev["visible_organ"] != visible_organ:
                continue
            if review_status == "PENDING" and rev["review_status"] == "REVIEWED":
                continue
            if review_status == "REVIEWED" and rev["review_status"] != "REVIEWED":
                continue
            if approved_decision and rev["approved_decision"] != approved_decision:
                continue
            if track_a and rev["track_a_eligibility"] != track_a:
                continue
            if track_b and rev["track_b_eligibility"] != track_b:
                continue
            filtered.append(merged)

        page_size = max(1, min(int(page_size), 100))
        total = len(filtered)
        total_pages = max(1, math.ceil(total / page_size))
        page = max(1, min(int(page), total_pages))
        start = (page - 1) * page_size
        return {
            "section": section,
            "page": page,
            "page_size": page_size,
            "total": total,
            "total_pages": total_pages,
            "items": filtered[start : start + page_size],
        }

    def get_image_detail(self, image_id: str) -> dict[str, Any] | None:
        if not image_id or not _IMAGE_ID_RE.match(image_id) or image_id not in self.items_by_id:
            return None
        ext_map, clu_map = self._current_maps()
        return self._merged_item(image_id, ext_map, clu_map, include_partners=True)

    def submit_image_decision(
        self,
        image_id: str,
        payload: ImageDecisionPayload,
    ) -> tuple[bool, list[str], dict[str, Any] | None]:
        detail = self.get_image_detail(image_id)
        if detail is None:
            return False, [f"Image introuvable : {image_id}"], None

        canon_ref = detail.get("canonical_reference")
        context = {
            "original_label": detail["original_label"],
            "original_split": detail["original_split"],
            "cluster_id": detail["cluster_id"],
            "canonical_image_id": detail["canonical_image_id"],
            "canonical_split": canon_ref["original_split"] if canon_ref else "",
            "watermark_flag": detail["watermark_flag"],
            "in_unresolved_cross_class_cluster": detail["blocks"]["in_unresolved_cross_class_cluster"],
            "has_unresolved_canonical_dependency": detail["blocks"]["has_unresolved_canonical_dependency"],
            "canonical_is_pending": detail["blocks"]["canonical_is_pending"],
            "canonical_is_active": detail["blocks"]["canonical_is_active"],
            "canonical_is_excluded": detail["blocks"]["canonical_is_excluded"],
            "active_rescued_siblings": detail["blocks"]["active_rescued_siblings"],
            "active_rescued_dependents": detail["blocks"]["active_rescued_dependents"],
        }
        errors, approved_condition = validate_image_decision(payload, context)
        if errors:
            return False, errors, None

        tags = sorted({t.strip().upper() for t in payload.non_organ_tags if t and t.strip()})
        new_review_status = (
            "PENDING_REVIEW"
            if payload.approved_decision == "NEEDS_MORE_INFORMATION"
            else "REVIEWED"
        )
        ext_updates = {
            "visible_organ": payload.visible_organ,
            "non_organ_tags": ";".join(tags),
            "condition_review": payload.condition_review,
            "approved_decision": payload.approved_decision,
            "approved_condition": approved_condition,
            "track_a_eligibility": payload.track_a_eligibility,
            "track_b_eligibility": payload.track_b_eligibility,
            "reviewer_justification": payload.reviewer_justification.strip(),
            "review_status": new_review_status,
        }
        mrd_updates = {
            "approved_decision": payload.approved_decision,
            "approved_new_label": (
                payload.approved_new_label.strip()
                if payload.approved_decision == "RECLASSIFY"
                else ""
            ),
            "reviewer_notes": payload.reviewer_justification.strip(),
            "review_status": new_review_status,
        }
        self.store.save_image_decision(detail, ext_updates, mrd_updates)
        self.store.update_state({"last_image_id": image_id})
        updated = self.get_image_detail(image_id)
        return True, [], updated

    def list_clusters(
        self,
        resolution_status: str = "",
        cross_split_only: bool = False,
        search: str = "",
        page: int = 1,
        page_size: int = 20,
    ) -> dict[str, Any]:
        _, clu_map = self._current_maps()
        q = search.strip().lower()
        rows: list[dict[str, Any]] = []
        for cid in self.cluster_ids_ordered:
            c = self.cross_class_clusters[cid]
            cs = clu_map.get(cid, {})
            status = cs.get("cluster_resolution_status", "UNRESOLVED")
            if resolution_status and status != resolution_status:
                continue
            if cross_split_only and not c["is_cross_split"]:
                continue
            if q and (
                q not in cid.lower()
                and not any(q in m.lower() for m in c["member_ids"])
                and not any(q in cls.lower() for cls in c["classes"])
            ):
                continue
            rows.append(
                {
                    "cluster_id": cid,
                    "cluster_size": c["cluster_size"],
                    "is_cross_split": c["is_cross_split"],
                    "is_transitive_non_clique": c["is_transitive_non_clique"],
                    "classes": c["classes"],
                    "splits": c["splits"],
                    "cluster_resolution_status": status,
                    "cluster_decision": cs.get("cluster_decision", "PENDING"),
                    "updated_at_utc": cs.get("updated_at_utc", ""),
                }
            )
        page_size = max(1, min(int(page_size), 100))
        total = len(rows)
        total_pages = max(1, math.ceil(total / page_size))
        page = max(1, min(int(page), total_pages))
        start = (page - 1) * page_size
        return {
            "page": page,
            "page_size": page_size,
            "total": total,
            "total_pages": total_pages,
            "items": rows[start : start + page_size],
        }

    def get_cluster_detail(self, cluster_id: str) -> dict[str, Any] | None:
        if not cluster_id or not _CLUSTER_ID_RE.match(cluster_id):
            return None
        c = self.cross_class_clusters.get(cluster_id)
        if c is None:
            return None
        ext_map, clu_map = self._current_maps()
        cs = clu_map.get(cluster_id, {})
        members = [self._merged_item(mid, ext_map, clu_map) for mid in c["member_ids"]]
        return {
            **c,
            "cluster_resolution_status": cs.get("cluster_resolution_status", "UNRESOLVED"),
            "cluster_decision": cs.get("cluster_decision", "PENDING"),
            "reviewer_notes": cs.get("reviewer_notes", ""),
            "updated_at_utc": cs.get("updated_at_utc", ""),
            "members": members,
        }

    def submit_cluster_decision(
        self,
        cluster_id: str,
        payload: ClusterDecisionPayload,
    ) -> tuple[bool, list[str], dict[str, Any] | None]:
        detail = self.get_cluster_detail(cluster_id)
        if detail is None:
            return False, [f"Cluster introuvable : {cluster_id}"], None

        member_states = [
            {
                "image_id": m["image_id"],
                "original_label": m["original_label"],
                "original_split": m["original_split"],
                "approved_decision": m["review"]["approved_decision"],
                "approved_new_label": m["review"]["approved_new_label"],
                "approved_condition": m["review"]["approved_condition"],
                "review_status": m["review"]["review_status"],
            }
            for m in detail["members"]
        ]
        confirmed_pairs = [
            (p["image_id_a"], p["image_id_b"])
            for p in detail["pairs"]
            if p["pair_category"] in _CONFIRMED_CATS
        ]
        errors = validate_cluster_decision(
            payload,
            member_states,
            confirmed_pairs=confirmed_pairs,
        )
        if errors:
            return False, errors, None

        self.store.save_cluster_decision(
            cluster_id=cluster_id,
            resolution_status=payload.cluster_resolution_status,
            cluster_decision=payload.cluster_decision,
            reviewer_notes=payload.reviewer_notes.strip(),
        )
        self.store.update_state({"last_cluster_id": cluster_id})
        return True, [], self.get_cluster_detail(cluster_id)
