"""Génère `documentation-web/js/report-data.js` depuis `RAPPORT_COMPLET_PROJET.md`.

Source de vérité unique : toute modification dans `RAPPORT_COMPLET_PROJET.md`
est répercutée instantanément dans le portail Web en relançant ce script.
"""

from __future__ import annotations

import json
import re
import unicodedata
from datetime import datetime
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parent.parent
REPORT_MD = PROJECT_ROOT / "RAPPORT_COMPLET_PROJET.md"
OUT_JS = PROJECT_ROOT / "documentation-web" / "js" / "report-data.js"

GROUP_BY_SECTION: dict[int, str] = {
    1: "Présentation",
    2: "Présentation",
    3: "Présentation",
    4: "Présentation",
    5: "Étude de marché",
    6: "Étude de marché",
    7: "Présentation",
    8: "Utilisateurs et rôles",
    9: "Utilisateurs et rôles",
    10: "Spécifications fonctionnelles",
    11: "Spécifications fonctionnelles",
    12: "Spécifications fonctionnelles",
    13: "Spécifications fonctionnelles",
    14: "Spécifications fonctionnelles",
    15: "UI/UX Design",
    16: "UI/UX Design",
    17: "UI/UX Design",
    18: "Architecture Flutter",
    19: "Architecture Flutter",
    20: "Backend et API",
    21: "Architecture Flutter",
    22: "Base de données",
    23: "Base de données",
    24: "Backend et API",
    25: "Intelligence artificielle",
    26: "Backend et API",
    27: "Sécurité",
    28: "Tests",
    29: "Déploiement",
    30: "Déploiement",
    31: "Business Model",
    32: "Business Model",
    33: "Roadmap",
    34: "Roadmap",
    35: "Roadmap",
    36: "Roadmap",
    37: "Conclusion",
    38: "Conclusion",
}


def slugify(text: str) -> str:
    norm = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode("ascii")
    norm = re.sub(r"[^a-zA-Z0-9\s-]", "", norm).strip().lower()
    return re.sub(r"[\s-]+", "-", norm)


def parse_report_sections(md_text: str) -> list[dict[str, Any]]:
    pattern = re.compile(r"^##\s+(.+)$", re.MULTILINE)
    matches = list(pattern.finditer(md_text))
    sections: list[dict[str, Any]] = []

    for i, m in enumerate(matches):
        heading = m.group(1).strip()
        if heading.lower() == "table des matières":
            continue
        start = m.end()
        end = matches[i + 1].start() if i + 1 < len(matches) else len(md_text)
        body = md_text[start:end].strip()

        num_match = re.match(r"^(\d+)\.\s*(.+)$", heading)
        if num_match:
            sec_num = int(num_match.group(1))
            clean_title = num_match.group(2).strip()
            group = GROUP_BY_SECTION.get(sec_num, "Autres")
            sec_id = f"section-{sec_num}"
        else:
            sec_num = 0
            clean_title = heading
            group = "Autres"
            sec_id = slugify(heading)

        sections.append(
            {
                "id": sec_id,
                "number": sec_num,
                "title": heading,
                "shortTitle": clean_title,
                "group": group,
                "markdown": body,
            }
        )
    return sections


def main() -> int:
    if not REPORT_MD.is_file():
        raise FileNotFoundError(f"Rapport introuvable : {REPORT_MD}")

    md_text = REPORT_MD.read_text(encoding="utf-8")
    sections = parse_report_sections(md_text)
    payload = {
        "projectName": "AgriSmart AI",
        "portalTitle": "Project Documentation Portal",
        "version": "1.0.0",
        "generatedAt": datetime.now().strftime("%Y-%m-%d %H:%M"),
        "sourceFile": "RAPPORT_COMPLET_PROJET.md",
        "totalSections": len(sections),
        "sections": sections,
    }
    OUT_JS.parent.mkdir(parents=True, exist_ok=True)
    OUT_JS.write_text(
        "window.AGRISMART_REPORT = " + json.dumps(payload, ensure_ascii=False, indent=2) + ";\n",
        encoding="utf-8",
    )
    print(f"OK: {len(sections)} sections générées dans {OUT_JS}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
