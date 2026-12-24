"""Tests automatisés Phase 4D — Interface locale de revue humaine (ASGI in-process)."""

from __future__ import annotations

import asyncio
import hashlib
import json
import sys
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parent.parent
SRC_DIR = PROJECT_ROOT / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from agrismart.review_app import create_app


def _sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _asgi_request(
    app: Any,
    method: str,
    target: str,
    json_body: dict[str, Any] | None = None,
) -> tuple[int, dict[str, str], bytes]:
    """Helper ASGI minimal en stdlib (aucune dépendance httpx requise)."""
    parsed = urlsplit(target)
    body_bytes = json.dumps(json_body).encode("utf-8") if json_body is not None else b""
    headers = [(b"host", b"127.0.0.1:8000")]
    if json_body is not None:
        headers.append((b"content-type", b"application/json"))
        headers.append((b"content-length", str(len(body_bytes)).encode("ascii")))

    scope = {
        "type": "http",
        "asgi": {"version": "3.0"},
        "http_version": "1.1",
        "method": method.upper(),
        "scheme": "http",
        "path": parsed.path,
        "raw_path": parsed.path.encode("utf-8"),
        "query_string": parsed.query.encode("utf-8"),
        "headers": headers,
        "server": ("127.0.0.1", 8000),
        "client": ("127.0.0.1", 50000),
    }

    sent_request = False
    status_code = 500
    resp_headers: dict[str, str] = {}
    chunks: list[bytes] = []

    async def _run() -> None:
        nonlocal sent_request, status_code
        done = asyncio.Event()

        async def receive() -> dict[str, Any]:
            nonlocal sent_request
            if not sent_request:
                sent_request = True
                return {"type": "http.request", "body": body_bytes, "more_body": False}
            await done.wait()
            return {"type": "http.disconnect"}

        async def send(message: dict[str, Any]) -> None:
            nonlocal status_code
            if message["type"] == "http.response.start":
                status_code = int(message["status"])
                for k, v in message.get("headers", []):
                    resp_headers[k.decode("latin1").lower()] = v.decode("latin1")
            elif message["type"] == "http.response.body":
                chunks.append(message.get("body", b""))
                if not message.get("more_body", False):
                    done.set()

        await app(scope, receive, send)

    asyncio.run(_run())
    return status_code, resp_headers, b"".join(chunks)


def _find_sample_ids(app: Any) -> dict[str, str]:
    svc = app.state.review_service
    clean_leaf_id = next(
        img_id
        for img_id, meta in svc.items_by_id.items()
        if meta["phase4_decision"] == "KEEP"
        and meta["original_label"] == "sano"
        and not meta["watermark_flag"]
        and not meta["canonical_dependency_flag"]
        and meta["cluster_id"] not in svc.cross_class_clusters
    )
    ant_id = next(
        img_id
        for img_id in sorted(svc.group_b_ids)
        if svc.items_by_id[img_id]["phase4_decision"] != "EXCLUDE"
        and not svc.items_by_id[img_id]["watermark_flag"]
        and not svc.items_by_id[img_id]["canonical_dependency_flag"]
        and not svc.items_by_id[img_id]["canonical_image_id"]
        and svc.items_by_id[img_id]["cluster_id"] not in svc.cross_class_clusters
    )
    cc_id = next(iter(sorted(svc.cross_class_member_ids)))
    canon_dep_id = next(iter(sorted(svc.canonical_dep_ids)))
    wm_id = next(
        img_id for img_id, meta in svc.items_by_id.items() if meta["watermark_flag"]
    )
    return {
        "clean_leaf": clean_leaf_id,
        "antracnosis": ant_id,
        "cross_class": cc_id,
        "canonical_dep": canon_dep_id,
        "watermarked": wm_id,
    }


