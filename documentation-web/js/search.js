/* Recherche plein texte côté client */
window.PortalSearch = (() => {
  function escapeHtml(str) {
    return String(str ?? "")
      .replaceAll("&", "&amp;")
      .replaceAll("<", "&lt;")
      .replaceAll(">", "&gt;")
      .replaceAll('"', "&quot;");
  }

  function highlight(text, query) {
    const safeText = escapeHtml(text);
    const safeQ = query.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
    return safeText.replace(new RegExp(`(${safeQ})`, "gi"), "<mark>$1</mark>");
  }

  function init(sections, inputEl, resultsEl, onNavigate) {
    function runSearch() {
      const q = inputEl.value.trim();
      if (q.length < 2) {
        resultsEl.classList.add("hidden");
        resultsEl.innerHTML = "";
        return;
      }
      const qLow = q.toLowerCase();
      const hits = [];
      for (const sec of sections) {
        const titleHit = sec.title.toLowerCase().includes(qLow);
        const bodyIdx = sec.markdown.toLowerCase().indexOf(qLow);
        if (titleHit || bodyIdx >= 0) {
          let snippet = "";
          if (bodyIdx >= 0) {
            const start = Math.max(0, bodyIdx - 45);
            const end = Math.min(sec.markdown.length, bodyIdx + q.length + 75);
            snippet = sec.markdown.slice(start, end).replace(/[#*`|\n]+/g, " ").trim();
          } else {
            snippet = sec.group;
          }
          hits.push({ sec, snippet });
        }
      }

      if (!hits.length) {
        resultsEl.innerHTML = `<div class="search-hit"><span class="search-hit-snippet">Aucun résultat pour « ${escapeHtml(q)} ».</span></div>`;
      } else {
        resultsEl.innerHTML = hits
          .slice(0, 12)
          .map(
            (h) => `
              <a href="#${h.sec.id}" class="search-hit" data-sec-id="${h.sec.id}">
                <div class="search-hit-title">${highlight(h.sec.title, q)}</div>
                <div class="search-hit-snippet">${highlight(h.snippet, q)}</div>
              </a>`
          )
          .join("");
        resultsEl.querySelectorAll("a[data-sec-id]").forEach((a) => {
          a.addEventListener("click", (e) => {
            e.preventDefault();
            resultsEl.classList.add("hidden");
            inputEl.value = "";
            onNavigate(a.dataset.secId);
          });
        });
      }
      resultsEl.classList.remove("hidden");
    }

    inputEl.addEventListener("input", runSearch);
    document.addEventListener("keydown", (e) => {
      if (e.key === "/" && document.activeElement !== inputEl && document.activeElement?.tagName !== "INPUT") {
        e.preventDefault();
        inputEl.focus();
      } else if (e.key === "Escape") {
        resultsEl.classList.add("hidden");
      }
    });
    document.addEventListener("click", (e) => {
      if (!resultsEl.contains(e.target) && e.target !== inputEl) {
        resultsEl.classList.add("hidden");
      }
    });
  }

  return { init };
})();
