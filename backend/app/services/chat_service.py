"""Service Chatbot IA agronomique hybride (FastAPI — Gemini optionnel + base locale)."""

from __future__ import annotations

import json
import os
import re
import urllib.error
import urllib.request
from typing import Any

# Base de connaissances concise en secours lorsque GEMINI_API_KEY n'est pas configurée.
_DISEASE_SOLUTIONS: dict[str, dict[str, str]] = {
    "repilo": {
        "fr": (
            "**Solutions recommandées — Œil de paon (Repilo)** :\n"
            "1. **Action culturale** : taillez la frondaison pour bien aérer l'intérieur de l'arbre et limiter l'humidité stagnante.\n"
            "2. **Surveillance** : inspectez la face supérieure des feuilles après les pluies douces d'automne et de printemps.\n"
            "3. **Traitement préventif** : faites confirmer par un technicien agricole avant tout traitement cuprique autorisé en Tunisie.\n"
            "4. **Hygiène** : ramassez les feuilles très atteintes tombées au sol si possible."
        ),
        "ar": (
            "**الحلول المقترحة — مرض عين الطاووس (Repilo)** :\n"
            "1. **الإجراء الزراعي** : تقليم الشجرة لتهوية القلب الداخلي وتقليل الرطوبة الراكدة.\n"
            "2. **المراقبة** : فحص السطح العلوي للأوراق بعد الأمطار المعتدلة في الخريف والربيع.\n"
            "3. **العلاج الوقائي** : استشارة تقني فلاحي قبل تطبيق أي علاج نحاسي مرخّص في تونس.\n"
            "4. **النظافة** : تقليل مصدر العدوى بجمع الأوراق المصابة بشدة المتساقطة."
        ),
        "en": (
            "**Recommended solutions — Peacock spot (Repilo)**:\n"
            "1. **Cultural action**: prune the canopy to improve airflow and reduce stagnant humidity.\n"
            "2. **Monitoring**: inspect upper leaf surfaces after mild autumn and spring rains.\n"
            "3. **Preventive treatment**: confirm with an agricultural technician before applying any authorized copper spray.\n"
            "4. **Sanitation**: reduce inoculum by managing heavily infected fallen leaves."
        ),
    },
    "cochinilla_tizne": {
        "fr": (
            "**Solutions recommandées — Cochenille / Fumagine** :\n"
            "1. **Aération** : éclairez et aérez la couronne (la cochenille prolifère à l'ombre humide).\n"
            "2. **Gestion des fourmis** : maîtrisez les fourmis qui protègent les cochenilles.\n"
            "3. **Lutte ciblée** : consultez un agronome pour une intervention respectant les auxiliaires naturels (ex. huiles blanches autorisées au stade adéquat)."
        ),
        "ar": (
            "**الحلول المقترحة — الحشرة القشرية / السخام** :\n"
            "1. **التهوية والإضاءة** : تقليم التاج لأن الحشرة القشرية تنتشر في الظل والرطوبة.\n"
            "2. **مكافحة النمل** : الحد من النمل الذي يحمي الحشرات القشرية وينقلها.\n"
            "3. **مكافحة موجّهة** : استشارة مهندس فلاحي لاختيار تدخل يحافظ على الأعداء الحيوية الطبيعية."
        ),
        "en": (
            "**Recommended solutions — Scale / Sooty mold**:\n"
            "1. **Canopy airflow**: open and illuminate the crown (scale thrives in humid shade).\n"
            "2. **Ant control**: limit ants that protect scale insects.\n"
            "3. **Targeted control**: consult an agronomist for treatment timing that protects beneficial insects."
        ),
    },
    "fumagina": {
        "fr": (
            "**Solutions recommandées — Fumagine** :\n"
            "1. **Traiter la cause** : recherchez et traitez les cochenilles ou pucerons responsables du miellat.\n"
            "2. **Taille d'éclaircie** : exposez mieux les branches intérieures au soleil et au vent.\n"
            "3. **Suivi** : surveillez la reprise de la photosynthèse sur les nouvelles pousses."
        ),
        "ar": (
            "**الحلول المقترحة — السخام (اسوداد الورقة)** :\n"
            "1. **معالجة السبب الرئيسي** : مكافحة الحشرة القشرية أو المنّ المسبّب للندوة العسلية.\n"
            "2. **التقليم** : فتح قلب الشجرة لتدخل الشمس والهواء.\n"
            "3. **المتابعة** : مراقبة النموات الجديدة للتأكد من تحسّن نشاط الورقة."
        ),
        "en": (
            "**Recommended solutions — Sooty mold (Fumagina)**:\n"
            "1. **Fix root cause**: identify and manage scale insects or aphids producing honeydew.\n"
            "2. **Pruning**: open inner branches to sunlight and wind.\n"
            "3. **Follow-up**: monitor new shoots for healthy green foliage."
        ),
    },
}

_DISCLAIMER = {
    "fr": "Note : conseil agronomique informatif (non clinique). Faites confirmer tout traitement chimique et dosage par un technicien agricole local.",
    "ar": "ملاحظة: نصيحة فلاحية استرشادية وليست تشخيصاً نهائياً. يُرجى التثبت من أي علاج أو جرعة مع تقني فلاحي مختص.",
    "en": "Note: informational agronomic guidance (non-clinical). Always confirm chemical products and dosages with a local agricultural technician.",
}


def _normalize_locale(locale: str) -> str:
    loc = (locale or "fr").lower().strip()
    if loc.startswith("ar"):
        return "ar"
    if loc.startswith("en"):
        return "en"
    return "fr"