def test_startup_offline_assets_and_dashboard_zero_approved(tmp_path: Path) -> None:
    """Vérifie démarrage, absence de CDN externes et compteurs initiaux Track A/B = 0."""
    app = create_app(project_root=PROJECT_ROOT, store_dir=tmp_path / "hr_v2")

    st, _, html_bytes = _asgi_request(app, "GET", "/")
    assert st == 200
    html = html_bytes.decode("utf-8")
    assert "AgriSmart AI" in html
    assert "http://" not in html and "https://" not in html

    for asset in ("styles.css", "app.js"):
        content = (PROJECT_ROOT / "src" / "agrismart" / "review_app" / "static" / ("css" if asset.endswith(".css") else "js") / asset).read_text(encoding="utf-8")
        assert "http://" not in content and "https://" not in content

    st_d, _, dash_bytes = _asgi_request(app, "GET", "/api/dashboard")
    assert st_d == 200
    dash = json.loads(dash_bytes.decode("utf-8"))
    assert dash["total_classification_images"] == 12157
    assert dash["priority_review_total"] == 1840
    assert dash["cross_class_clusters_total"] == 268
    assert dash["cross_class_clusters_cross_split"] == 121
    assert dash["canonical_dependencies_total"] == 118
    assert dash["watermarked_flagged_total"] == 2
    assert dash["track_a_approved"] == 0
    assert dash["track_b_approved"] == 0


def test_image_serving_invalid_id_and_path_traversal(tmp_path: Path) -> None:
    """Vérifie lecture par image_id de confiance, 404 et blocage de traversée."""
    app = create_app(project_root=PROJECT_ROOT, store_dir=tmp_path / "hr_v2")
    ids = _find_sample_ids(app)

    st, hdrs, raw = _asgi_request(app, "GET", f"/api/images/{ids['clean_leaf']}/raw")
    assert st == 200
    assert len(raw) > 500
    assert hdrs.get("x-content-type-options") == "nosniff"

    # ID invalide
    st_bad, _, _ = _asgi_request(app, "GET", "/api/images/REV_9999/raw")
    assert st_bad == 404

    # Tentatives de path traversal
    for malicious in (
        "/api/images/..%2f..%2f.env/raw",
        "/api/images/..\\..\\README.md/raw",
        "/api/images/C:%5CWindows%5Cwin.ini/raw",
    ):
        st_m, _, _ = _asgi_request(app, "GET", malicious)
        assert st_m in {400, 404}

    assert app.state.review_service.resolve_trusted_image_path("../../README.md") is None


