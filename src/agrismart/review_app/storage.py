"""Stockage versionné v2 atomique avec sauvegardes et journal JSONL (Phase 4D)."""

from __future__ import annotations

import json
import os
import shutil
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pandas as pd

MRD_V2_COLUMNS = [
    "image_id",
    "filename",
    "original_label",
    "original_split",
    "cluster_id",
    "review_category",
    "review_sheet_page",
    "proposed_decision",
    "approved_decision",
    "approved_new_label",
    "reviewer_notes",
    "review_status",
]

EXT_V2_COLUMNS = [
    "image_id",
    "filename",
    "source_image_path",
    "original_label",
    "original_split",
    "cluster_id",
    "visible_organ",
    "non_organ_tags",
    "condition_review",
    "approved_decision",
    "approved_condition",
    "track_a_eligibility",
    "track_b_eligibility",
    "watermark_or_license_flag",
    "canonical_dependency_flag",
    "reviewer_justification",
    "review_status",
    "updated_at_utc",
]

CLUSTER_DEC_COLUMNS = [
    "cluster_id",
    "cluster_resolution_status",
    "cluster_decision",
    "reviewer_notes",
    "updated_at_utc",
]


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def _atomic_write_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f".{path.name}.tmp")
    tmp.write_text(text, encoding="utf-8")
    os.replace(tmp, path)