def _call_gemini_api(
    message: str,
    locale: str,
    diagnosis_class: str | None,
    confidence: float | None,
    history: list[dict[str, str]],
    api_key: str,
) -> str:
    model_name = os.getenv("AGRISMART_GEMINI_MODEL", "gemini-2.5-flash").strip()
    lang_name = {"fr": "French", "ar": "Arabic", "en": "English"}[locale]
    diag_ctx = ""
    if diagnosis_class:
        pct = f"{confidence * 100:.1f}%" if confidence is not None else "unknown"
        diag_ctx = f"\nLatest on-device AI leaf prediction: class='{diagnosis_class}', confidence={pct} (provisional benchmark model)."

    system_prompt = (
        f"You are AgriSmart AI, a senior olive-growing agronomist assistant specialized in Tunisia and Mediterranean olive groves (Olea europaea). "
        f"Always answer clearly, concisely, and practically in {lang_name} using structured numbered steps. "
        "Focus on actionable solutions: cultural practices, pruning, irrigation, prevention, and when to consult a local agricultural technician. "
        "Never claim absolute certainty from a photo prediction, and never prescribe hazardous chemical dosages without advising local regulatory verification (AMM / technician)."
        f"{diag_ctx}"
    )

    contents: list[dict[str, Any]] = []
    for item in history[-6:]:
        role = "model" if item.get("role") == "assistant" else "user"
        txt = str(item.get("text", "")).strip()
        if txt:
            contents.append({"role": role, "parts": [{"text": txt}]})
    contents.append({"role": "user", "parts": [{"text": message}]})

    payload = {
        "system_instruction": {"parts": [{"text": system_prompt}]},
        "contents": contents,
        "generationConfig": {"temperature": 0.35, "maxOutputTokens": 650},
    }

    url = (
        f"https://generativelanguage.googleapis.com/v1beta/models/"
        f"{model_name}:generateContent?key={api_key}"
    )
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=20) as resp:
        raw = json.loads(resp.read().decode("utf-8"))
    candidates = raw.get("candidates") or []
    if not candidates:
        raise RuntimeError("Réponse Gemini vide.")
    parts = (candidates[0].get("content") or {}).get("parts") or []
    text = "".join(str(p.get("text", "")) for p in parts).strip()
    if not text:
        raise RuntimeError("Texte Gemini vide.")
    return text


def _build_server_fallback_reply(
    message: str,
    locale: str,
    diagnosis_class: str | None,
) -> tuple[str, str | None]:
    low = re.sub(r"\s+", " ", message.lower()).strip()
    key = diagnosis_class if diagnosis_class in _DISEASE_SOLUTIONS else None
    if any(k in low for k in ("repilo", "oeil", "œil", "paon", "طاووس", "peacock")):
        key = "repilo"
    elif any(k in low for k in ("cochenille", "cochinilla", "قشرية", "scale")):
        key = "cochinilla_tizne"
    elif any(k in low for k in ("fumagine", "fumagina", "سخام", "sooty")):
        key = "fumagina"

    if key and key in _DISEASE_SOLUTIONS:
        return _DISEASE_SOLUTIONS[key][locale], key

    generic = {
        "fr": (
            "Je peux vous proposer des solutions concrètes sur : **Œil de paon (Repilo)**, **Cochenille**, **Fumagine**, **Acarien**, **Carence nutritionnelle**, **Virose**, **Irrigation** et **Taille de l'olivier**.\n"
            "Précisez le symptôme ou lancez d'abord une analyse photo dans l'onglet *Diagnostic*."
        ),
        "ar": (
            "يمكنني تقديم حلول عملية حول: **عين الطاووس**، **الحشرة القشرية**، **السخام**، **العثّ**، **النقص الغذائي**، **الري** و**التقليم**.\n"
            "اكتب اسم المرض أو الأعراض، أو التقط صورة في تبويب *التشخيص* أولاً."
        ),
        "en": (
            "I can provide practical solutions for: **Peacock spot (Repilo)**, **Scale**, **Sooty mold**, **Olive mite**, **Nutrient deficiency**, **Viral disease**, **Irrigation**, and **Pruning**.\n"
            "Ask about a symptom or run a leaf photo diagnosis first."
        ),
    }
    return generic[locale], diagnosis_class


def generate_chat_reply(
    message: str,
    locale: str = "fr",
    diagnosis_class: str | None = None,
    confidence: float | None = None,
    history: list[dict[str, str]] | None = None,
) -> dict[str, Any]:
    """Génère une réponse via Gemini API si GEMINI_API_KEY est définie, sinon fallback local."""
    loc = _normalize_locale(locale)
    cleaned = (message or "").strip()
    if not cleaned:
        raise ValueError("Le message ne peut pas être vide.")
    if len(cleaned) > 1500:
        raise ValueError("Le message est trop long (limite : 1500 caractères).")

    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    if api_key:
        try:
            text = _call_gemini_api(
                message=cleaned,
                locale=loc,
                diagnosis_class=diagnosis_class,
                confidence=confidence,
                history=history or [],
                api_key=api_key,
            )
            return {
                "reply": text,
                "source": "online_llm",
                "related_disease": diagnosis_class,
                "disclaimer": _DISCLAIMER[loc],
            }
        except (urllib.error.URLError, TimeoutError, RuntimeError, ValueError):
            pass

    fallback_text, related = _build_server_fallback_reply(
        message=cleaned,
        locale=loc,
        diagnosis_class=diagnosis_class,
    )
    return {
        "reply": fallback_text,
        "source": "server_kb",
        "related_disease": related,
        "disclaimer": _DISCLAIMER[loc],
    }