def test_validation_rules_immutability_tracks_conflicts_deps_and_watermarks(tmp_path: Path) -> None:
    """Vérifie toutes les règles de validation backend indépendantes du navigateur."""
    app = create_app(project_root=PROJECT_ROOT, store_dir=tmp_path / "hr_v2")
    ids = _find_sample_ids(app)
    svc = app.state.review_service
    clean_meta = svc.items_by_id[ids["clean_leaf"]]

    # 1. Immutabilité de original_label et original_split
    st, _, body = _asgi_request(app, "POST", f"/api/images/{ids['clean_leaf']}/decision", {
        "original_label": "repilo",
        "original_split": clean_meta["original_split"],
        "visible_organ": "LEAF",
        "condition_review": "CONFIRMED",
        "approved_decision": "KEEP",
        "track_a_eligibility": "APPROVE",
        "track_b_eligibility": "APPROVE",
        "reviewer_justification": "test",
    })
    assert st == 422 and "Immutabilité" in body.decode("utf-8")

    st, _, body = _asgi_request(app, "POST", f"/api/images/{ids['clean_leaf']}/decision", {
        "original_label": clean_meta["original_label"],
        "original_split": "val" if clean_meta["original_split"] != "val" else "test",
        "visible_organ": "LEAF",
        "condition_review": "CONFIRMED",
        "approved_decision": "KEEP",
        "track_a_eligibility": "APPROVE",
        "track_b_eligibility": "APPROVE",
        "reviewer_justification": "test",
    })
    assert st == 422 and "Immutabilité" in body.decode("utf-8")

    # 2. RECLASSIFY sans nouveau label / justification -> 422
    st, _, _ = _asgi_request(app, "POST", f"/api/images/{ids['clean_leaf']}/decision", {
        "visible_organ": "LEAF",
        "condition_review": "CONFIRMED",
        "approved_decision": "RECLASSIFY",
        "approved_new_label": "",
        "reviewer_justification": "",
    })
    assert st == 422

    # 3. EXCLUDE sans raison ou avec APPROVE -> 422
    st, _, _ = _asgi_request(app, "POST", f"/api/images/{ids['clean_leaf']}/decision", {
        "visible_organ": "LEAF",
        "approved_decision": "EXCLUDE",
        "track_a_eligibility": "APPROVE",
        "track_b_eligibility": "REJECT",
        "reviewer_justification": "",
    })
    assert st == 422

    # 4. Track A rejette UNKNOWN, FRUIT, BRANCH, TRUNK, MULTIPLE
    for bad_organ in ("UNKNOWN", "FRUIT", "BRANCH", "TRUNK", "MULTIPLE"):
        st, _, _ = _asgi_request(app, "POST", f"/api/images/{ids['clean_leaf']}/decision", {
            "visible_organ": bad_organ,
            "condition_review": "CONFIRMED",
            "approved_decision": "KEEP",
            "track_a_eligibility": "APPROVE",
            "track_b_eligibility": "PENDING",
            "reviewer_justification": "Checking organ rules",
        })
        assert st == 422

    # 5. Track B rejette UNKNOWN et condition_review UNCERTAIN
    st, _, _ = _asgi_request(app, "POST", f"/api/images/{ids['antracnosis']}/decision", {
        "visible_organ": "FRUIT",
        "condition_review": "UNCERTAIN",
        "approved_decision": "KEEP",
        "track_a_eligibility": "REJECT",
        "track_b_eligibility": "APPROVE",
        "reviewer_justification": "Trying to approve uncertain",
    })
    assert st == 422

    # 6. Track B autorise FRUIT + CONFIRMED + justification sur image débloquée
    st, _, _ = _asgi_request(app, "POST", f"/api/images/{ids['antracnosis']}/decision", {
        "visible_organ": "FRUIT",
        "condition_review": "CONFIRMED",
        "approved_decision": "KEEP",
        "track_a_eligibility": "REJECT",
        "track_b_eligibility": "APPROVE",
        "reviewer_justification": "Verified olive fruit with confirmed lesion (isolated test store)",
    })
    assert st == 200

    # 7. Blocage cluster inter-classes non résolu
    st, _, body = _asgi_request(app, "POST", f"/api/images/{ids['cross_class']}/decision", {
        "visible_organ": "LEAF",
        "condition_review": "CONFIRMED",
        "approved_decision": "KEEP",
        "track_a_eligibility": "APPROVE",
        "track_b_eligibility": "APPROVE",
        "reviewer_justification": "Should be blocked by unresolved conflict cluster",
    })
    assert st == 422 and "Cluster inter-classes" in body.decode("utf-8")

    # 8. Blocage dépendance canonique non résolue
    st, _, body = _asgi_request(app, "POST", f"/api/images/{ids['canonical_dep']}/decision", {
        "visible_organ": "LEAF",
        "condition_review": "CONFIRMED",
        "approved_decision": "KEEP",
        "track_a_eligibility": "APPROVE",
        "track_b_eligibility": "APPROVE",
        "reviewer_justification": "Should be blocked by canonical dependency",
    })
    assert st == 422 and "Dépendance canonique" in body.decode("utf-8")

    # 9. Blocage image filigranée (shutterstock / alamy) et tag WATERMARKED
    st, _, body = _asgi_request(app, "POST", f"/api/images/{ids['watermarked']}/decision", {
        "visible_organ": "BRANCH",
        "condition_review": "CONFIRMED",
        "approved_decision": "KEEP",
        "track_a_eligibility": "REJECT",
        "track_b_eligibility": "APPROVE",
        "reviewer_justification": "Should be blocked by watermark flag",
    })
    assert st == 422 and "filigranée" in body.decode("utf-8")

    st, _, body = _asgi_request(app, "POST", f"/api/images/{ids['clean_leaf']}/decision", {
        "visible_organ": "LEAF",
        "non_organ_tags": ["WATERMARKED"],
        "condition_review": "CONFIRMED",
        "approved_decision": "KEEP",
        "track_a_eligibility": "APPROVE",
        "track_b_eligibility": "APPROVE",
        "reviewer_justification": "Tagged watermarked",
    })
    assert st == 422


