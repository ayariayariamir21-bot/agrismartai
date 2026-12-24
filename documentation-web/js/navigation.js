/* Navigation latérale et boutons Précédent / Suivant */
window.PortalNav = (() => {
  const GROUP_ORDER = [
    "Présentation",
    "Étude de marché",
    "Spécifications fonctionnelles",
    "Utilisateurs et rôles",
    "UI/UX Design",
    "Architecture Flutter",
    "Backend et API",
    "Base de données",
    "Intelligence artificielle",
    "Sécurité",
    "Tests",
    "Déploiement",
    "Business Model",
    "Roadmap",
    "Conclusion",
    "Autres",
  ];

  function buildSidebar(sections, containerEl, activeId, onNavigate) {
    const grouped = new Map();
    sections.forEach((s) => {
      if (!grouped.has(s.group)) grouped.set(s.group, []);
      grouped.get(s.group).push(s);
    });

    const html = [];
    GROUP_ORDER.forEach((groupName) => {
      const items = grouped.get(groupName);
      if (!items || !items.length) return;
      html.push(`<div class="nav-group"><div class="nav-group-title">${escapeHtml(groupName)}</div>`);
      items.forEach((sec) => {
        const cls = sec.id === activeId ? "nav-link active" : "nav-link";
        html.push(
          `<a href="#${sec.id}" class="${cls}" data-sec-id="${sec.id}">${escapeHtml(sec.title)}</a>`
        );
      });
      html.push("</div>");
    });

    containerEl.innerHTML = html.join("");
    containerEl.querySelectorAll("a[data-sec-id]").forEach((a) => {
      a.addEventListener("click", (e) => {
        e.preventDefault();
        onNavigate(a.dataset.secId);
      });
    });
  }

  function buildPrevNext(sections, activeId, containerEl, onNavigate) {
    const idx = sections.findIndex((s) => s.id === activeId);
    if (idx < 0) {
      containerEl.innerHTML = "";
      return;
    }
    const prev = idx > 0 ? sections[idx - 1] : null;
    const next = idx < sections.length - 1 ? sections[idx + 1] : null;

    containerEl.innerHTML = [
      prev
        ? `<a href="#${prev.id}" class="pn-btn" data-sec-id="${prev.id}">
             <span class="pn-label">← Précédent</span>
             <span class="pn-title">${escapeHtml(prev.title)}</span>
           </a>`
        : "<div></div>",
      next
        ? `<a href="#${next.id}" class="pn-btn" style="text-align:right;" data-sec-id="${next.id}">
             <span class="pn-label">Suivant →</span>
             <span class="pn-title">${escapeHtml(next.title)}</span>
           </a>`
        : "<div></div>",
    ].join("");

    containerEl.querySelectorAll("a[data-sec-id]").forEach((a) => {
      a.addEventListener("click", (e) => {
        e.preventDefault();
        onNavigate(a.dataset.secId);
      });
    });
  }

  function escapeHtml(str) {
    return String(str ?? "")
      .replaceAll("&", "&amp;")
      .replaceAll("<", "&lt;")
      .replaceAll(">", "&gt;")
      .replaceAll('"', "&quot;");
  }

  return { GROUP_ORDER, buildSidebar, buildPrevNext };
})();
