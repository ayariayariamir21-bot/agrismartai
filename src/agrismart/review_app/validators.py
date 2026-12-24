"""Règles strictes de validation métier côté backend pour la revue humaine (Phase 4D)."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field

from agrismart.data.audit import EXPECTED_CLASSES
from agrismart.data.dual_track import (
    ALLOWED_ORGANS,
    TRACK_A_ELIGIBLE_ORGANS,
    TRACK_B_ELIGIBLE_ORGANS,
)

NON_ORGAN_CONTENT_TAGS: frozenset[str] = frozenset(
    {"INSECT_OR_LARVA", "DIAGRAM_OR_SLIDE", "WATERMARKED", "IRRELEVANT_OBJECT"}
)
ALLOWED_CONDITION_REVIEWS: frozenset[str] = frozenset(
    {"PENDING_EXPERT_REVIEW", "CONFIRMED", "NOT_CONFIRMED", "UNCERTAIN", "NOT_ASSESSABLE"}
)
ALLOWED_DECISIONS: frozenset[str] = frozenset(
    {"NEEDS_MORE_INFORMATION", "KEEP", "EXCLUDE", "RECLASSIFY"}
)
ALLOWED_TRACK_ELIGIBILITY: frozenset[str] = frozenset({"PENDING", "APPROVE", "REJECT"})
ALLOWED_CLUSTER_STATUSES: frozenset[str] = frozenset({"UNRESOLVED", "RESOLVED"})
ALLOWED_CLUSTER_DECISIONS: frozenset[str] = frozenset(
    {
        "PENDING",
        "SAME_CONDITION",
        "DIFFERENT_CONDITIONS",
        "CANNOT_DETERMINE",
        "REQUIRES_EXPERT_REVIEW",
    }
)


class ImageDecisionPayload(BaseModel):
    """Payload explicite soumis par le réviseur pour une image."""

    original_label: str | None = None
    original_split: str | None = None
    visible_organ: Literal["UNKNOWN", "LEAF", "FRUIT", "BRANCH", "TRUNK", "MULTIPLE"] = "UNKNOWN"
    non_organ_tags: list[str] = Field(default_factory=list)
    condition_review: Literal[
        "PENDING_EXPERT_REVIEW",
        "CONFIRMED",
        "NOT_CONFIRMED",
        "UNCERTAIN",
        "NOT_ASSESSABLE",
    ] = "PENDING_EXPERT_REVIEW"
    approved_decision: Literal[
        "NEEDS_MORE_INFORMATION", "KEEP", "EXCLUDE", "RECLASSIFY"
    ] = "NEEDS_MORE_INFORMATION"
    approved_new_label: str = ""
    track_a_eligibility: Literal["PENDING", "APPROVE", "REJECT"] = "PENDING"
    track_b_eligibility: Literal["PENDING", "APPROVE", "REJECT"] = "PENDING"
    reviewer_justification: str = ""


class ClusterDecisionPayload(BaseModel):
    """Payload explicite soumis par le réviseur pour un cluster inter-classes."""

    cluster_resolution_status: Literal["UNRESOLVED", "RESOLVED"] = "UNRESOLVED"
    cluster_decision: Literal[
        "PENDING",
        "SAME_CONDITION",
        "DIFFERENT_CONDITIONS",
        "CANNOT_DETERMINE",
        "REQUIRES_EXPERT_REVIEW",
    ] = "PENDING"
    reviewer_notes: str = ""


class ReviewStatePayload(BaseModel):
    """État léger de session pour reprendre une revue interrompue."""

    active_section: str = "dashboard"
    last_image_id: str = ""
    last_cluster_id: str = ""
    filters: dict[str, Any] = Field(default_factory=dict)


def validate_image_decision(
    payload: ImageDecisionPayload,
    context: dict[str, Any],
) -> tuple[list[str], str]:
    """Valide une décision humaine indépendamment du navigateur.

    Retourne `(erreurs, approved_condition_calculee)`.
    """
    errors: list[str] = []
    expected_orig_label = str(context["original_label"])
    expected_orig_split = str(context["original_split"])

    # 1. Immutabilité stricte de original_label et original_split
    if payload.original_label is not None and payload.original_label != expected_orig_label:
        errors.append(
            f"Immutabilité violée : original_label '{payload.original_label}' != '{expected_orig_label}'."
        )
    if payload.original_split is not None and payload.original_split != expected_orig_split:
        errors.append(
            f"Immutabilité violée : original_split '{payload.original_split}' != '{expected_orig_split}'."
        )

    organ = payload.visible_organ.strip().upper()
    if organ not in ALLOWED_ORGANS:
        errors.append(f"Organe invalide : '{organ}'.")

    tags = sorted({t.strip().upper() for t in payload.non_organ_tags if t and t.strip()})
    invalid_tags = [t for t in tags if t not in NON_ORGAN_CONTENT_TAGS]
    if invalid_tags:
        errors.append(f"Tags non-organes invalides : {invalid_tags}.")

    justification = payload.reviewer_justification.strip()
    new_label = payload.approved_new_label.strip()
    dec = payload.approved_decision
    cond_rev = payload.condition_review
    ta = payload.track_a_eligibility
    tb = payload.track_b_eligibility

    # 2. Règles sur RECLASSIFY et EXCLUDE
    if dec == "RECLASSIFY":
        if not new_label or new_label not in EXPECTED_CLASSES:
            errors.append(
                f"RECLASSIFY requiert un approved_new_label valide dans {EXPECTED_CLASSES}."
            )
        elif new_label == expected_orig_label:
            errors.append(
                f"RECLASSIFY ne peut pas réutiliser l'étiquette d'origine '{expected_orig_label}'."
            )
        if not justification:
            errors.append("RECLASSIFY requiert une justification non vide.")
    elif new_label:
        errors.append("approved_new_label doit être vide sauf si approved_decision == RECLASSIFY.")

    if dec == "EXCLUDE":
        if not justification:
            errors.append("EXCLUDE requiert une justification non vide.")
        if ta == "APPROVE" or tb == "APPROVE":
            errors.append("Une image EXCLUDE ne peut pas être APPROVE sur Track A ou Track B.")
        if ta != "REJECT" or tb != "REJECT":
            errors.append("Pour EXCLUDE, Track A et Track B doivent être à REJECT.")

    if dec == "NEEDS_MORE_INFORMATION" and (ta == "APPROVE" or tb == "APPROVE"):
        errors.append(
            "Une image NEEDS_MORE_INFORMATION ne peut pas être APPROVE sur Track A ou Track B."
        )

    # 3. Blocage strict des doublons mono-classes / dépendances canoniques
    wants_approve_a = ta == "APPROVE"
    wants_approve_b = tb == "APPROVE"
    wants_retain = (dec in {"KEEP", "RECLASSIFY"}) or wants_approve_a or wants_approve_b
    if context.get("canonical_image_id") and wants_retain:
        canon_id = str(context["canonical_image_id"])
        canon_split = str(context.get("canonical_split") or "")
        if context.get("canonical_is_pending", False):
            errors.append(
                f"Dépendance canonique non résolue : la référence canonique {canon_id} ({canon_split}) doit être revue en premier avant de retenir ou d'approuver ce doublon."
            )
        elif context.get("canonical_is_active", False):
            errors.append(
                f"Doublon mono-classe verrouillé : la référence canonique {canon_id} ({canon_split}) est déjà retenue ; ce doublon doit rester EXCLUDE (sauf si {canon_id} est exclu en premier)."
            )
        elif context.get("active_rescued_siblings"):
            sibs = context["active_rescued_siblings"]
            errors.append(
                f"Doublon mono-classe verrouillé : un autre doublon du groupe canonique {canon_id} est déjà sauvé et actif ({sibs}) ; excluez-le d'abord avant de retenir cette copie."
            )

    if wants_retain and context.get("active_rescued_dependents"):
        deps = context["active_rescued_dependents"]
        errors.append(
            f"Réactivation canonique bloquée : un doublon dépendant a déjà été sauvé et reste actif ({deps}) ; excluez-le d'abord avant de réactiver cette référence canonique."
        )

    # 4. Règles d'approbation Track A / Track B
    if wants_approve_a or wants_approve_b:
        if cond_rev != "CONFIRMED":
            errors.append(
                f"condition_review='{cond_rev}' interdit APPROVE (CONFIRMED requis)."
            )
        if dec not in {"KEEP", "RECLASSIFY"}:
            errors.append(
                f"approved_decision='{dec}' interdit APPROVE (KEEP ou RECLASSIFY requis)."
            )
        if not justification:
            errors.append("APPROVE sur Track A ou Track B requiert une justification non vide.")

        if organ == "UNKNOWN":
            errors.append("visible_organ='UNKNOWN' ne peut pas être APPROVE sur Track A ou Track B.")

        if tags:
            errors.append(
                f"Les tags non-organes {tags} interdisent APPROVE sur Track A et Track B."
            )

        if wants_approve_a and organ not in TRACK_A_ELIGIBLE_ORGANS:
            errors.append(
                f"Track A (olive_leaf) refuse l'organe '{organ}' (LEAF uniquement)."
            )
        if wants_approve_b and organ not in TRACK_B_ELIGIBLE_ORGANS:
            errors.append(f"Track B (olive_tree_health) refuse l'organe '{organ}'.")

        # 4. Blocages de sécurité : filigrane, conflit inter-classes, dépendance canonique
        wm_flag = str(context.get("watermark_flag") or "").strip()
        if wm_flag or "WATERMARKED" in tags:
            errors.append(
                f"Image filigranée/droits non vérifiés ({wm_flag or 'WATERMARKED'}) : APPROVE bloqué sur les deux pistes."
            )

        if context.get("in_unresolved_cross_class_cluster", False):
            cid = context.get("cluster_id", "")
            errors.append(
                f"Cluster inter-classes non résolu ({cid}) : APPROVE bloqué tant que le conflit n'est pas résolu sans fuite inter-splits."
            )

    # 5. Calcul déterministe de approved_condition
    approved_condition = ""
    if not errors and cond_rev == "CONFIRMED":
        if dec == "KEEP":
            approved_condition = expected_orig_label
        elif dec == "RECLASSIFY":
            approved_condition = new_label

    return errors, approved_condition


def _effective_condition(member: dict[str, Any]) -> str:
    return (
        member.get("approved_condition")
        or (
            member.get("approved_new_label")
            if member.get("approved_decision") == "RECLASSIFY"
            else member.get("original_label")
        )
        or ""
    )


def validate_cluster_decision(
    payload: ClusterDecisionPayload,
    member_states: list[dict[str, Any]],
    confirmed_pairs: list[tuple[str, str]] | None = None,
) -> list[str]:
    """Valide une décision de cluster inter-classes."""
    errors: list[str] = []
    if payload.cluster_resolution_status == "RESOLVED":
        if payload.cluster_decision in {"PENDING", "CANNOT_DETERMINE", "REQUIRES_EXPERT_REVIEW"}:
            errors.append(
                f"Un cluster avec décision '{payload.cluster_decision}' ne peut pas être marqué RESOLVED."
            )
        if not payload.reviewer_notes.strip():
            errors.append("Résoudre un cluster inter-classes requiert des notes de justification.")

        unresolved_members = [
            m["image_id"]
            for m in member_states
            if m.get("approved_decision", "NEEDS_MORE_INFORMATION") == "NEEDS_MORE_INFORMATION"
            or m.get("review_status", "PENDING_REVIEW") != "REVIEWED"
        ]
        if unresolved_members:
            errors.append(
                f"Impossible de marquer RESOLVED : membres encore non résolus : {unresolved_members}."
            )

        member_by_id = {m["image_id"]: m for m in member_states}

        # Invariant anti-fuite / anti-conflit sur toute paire de doublons confirmés
        for id_a, id_b in confirmed_pairs or []:
            ma = member_by_id.get(id_a)
            mb = member_by_id.get(id_b)
            if not ma or not mb:
                continue
            if (
                ma.get("approved_decision") in {"KEEP", "RECLASSIFY"}
                and mb.get("approved_decision") in {"KEEP", "RECLASSIFY"}
            ):
                if ma["original_split"] != mb["original_split"]:
                    errors.append(
                        f"Fuite inter-splits sur doublon confirmé : {id_a} ({ma['original_split']}) et {id_b} ({mb['original_split']}) restent tous deux actifs."
                    )
                cond_a = _effective_condition(ma)
                cond_b = _effective_condition(mb)
                if cond_a != cond_b:
                    errors.append(
                        f"Conflit non résolu sur doublon confirmé : {id_a} ({cond_a}) et {id_b} ({cond_b}) conservent des conditions différentes."
                    )

        if payload.cluster_decision == "SAME_CONDITION":
            active_members = [
                m
                for m in member_states
                if m.get("approved_decision") in {"KEEP", "RECLASSIFY"}
            ]
            active_conditions = {_effective_condition(m) for m in active_members}
            if len(active_conditions) > 1:
                errors.append(
                    f"Conflit non résolu : les membres actifs conservent plusieurs conditions différentes ({sorted(active_conditions)})."
                )

            active_splits = {m["original_split"] for m in active_members}
            if len(active_splits) > 1:
                errors.append(
                    f"Fuite inter-splits : plusieurs membres actifs du cluster restent répartis sur {sorted(active_splits)}."
                )

    return errors