def test_atomic_persistence_audit_log_resume_and_immutability(tmp_path: Path) -> None:
    """Vérifie persistance v2, journal JSONL, reprise de session et préservation 4B/4C."""
    mrd_orig = PROJECT_ROOT / "reports" / "curation" / "manual_review_decisions.csv"
    ext_orig = PROJECT_ROOT / "reports" / "curation" / "dual_track_review_extension.csv"
    sha_mrd_before = _sha256_file(mrd_orig)
    sha_ext_before = _sha256_file(ext_orig)

    store_dir = tmp_path / "human_review_v2"
    app = create_app(project_root=PROJECT_ROOT, store_dir=store_dir)
    ids = _find_sample_ids(app)

    # Sauvegarde valide Track A + B sur une image feuille propre débloquée
    st, _, body = _asgi_request(app, "POST", f"/api/images/{ids['clean_leaf']}/decision", {
        "visible_organ": "LEAF",
        "condition_review": "CONFIRMED",
        "approved_decision": "KEEP",
        "track_a_eligibility": "APPROVE",
        "track_b_eligibility": "APPROVE",
        "reviewer_justification": "Test persistence in isolated tmp_path store",
    })
    assert st == 200
    saved = json.loads(body.decode("utf-8"))
    assert saved["ok"] is True
    assert saved["item"]["review"]["approved_condition"] == "sano"

    # Journal append-only JSONL
    log_lines = (store_dir / "review_audit_log.jsonl").read_text(encoding="utf-8").splitlines()
    assert len(log_lines) == 1
    log_entry = json.loads(log_lines[0])
    assert log_entry["target_id"] == ids["clean_leaf"]
    assert log_entry["action_type"] == "IMAGE_DECISION_SAVED"
    assert log_entry["timestamp_utc"].endswith("Z")

    # Dashboard mis à jour dynamiquement dans le store isolé
    _, _, dash_b = _asgi_request(app, "GET", "/api/dashboard")
    dash = json.loads(dash_b.decode("utf-8"))
    assert dash["track_a_approved"] == 1
    assert dash["track_b_approved"] == 1

    # Reprise de session
    st_s, _, _ = _asgi_request(app, "POST", "/api/state", {
        "active_section": "group_b",
        "last_image_id": ids["antracnosis"],
        "last_cluster_id": "",
        "filters": {},
    })
    assert st_s == 200
    _, _, state_b = _asgi_request(app, "GET", "/api/state")
    assert json.loads(state_b.decode("utf-8"))["last_image_id"] == ids["antracnosis"]

    # Sauvegardes créées et artefacts Phase 4B / 4C strictement inchangés
    assert len(list((store_dir / "backups").glob("*.csv"))) >= 2
    assert _sha256_file(mrd_orig) == sha_mrd_before
    assert _sha256_file(ext_orig) == sha_ext_before

    # Vérification : un cluster inter-classes ne peut pas être marqué RESOLVED tant que ses membres sont en attente
    cid = next(iter(app.state.review_service.cluster_ids_ordered))
    st_c, _, _ = _asgi_request(app, "POST", f"/api/clusters/{cid}/decision", {
        "cluster_resolution_status": "RESOLVED",
        "cluster_decision": "SAME_CONDITION",
        "reviewer_notes": "Premature resolve attempt",
    })
    assert st_c == 422

    # Vérification du vrai workspace : les CSV Phase 4B n'ont aucune approbation automatique
    mrd_df = pd.read_csv(mrd_orig)
    assert (mrd_df["approved_decision"] == "NEEDS_MORE_INFORMATION").all()