def _atomic_write_csv(path: Path, df: pd.DataFrame, columns: list[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f".{path.name}.tmp")
    df.reindex(columns=columns).to_csv(tmp, index=False, encoding="utf-8")
    os.replace(tmp, path)


class HumanReviewStore:
    """Gestionnaire thread-safe et atomique de `reports/curation/human_review_v2/`."""

    def __init__(self, project_root: Path, store_dir: Path | None = None) -> None:
        self.project_root = project_root.resolve()
        self.store_dir = (
            store_dir.resolve()
            if store_dir is not None
            else (self.project_root / "reports" / "curation" / "human_review_v2")
        )
        self.backups_dir = self.store_dir / "backups"
        self.mrd_v2_path = self.store_dir / "manual_review_decisions_v2.csv"
        self.ext_v2_path = self.store_dir / "dual_track_review_extension_v2.csv"
        self.cluster_v2_path = self.store_dir / "cluster_review_decisions.csv"
        self.audit_log_path = self.store_dir / "review_audit_log.jsonl"
        self.state_path = self.store_dir / "review_state.json"
        self._lock = threading.Lock()
        self._ensure_initialized()

    def _ensure_initialized(self) -> None:
        with self._lock:
            self.store_dir.mkdir(parents=True, exist_ok=True)
            self.backups_dir.mkdir(parents=True, exist_ok=True)

            if not self.mrd_v2_path.is_file():
                src_mrd = self.project_root / "reports" / "curation" / "manual_review_decisions.csv"
                df_mrd = pd.read_csv(src_mrd, dtype=str, keep_default_na=False)
                _atomic_write_csv(self.mrd_v2_path, df_mrd, MRD_V2_COLUMNS)

            if not self.ext_v2_path.is_file():
                src_ext = self.project_root / "reports" / "curation" / "dual_track_review_extension.csv"
                df_ext_src = pd.read_csv(src_ext, dtype=str, keep_default_na=False)
                rows = []
                for _, r in df_ext_src.iterrows():
                    rows.append(
                        {
                            "image_id": r["image_id"],
                            "filename": r["filename"],
                            "source_image_path": r["source_image_path"],
                            "original_label": r["original_label"],
                            "original_split": r["original_split"],
                            "cluster_id": r["cluster_id"],
                            "visible_organ": r["approved_organ"] or "UNKNOWN",
                            "non_organ_tags": "",
                            "condition_review": "PENDING_EXPERT_REVIEW",
                            "approved_decision": "NEEDS_MORE_INFORMATION",
                            "approved_condition": "",
                            "track_a_eligibility": "PENDING",
                            "track_b_eligibility": "PENDING",
                            "watermark_or_license_flag": r["watermark_or_license_flag"],
                            "canonical_dependency_flag": r["canonical_dependency_flag"],
                            "reviewer_justification": r["reviewer_justification"],
                            "review_status": "PENDING_REVIEW",
                            "updated_at_utc": "",
                        }
                    )
                _atomic_write_csv(self.ext_v2_path, pd.DataFrame(rows), EXT_V2_COLUMNS)

            if not self.cluster_v2_path.is_file():
                src_clu = (
                    self.project_root
                    / "reports"
                    / "curation"
                    / "near_duplicate_review"
                    / "duplicate_clusters.csv"
                )
                df_clu = pd.read_csv(src_clu)
                cc = df_clu[df_clu["is_cross_class"]].sort_values("cluster_id")
                clu_rows = [
                    {
                        "cluster_id": str(r["cluster_id"]),
                        "cluster_resolution_status": "UNRESOLVED",
                        "cluster_decision": "PENDING",
                        "reviewer_notes": "",
                        "updated_at_utc": "",
                    }
                    for _, r in cc.iterrows()
                ]
                _atomic_write_csv(
                    self.cluster_v2_path, pd.DataFrame(clu_rows), CLUSTER_DEC_COLUMNS
                )

            if not self.audit_log_path.is_file():
                self.audit_log_path.write_text("", encoding="utf-8")

            if not self.state_path.is_file():
                init_state = {
                    "schema_version": "2.0",
                    "active_section": "dashboard",
                    "last_image_id": "",
                    "last_cluster_id": "",
                    "filters": {},
                    "updated_at_utc": utc_now_iso(),
                }
                _atomic_write_text(self.state_path, json.dumps(init_state, indent=2))

    def _backup_file(self, path: Path, max_backups: int = 15) -> None:
        if not path.is_file():
            return
        stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S_%fZ")
        dest = self.backups_dir / f"{path.stem}__{stamp}{path.suffix}"
        shutil.copy2(path, dest)
        # Keep only the latest `max_backups` snapshots per base file stem.
        existing = sorted(self.backups_dir.glob(f"{path.stem}__*{path.suffix}"))
        for old in existing[:-max_backups]:
            try:
                old.unlink()
            except OSError:
                pass

    def _append_audit_log(
        self,
        action_type: str,
        target_id: str,
        previous_state: dict[str, Any],
        new_state: dict[str, Any],
        reviewer_justification: str,
    ) -> None:
        entry = {
            "timestamp_utc": utc_now_iso(),
            "action_type": action_type,
            "target_id": target_id,
            "previous_state": previous_state,
            "new_state": new_state,
            "reviewer_justification": reviewer_justification,
        }
        with self.audit_log_path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(entry, ensure_ascii=False) + "\n")

    def load_tables(self) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
        with self._lock:
            mrd = pd.read_csv(self.mrd_v2_path, dtype=str, keep_default_na=False)
            ext = pd.read_csv(self.ext_v2_path, dtype=str, keep_default_na=False)
            clu = pd.read_csv(self.cluster_v2_path, dtype=str, keep_default_na=False)
            return mrd, ext, clu

    def save_image_decision(
        self,
        image_meta: dict[str, Any],
        ext_updates: dict[str, str],
        mrd_updates: dict[str, str],
    ) -> dict[str, Any]:
        """Persiste atomiquement la décision d'une image dans les CSV v2 et journalise."""
        image_id = str(image_meta["image_id"])
        now = utc_now_iso()

        with self._lock:
            mrd = pd.read_csv(self.mrd_v2_path, dtype=str, keep_default_na=False)
            ext = pd.read_csv(self.ext_v2_path, dtype=str, keep_default_na=False)

            prev_state: dict[str, Any] = {}
            ext_mask = ext["image_id"] == image_id
            if ext_mask.any():
                idx = ext.index[ext_mask][0]
                prev_state = ext.loc[idx].to_dict()
                for k, v in ext_updates.items():
                    ext.at[idx, k] = str(v)
                ext.at[idx, "updated_at_utc"] = now
                new_ext_state = ext.loc[idx].to_dict()
            else:
                new_ext_state = {
                    "image_id": image_id,
                    "filename": str(image_meta["filename"]),
                    "source_image_path": str(image_meta["source_image_path"]),
                    "original_label": str(image_meta["original_label"]),
                    "original_split": str(image_meta["original_split"]),
                    "cluster_id": str(image_meta.get("cluster_id", "")),
                    "watermark_or_license_flag": str(image_meta.get("watermark_flag", "")),
                    "canonical_dependency_flag": str(image_meta.get("canonical_dependency_flag", False)),
                    "updated_at_utc": now,
                    **{k: str(v) for k, v in ext_updates.items()},
                }
                ext = pd.concat([ext, pd.DataFrame([new_ext_state])], ignore_index=True)

            mrd_mask = mrd["image_id"] == image_id
            if mrd_mask.any():
                m_idx = mrd.index[mrd_mask][0]
                for k, v in mrd_updates.items():
                    mrd.at[m_idx, k] = str(v)
            else:
                new_mrd_row = {
                    "image_id": image_id,
                    "filename": str(image_meta["filename"]),
                    "original_label": str(image_meta["original_label"]),
                    "original_split": str(image_meta["original_split"]),
                    "cluster_id": str(image_meta.get("cluster_id", "")),
                    "review_category": "all_images_manual_inspection",
                    "review_sheet_page": "",
                    "proposed_decision": str(image_meta.get("phase4_decision", "")),
                    **{k: str(v) for k, v in mrd_updates.items()},
                }
                mrd = pd.concat([mrd, pd.DataFrame([new_mrd_row])], ignore_index=True)

            self._backup_file(self.ext_v2_path)
            self._backup_file(self.mrd_v2_path)
            _atomic_write_csv(self.ext_v2_path, ext, EXT_V2_COLUMNS)
            _atomic_write_csv(self.mrd_v2_path, mrd, MRD_V2_COLUMNS)
            self._append_audit_log(
                action_type="IMAGE_DECISION_SAVED",
                target_id=image_id,
                previous_state=prev_state,
                new_state=new_ext_state,
                reviewer_justification=str(ext_updates.get("reviewer_justification", "")),
            )
            return new_ext_state

    def save_cluster_decision(
        self,
        cluster_id: str,
        resolution_status: str,
        cluster_decision: str,
        reviewer_notes: str,
    ) -> dict[str, Any]:
        """Persiste atomiquement la décision d'un cluster inter-classes."""
        now = utc_now_iso()
        with self._lock:
            clu = pd.read_csv(self.cluster_v2_path, dtype=str, keep_default_na=False)
            mask = clu["cluster_id"] == cluster_id
            if not mask.any():
                raise KeyError(f"Cluster introuvable : {cluster_id}")
            idx = clu.index[mask][0]
            prev_state = clu.loc[idx].to_dict()
            clu.at[idx, "cluster_resolution_status"] = resolution_status
            clu.at[idx, "cluster_decision"] = cluster_decision
            clu.at[idx, "reviewer_notes"] = reviewer_notes
            clu.at[idx, "updated_at_utc"] = now
            new_state = clu.loc[idx].to_dict()

            self._backup_file(self.cluster_v2_path)
            _atomic_write_csv(self.cluster_v2_path, clu, CLUSTER_DEC_COLUMNS)
            self._append_audit_log(
                action_type="CLUSTER_DECISION_SAVED",
                target_id=cluster_id,
                previous_state=prev_state,
                new_state=new_state,
                reviewer_justification=reviewer_notes,
            )
            return new_state

    def get_state(self) -> dict[str, Any]:
        with self._lock:
            return json.loads(self.state_path.read_text(encoding="utf-8"))

    def update_state(self, updates: dict[str, Any]) -> dict[str, Any]:
        with self._lock:
            current = json.loads(self.state_path.read_text(encoding="utf-8"))
            current.update(updates)
            current["updated_at_utc"] = utc_now_iso()
            _atomic_write_text(self.state_path, json.dumps(current, indent=2, ensure_ascii=False))
            return current