def test_cluster_different_conditions_and_confirmed_pair_invariant(tmp_path: Path) -> None:
    """Fix 1 : DIFFERENT_CONDITIONS autorisé sur non-doublons confirmés, bloqué sur paire confirmée."""
    from agrismart.review_app.review_service import _CONFIRMED_CATS

    app = create_app(project_root=PROJECT_ROOT, store_dir=tmp_path / "hr_v2_clu")
    svc = app.state.review_service
    clu = svc.get_cluster_detail("CLU_0055")
    assert clu is not None
    assert clu["is_transitive_non_clique"] is True

    member_ids = [m["image_id"] for m in clu["members"]]
    confirmed_edges = [
        (p["image_id_a"], p["image_id_b"])
        for p in clu["pairs"]
        if p["pair_category"] in _CONFIRMED_CATS
    ]
    assert len(confirmed_edges) >= 1

    # Identifier une paire confirmée (c1, c2) et un 3e membre m3 non confirmé-lié à l'un des deux
    c1, c2 = confirmed_edges[0]
    m3 = next(mid for mid in member_ids if mid not in {c1, c2})
    confirmed_set = {tuple(sorted(e)) for e in confirmed_edges}

    def _save_member(img_id: str, dec: str, organ: str = "LEAF", cond: str = "CONFIRMED") -> int:
        payload: dict[str, Any] = {
            "visible_organ": organ,
            "condition_review": cond,
            "approved_decision": dec,
            "track_a_eligibility": "REJECT" if dec == "EXCLUDE" else "PENDING",
            "track_b_eligibility": "REJECT" if dec == "EXCLUDE" else "PENDING",
            "reviewer_justification": f"Isolated cluster test decision {dec} for {img_id}",
        }
        st, _, _ = _asgi_request(app, "POST", f"/api/images/{img_id}/decision", payload)
        return st

    # Cas A (anti-fuite) : garder les deux membres d'une paire confirmée actifs -> RESOLVED doit échouer (422)
    assert _save_member(c1, "KEEP") == 200
    assert _save_member(c2, "KEEP") == 200
    assert _save_member(m3, "EXCLUDE") == 200

    st_fail, _, body_fail = _asgi_request(app, "POST", "/api/clusters/CLU_0055/decision", {
        "cluster_resolution_status": "RESOLVED",
        "cluster_decision": "DIFFERENT_CONDITIONS",
        "reviewer_notes": "Should fail because confirmed duplicate pair stays active",
    })
    assert st_fail == 422
    txt_fail = body_fail.decode("utf-8")
    assert "doublon confirmé" in txt_fail

    # Cas B (valide) : trouver deux membres (keep_a, keep_b) sans arête confirmée entre eux et de classes différentes
    valid_pair = None
    for i in range(len(member_ids)):
        for j in range(i + 1, len(member_ids)):
            a, b = member_ids[i], member_ids[j]
            if tuple(sorted((a, b))) in confirmed_set:
                continue
            if svc.items_by_id[a]["original_label"] != svc.items_by_id[b]["original_label"]:
                valid_pair = (a, b)
                break
        if valid_pair:
            break
    assert valid_pair is not None, "Expected non-confirmed-duplicate cross-class pair in CLU_0055"

    keep_a, keep_b = valid_pair
    for mid in member_ids:
        if mid in {keep_a, keep_b}:
            assert _save_member(mid, "KEEP") == 200
        else:
            assert _save_member(mid, "EXCLUDE") == 200

    # SAME_CONDITION doit toujours refuser les conditions/splits multiples
    st_same, _, _ = _asgi_request(app, "POST", "/api/clusters/CLU_0055/decision", {
        "cluster_resolution_status": "RESOLVED",
        "cluster_decision": "SAME_CONDITION",
        "reviewer_notes": "Should fail under SAME_CONDITION homogeneity rule",
    })
    assert st_same == 422

    # DIFFERENT_CONDITIONS doit réussir (200) car aucun doublon confirmé n'est actif simultanément
    st_ok, _, body_ok = _asgi_request(app, "POST", "/api/clusters/CLU_0055/decision", {
        "cluster_resolution_status": "RESOLVED",
        "cluster_decision": "DIFFERENT_CONDITIONS",
        "reviewer_notes": "Distinct photos linked transitively; confirmed duplicate excluded",
    })
    assert st_ok == 200, body_ok.decode("utf-8")
    assert json.loads(body_ok.decode("utf-8"))["cluster"]["cluster_resolution_status"] == "RESOLVED"


def test_mono_class_duplicate_lock_and_canonical_rescue(tmp_path: Path) -> None:
    """Fix 2 : verrouillage doublon mono-classe et sauvetage canonique après EXCLUDE du canonique."""
    app = create_app(project_root=PROJECT_ROOT, store_dir=tmp_path / "hr_v2_canon")
    svc = app.state.review_service

    # 1. Doublon Phase 4 EXCLUDE dont le canonique est Phase 4 KEEP (actif)
    locked_dup_id = next(
        dep_id
        for dep_id, canon_id in sorted(svc.canonical_ref_by_id.items())
        if svc.items_by_id[canon_id]["phase4_decision"] == "KEEP"
        and svc.items_by_id[dep_id]["cluster_id"] not in svc.cross_class_clusters
        and not svc.items_by_id[dep_id]["watermark_flag"]
    )
    locked_detail = svc.get_image_detail(locked_dup_id)
    assert locked_detail is not None
    assert locked_detail["blocks"]["canonical_is_active"] is True
    assert locked_detail["blocks"]["canonical_is_pending"] is False
    assert locked_detail["blocks"]["canonical_is_excluded"] is False

    # KEEP (même PENDING) doit être refusé (422)
    st_k, _, body_k = _asgi_request(app, "POST", f"/api/images/{locked_dup_id}/decision", {
        "visible_organ": "LEAF",
        "condition_review": "CONFIRMED",
        "approved_decision": "KEEP",
        "track_a_eligibility": "PENDING",
        "track_b_eligibility": "PENDING",
        "reviewer_justification": "Attempting to retain duplicate while canonical is active",
    })
    assert st_k == 422
    assert "verrouillé" in body_k.decode("utf-8")

    # APPROVE doit être refusé (422)
    st_a, _, body_a = _asgi_request(app, "POST", f"/api/images/{locked_dup_id}/decision", {
        "visible_organ": "LEAF",
        "condition_review": "CONFIRMED",
        "approved_decision": "KEEP",
        "track_a_eligibility": "APPROVE",
        "track_b_eligibility": "APPROVE",
        "reviewer_justification": "Attempting to approve duplicate while canonical is active",
    })
    assert st_a == 422
    assert "verrouillé" in body_a.decode("utf-8")

    # EXCLUDE explicite (REJECT/REJECT + justification) doit réussir (200)
    st_ex, _, _ = _asgi_request(app, "POST", f"/api/images/{locked_dup_id}/decision", {
        "visible_organ": "LEAF",
        "condition_review": "PENDING_EXPERT_REVIEW",
        "approved_decision": "EXCLUDE",
        "track_a_eligibility": "REJECT",
        "track_b_eligibility": "REJECT",
        "reviewer_justification": "Confirmed redundant mono-class duplicate",
    })
    assert st_ex == 200

    # 2. Sauvetage canonique : paire de dépendance canonique hors cluster inter-classes / filigrane
    dep_id = next(
        did
        for did in sorted(svc.canonical_dep_ids)
        if did not in svc.cross_class_member_ids
        and not svc.items_by_id[did]["watermark_flag"]
        and not svc.items_by_id[svc.canonical_ref_by_id[did]]["watermark_flag"]
    )
    canon_id = svc.canonical_ref_by_id[dep_id]

    dep_before = svc.get_image_detail(dep_id)
    assert dep_before is not None
    assert dep_before["blocks"]["canonical_is_pending"] is True

    # Tant que canonique est pending, KEEP et APPROVE sont bloqués (422)
    st_p, _, body_p = _asgi_request(app, "POST", f"/api/images/{dep_id}/decision", {
        "visible_organ": "LEAF",
        "condition_review": "CONFIRMED",
        "approved_decision": "KEEP",
        "track_a_eligibility": "PENDING",
        "track_b_eligibility": "PENDING",
        "reviewer_justification": "Should be blocked while canonical is pending",
    })
    assert st_p == 422
    assert "Dépendance canonique" in body_p.decode("utf-8")

    # Exclure explicitement l'image canonique (200)
    st_cx, _, _ = _asgi_request(app, "POST", f"/api/images/{canon_id}/decision", {
        "visible_organ": "UNKNOWN",
        "condition_review": "NOT_ASSESSABLE",
        "approved_decision": "EXCLUDE",
        "track_a_eligibility": "REJECT",
        "track_b_eligibility": "REJECT",
        "reviewer_justification": "Canonical blurry/unusable, rescuing duplicate (isolated test)",
    })
    assert st_cx == 200

    # Vérifier déverrouillage en direct du dépendant
    dep_after = svc.get_image_detail(dep_id)
    assert dep_after is not None
    assert dep_after["blocks"]["canonical_is_excluded"] is True
    assert dep_after["blocks"]["canonical_is_pending"] is False
    assert dep_after["blocks"]["canonical_is_active"] is False

    # Sauvetage canonique valide : KEEP + LEAF + CONFIRMED + APPROVE Track A & B -> 200
    st_rescue, _, body_rescue = _asgi_request(app, "POST", f"/api/images/{dep_id}/decision", {
        "visible_organ": "LEAF",
        "condition_review": "CONFIRMED",
        "approved_decision": "KEEP",
        "track_a_eligibility": "APPROVE",
        "track_b_eligibility": "APPROVE",
        "reviewer_justification": "Rescued valid leaf after canonical exclusion (isolated test)",
    })
    assert st_rescue == 200, body_rescue.decode("utf-8")


def test_css_viewer_fit_and_offline_assets() -> None:
    """Fix 4 : vérifie le fit CSS de .viewer-stage img et l'absence totale d'URLs externes."""
    static_root = PROJECT_ROOT / "src" / "agrismart" / "review_app"
    css = (static_root / "static" / "css" / "styles.css").read_text(encoding="utf-8")
    js = (static_root / "static" / "js" / "app.js").read_text(encoding="utf-8")
    html = (static_root / "templates" / "index.html").read_text(encoding="utf-8")

    # Extraire le bloc .viewer-stage img
    start = css.index(".viewer-stage img {")
    block = css[start : css.index("}", start) + 1]
    assert "max-width: 100%;" in block
    assert "max-height: 100%;" in block
    assert "object-fit: contain;" in block

    for content in (html, css, js):
        assert "http://" not in content
        assert "https://" not in content

    assert "keepReturnBreadcrumb: isJumpedCanon" in js
    assert "save-return" in js
    assert "state.imagePage = data.page" in js


def test_multi_duplicate_canonical_rescue_and_reactivation_guard(tmp_path: Path) -> None:
    """Vérifie qu'au plus une copie par groupe canonique mono-classe reste active."""
    app = create_app(project_root=PROJECT_ROOT, store_dir=tmp_path / "hr_v2_multi_canon")
    svc = app.state.review_service

    canon_id, deps = next(
        (cid, ds)
        for cid, ds in sorted(svc.dependents_by_canonical.items())
        if len(ds) >= 2
        and cid not in svc.cross_class_member_ids
        and not svc.items_by_id[cid]["watermark_flag"]
        and all(
            d not in svc.cross_class_member_ids and not svc.items_by_id[d]["watermark_flag"]
            for d in ds
        )
    )
    d1, d2 = deps[0], deps[1]

    # 1. Exclure la référence canonique (200)
    st_cx, _, body_cx = _asgi_request(app, "POST", f"/api/images/{canon_id}/decision", {
        "visible_organ": "UNKNOWN",
        "condition_review": "NOT_ASSESSABLE",
        "approved_decision": "EXCLUDE",
        "track_a_eligibility": "REJECT",
        "track_b_eligibility": "REJECT",
        "reviewer_justification": "Canonical unusable in isolated multi-dup test",
    })
    assert st_cx == 200, body_cx.decode("utf-8")

    # 2. Sauver le premier doublon d1 (200)
    st_r1, _, body_r1 = _asgi_request(app, "POST", f"/api/images/{d1}/decision", {
        "visible_organ": "LEAF",
        "condition_review": "CONFIRMED",
        "approved_decision": "KEEP",
        "track_a_eligibility": "APPROVE",
        "track_b_eligibility": "APPROVE",
        "reviewer_justification": "Rescuing first duplicate d1 in isolated multi-dup test",
    })
    assert st_r1 == 200, body_r1.decode("utf-8")

    # 3. Le doublon frère d2 est verrouillé tant que d1 est actif (422)
    d2_detail = svc.get_image_detail(d2)
    assert d2_detail is not None
    assert d2_detail["blocks"]["active_rescued_siblings"] == [d1]
    st_s2, _, body_s2 = _asgi_request(app, "POST", f"/api/images/{d2}/decision", {
        "visible_organ": "LEAF",
        "condition_review": "CONFIRMED",
        "approved_decision": "KEEP",
        "track_a_eligibility": "PENDING",
        "track_b_eligibility": "PENDING",
        "reviewer_justification": "Should be blocked because sibling d1 is active",
    })
    assert st_s2 == 422
    assert "verrouillé" in body_s2.decode("utf-8")

    # 4. La réactivation de la référence canonique est bloquée tant que d1 est actif (422)
    canon_detail = svc.get_image_detail(canon_id)
    assert canon_detail is not None
    assert canon_detail["blocks"]["active_rescued_dependents"] == [d1]
    st_react_block, _, body_react_block = _asgi_request(app, "POST", f"/api/images/{canon_id}/decision", {
        "visible_organ": "LEAF",
        "condition_review": "CONFIRMED",
        "approved_decision": "KEEP",
        "track_a_eligibility": "PENDING",
        "track_b_eligibility": "PENDING",
        "reviewer_justification": "Should be blocked because rescued duplicate d1 is active",
    })
    assert st_react_block == 422
    assert "Réactivation canonique bloquée" in body_react_block.decode("utf-8")

    # 5. Exclure d1 (200) débloque la réactivation de canon_id (200)
    st_ex_d1, _, _ = _asgi_request(app, "POST", f"/api/images/{d1}/decision", {
        "visible_organ": "LEAF",
        "condition_review": "PENDING_EXPERT_REVIEW",
        "approved_decision": "EXCLUDE",
        "track_a_eligibility": "REJECT",
        "track_b_eligibility": "REJECT",
        "reviewer_justification": "Reverting rescue to restore canonical in isolated test",
    })
    assert st_ex_d1 == 200

    st_react_ok, _, body_react_ok = _asgi_request(app, "POST", f"/api/images/{canon_id}/decision", {
        "visible_organ": "LEAF",
        "condition_review": "CONFIRMED",
        "approved_decision": "KEEP",
        "track_a_eligibility": "PENDING",
        "track_b_eligibility": "PENDING",
        "reviewer_justification": "Canonical reactivated cleanly after excluding d1",
    })
    assert st_react_ok == 200, body_react_ok.decode("utf-8")


def test_real_workspace_integrity_zero_approved() -> None:
    """Vérifie qu'aucune donnée de test ni approbation auto n'a pollué human_review_v2/."""
    hr_v2 = PROJECT_ROOT / "reports" / "curation" / "human_review_v2"
    audit_log = hr_v2 / "review_audit_log.jsonl"
    assert audit_log.exists()
    raw_lines = [ln for ln in audit_log.read_text(encoding="utf-8").splitlines() if ln.strip()]
    for line in raw_lines:
        entry = json.loads(line)
        assert entry["action_type"] in {"IMAGE_DECISION_SAVED", "CLUSTER_DECISION_SAVED"}
        assert "isolated test" not in str(entry.get("reviewer_justification", "")).lower()
        new_state = entry.get("new_state", {})
        assert new_state.get("track_a_eligibility") != "APPROVE"
        assert new_state.get("track_b_eligibility") != "APPROVE"
        assert new_state.get("approved_decision") != "RECLASSIFY"

    ext_v2 = pd.read_csv(hr_v2 / "dual_track_review_extension_v2.csv", dtype=str, keep_default_na=False)
    assert (ext_v2["track_a_eligibility"] == "APPROVE").sum() == 0
    assert (ext_v2["track_b_eligibility"] == "APPROVE").sum() == 0
    assert (ext_v2["approved_decision"] == "RECLASSIFY").sum() == 0

    state_a = json.loads((PROJECT_ROOT / "data" / "processed" / "olive_leaf_v1" / "olive_leaf_state.json").read_text(encoding="utf-8"))
    state_b = json.loads((PROJECT_ROOT / "data" / "processed" / "olive_tree_health_v1" / "olive_tree_health_state.json").read_text(encoding="utf-8"))
    assert state_a["finalized"] is False and state_a["approved_training_samples"] == 0
    assert state_b["finalized"] is False and state_b["approved_training_samples"] == 0

    mrd_orig = pd.read_csv(PROJECT_ROOT / "reports" / "curation" / "manual_review_decisions.csv", dtype=str, keep_default_na=False)
    assert len(mrd_orig) == 1840
    assert (mrd_orig["approved_decision"] == "NEEDS_MORE_INFORMATION").all()
