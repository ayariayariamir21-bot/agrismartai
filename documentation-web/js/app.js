/* Project Documentation Portal — Rendu Markdown, Mermaid, TOC, Thème */
(() => {
  const report = window.AGRISMART_REPORT;
  if (!report) {
    document.getElementById("doc-content").innerHTML =
      "<h1>Erreur</h1><p><code>js/report-data.js</code> introuvable. Exécutez <code>python scripts/build_docs_portal.py</code>.</p>";
    return;
  }

  const sections = report.sections;
  const contentEl = document.getElementById("doc-content");
  const sidebarEl = document.getElementById("sidebar");
  const sidebarNavEl = document.getElementById("sidebar-nav");
  const backdropEl = document.getElementById("sidebar-backdrop");
  const prevNextEl = document.getElementById("prev-next-nav");
  const tocEl = document.getElementById("toc-nav");
  const progressEl = document.getElementById("reading-progress");
  const topBtn = document.getElementById("btn-top");
  const themeBtn = document.getElementById("btn-theme");

  function esc(str) {
    return String(str ?? "")
      .replaceAll("&", "&amp;")
      .replaceAll("<", "&lt;")
      .replaceAll(">", "&gt;")
      .replaceAll('"', "&quot;");
  }

  function renderInline(text) {
    let out = esc(text);
    out = out.replace(/`([^`]+)`/g, "<code>$1</code>");
    out = out.replace(/\*\*([^*]+)\*\*/g, "<strong>$1</strong>");
    out = out.replace(/\*([^*]+)\*/g, "<em>$1</em>");
    out = out.replace(/\[([^\]]+)\]\(([^)]+)\)/g, (_m, label, url) => {
      const target = url.startsWith("http") ? ' target="_blank" rel="noopener"' : "";
      return `<a href="${url}"${target}>${label}</a>`;
    });
    return out;
  }

  function renderMarkdown(md) {
    const lines = md.replace(/\r\n/g, "\n").split("\n");
    const out = [];
    let i = 0;
    let headingCounter = 0;

    while (i < lines.length) {
      const line = lines[i];

      // Fenced code or Mermaid
      if (line.trim().startsWith("```")) {
        const lang = line.trim().slice(3).trim();
        const codeLines = [];
        i++;
        while (i < lines.length && !lines[i].trim().startsWith("```")) {
          codeLines.push(lines[i]);
          i++;
        }
        i++;
        const rawCode = codeLines.join("\n");
        if (lang.toLowerCase() === "mermaid") {
          out.push(`<div class="mermaid-card"><div class="mermaid">${esc(rawCode)}</div></div>`);
        } else {
          out.push(
            `<div class="code-block-wrap">
               <div class="code-block-header"><span>${esc(lang || "code")}</span><button class="copy-btn" type="button">Copier</button></div>
               <pre><code>${esc(rawCode)}</code></pre>
             </div>`
          );
        }
        continue;
      }

      // Headings (### / ####)
      const hMatch = line.match(/^(#{3,4})\s+(.+)$/);
      if (hMatch) {
        const lvl = hMatch[1].length;
        const id = `h-${++headingCounter}`;
        out.push(`<h${lvl} id="${id}">${renderInline(hMatch[2])}</h${lvl}>`);
        i++;
        continue;
      }

      // Blockquote
      if (line.startsWith(">")) {
        const qLines = [];
        while (i < lines.length && lines[i].startsWith(">")) {
          qLines.push(lines[i].replace(/^>\s?/, ""));
          i++;
        }
        out.push(`<blockquote>${qLines.map(renderInline).join("<br>")}</blockquote>`);
        continue;
      }

      // Table
      if (line.includes("|") && i + 1 < lines.length && /^\s*\|?[\s:-]+\|/.test(lines[i + 1])) {
        const parseRow = (r) =>
          r.trim().replace(/^\|/, "").replace(/\|$/, "").split("|").map((c) => c.trim());
        const headers = parseRow(line);
        i += 2;
        const rows = [];
        while (i < lines.length && lines[i].includes("|") && lines[i].trim() !== "") {
          rows.push(parseRow(lines[i]));
          i++;
        }
        out.push(
          `<div class="table-wrap"><table><thead><tr>${headers
            .map((h) => `<th>${renderInline(h)}</th>`)
            .join("")}</tr></thead><tbody>${rows
            .map((r) => `<tr>${r.map((c) => `<td>${renderInline(c)}</td>`).join("")}</tr>`)
            .join("")}</tbody></table></div>`
        );
        continue;
      }

      // Unordered list
      if (/^[-*]\s+/.test(line)) {
        const items = [];
        while (i < lines.length && /^[-*]\s+/.test(lines[i])) {
          items.push(`<li>${renderInline(lines[i].replace(/^[-*]\s+/, ""))}</li>`);
          i++;
        }
        out.push(`<ul>${items.join("")}</ul>`);
        continue;
      }

      // Ordered list
      if (/^\d+\.\s+/.test(line)) {
        const items = [];
        while (i < lines.length && /^\d+\.\s+/.test(lines[i])) {
          items.push(`<li>${renderInline(lines[i].replace(/^\d+\.\s+/, ""))}</li>`);
          i++;
        }
        out.push(`<ol>${items.join("")}</ol>`);
        continue;
      }

      if (line.trim() === "" || line.trim() === "---") {
        i++;
        continue;
      }

      out.push(`<p>${renderInline(line)}</p>`);
      i++;
    }
    return out.join("\n");
  }

  function renderHome() {
    const groups = [...new Set(sections.map((s) => s.group))];
    contentEl.innerHTML = `
      <div class="hero">
        <span class="hero-badge">Version ${esc(report.version)} • ${esc(report.generatedAt)}</span>
        <h1>${esc(report.projectName)} — ${esc(report.portalTitle)}</h1>
        <p>Documentation technique complète générée directement depuis <code>${esc(report.sourceFile)}</code> (source de vérité unique, <strong>${report.totalSections}</strong> sections).</p>
        <div class="meta-grid">
          <div class="info-card"><div class="info-card-title">Mobile</div><div class="info-card-desc">Flutter 3.41 • ONNX Runtime offline • FR / AR (RTL)</div></div>
          <div class="info-card"><div class="info-card-title">IA / ML</div><div class="info-card-desc">EfficientNet-B0 • 87,93 % Acc • Macro F1 0.8729</div></div>
          <div class="info-card"><div class="info-card-title">Backend</div><div class="info-card-desc">FastAPI CPU • Grad-CAM • Docker</div></div>
          <div class="info-card"><div class="info-card-title">Qualité</div><div class="info-card-desc">58/58 tests Python (0 warning) • flutter analyze OK</div></div>
        </div>
      </div>
      <h2>Explorer par thème</h2>
      <div class="card-grid">
        ${groups
          .map((g) => {
            const first = sections.find((s) => s.group === g);
            const count = sections.filter((s) => s.group === g).length;
            return `<a href="#${first.id}" class="info-card" data-sec-id="${first.id}">
              <div class="info-card-title">${esc(g)}</div>
              <div class="info-card-desc">${count} section${count > 1 ? "s" : ""} — ouvrir « ${esc(first.shortTitle)} »</div>
            </a>`;
          })
          .join("")}
      </div>
    `;
    contentEl.querySelectorAll("a[data-sec-id]").forEach((a) => {
      a.addEventListener("click", (e) => {
        e.preventDefault();
        navigateTo(a.dataset.secId);
      });
    });
    prevNextEl.innerHTML = "";
    tocEl.innerHTML = `<span class="toc-link">Page d'accueil</span>`;
    window.PortalNav.buildSidebar(sections, sidebarNavEl, null, navigateTo);
  }

  function enhanceContent() {
    // Copy buttons
    contentEl.querySelectorAll(".copy-btn").forEach((btn) => {
      btn.addEventListener("click", () => {
        const code = btn.closest(".code-block-wrap").querySelector("code").textContent;
        navigator.clipboard?.writeText(code).then(() => {
          btn.textContent = "Copié !";
          setTimeout(() => (btn.textContent = "Copier"), 1500);
        });
      });
    });

    // Dynamic right TOC
    const headings = contentEl.querySelectorAll("h3[id], h4[id]");
    tocEl.innerHTML = headings.length
      ? Array.from(headings)
          .map((h) => `<a href="#${h.id}" class="toc-link depth-${h.tagName === "H4" ? 3 : 2}">${esc(h.textContent)}</a>`)
          .join("")
      : `<span class="toc-link">Aucune sous-section</span>`;

    // Mermaid rendering (with graceful offline fallback)
    const diagrams = contentEl.querySelectorAll(".mermaid");
    if (diagrams.length && window.mermaid) {
      const dark = document.documentElement.getAttribute("data-theme") === "dark";
      window.mermaid.initialize({ startOnLoad: false, theme: dark ? "dark" : "default" });
      window.mermaid.run({ nodes: diagrams }).catch(() => {
        diagrams.forEach((d) => {
          d.insertAdjacentHTML("beforebegin", `<div class="mermaid-fallback">Diagramme Mermaid (source brute) :</div>`);
        });
      });
    } else if (diagrams.length) {
      diagrams.forEach((d) => {
        d.style.whiteSpace = "pre-wrap";
        d.style.fontFamily = "Consolas, monospace";
        d.style.fontSize = "12px";
        d.insertAdjacentHTML(
          "beforebegin",
          `<div class="mermaid-fallback">Mode hors-ligne : source du diagramme Mermaid (connectez-vous à Internet pour le rendu SVG).</div>`
        );
      });
    }
  }

  function navigateTo(secId) {
    closeMobileSidebar();
    if (!secId || secId === "home") {
      history.replaceState(null, "", "#home");
      renderHome();
      window.scrollTo({ top: 0, behavior: "smooth" });
      return;
    }
    const sec = sections.find((s) => s.id === secId);
    if (!sec) {
      renderHome();
      return;
    }
    history.replaceState(null, "", `#${sec.id}`);
    contentEl.innerHTML = `
      <span class="hero-badge">${esc(sec.group)}</span>
      <h1>${esc(sec.title)}</h1>
      ${renderMarkdown(sec.markdown)}
    `;
    window.PortalNav.buildSidebar(sections, sidebarNavEl, sec.id, navigateTo);
    window.PortalNav.buildPrevNext(sections, sec.id, prevNextEl, navigateTo);
    enhanceContent();
    window.scrollTo({ top: 0, behavior: "smooth" });
  }

  // Theme toggle
  const savedTheme = localStorage.getItem("agrismart_docs_theme") || "light";
  document.documentElement.setAttribute("data-theme", savedTheme);
  themeBtn.textContent = savedTheme === "dark" ? "Mode clair" : "Mode sombre";
  themeBtn.addEventListener("click", () => {
    const next = document.documentElement.getAttribute("data-theme") === "dark" ? "light" : "dark";
    document.documentElement.setAttribute("data-theme", next);
    localStorage.setItem("agrismart_docs_theme", next);
    themeBtn.textContent = next === "dark" ? "Mode clair" : "Mode sombre";
    const hash = location.hash.replace("#", "");
    if (hash && hash !== "home") navigateTo(hash);
  });

  // Print
  document.getElementById("btn-print").addEventListener("click", () => window.print());

  // Reading progress & back-to-top
  window.addEventListener("scroll", () => {
    const docH = document.documentElement.scrollHeight - window.innerHeight;
    const pct = docH > 0 ? Math.min(100, (window.scrollY / docH) * 100) : 0;
    progressEl.style.width = `${pct}%`;
    topBtn.classList.toggle("hidden", window.scrollY < 260);
  });
  topBtn.addEventListener("click", () => window.scrollTo({ top: 0, behavior: "smooth" }));

  // Mobile sidebar drawer
  function closeMobileSidebar() {
    sidebarEl.classList.remove("open");
    backdropEl.classList.add("hidden");
  }
  document.getElementById("menu-toggle").addEventListener("click", () => {
    const open = sidebarEl.classList.toggle("open");
    backdropEl.classList.toggle("hidden", !open);
  });
  backdropEl.addEventListener("click", closeMobileSidebar);

  // Search init
  window.PortalSearch.init(
    sections,
    document.getElementById("search-input"),
    document.getElementById("search-results"),
    navigateTo
  );

  // Initial route
  document.querySelectorAll('a[href="#home"]').forEach((a) => {
    a.addEventListener("click", (e) => {
      e.preventDefault();
      navigateTo("home");
    });
  });
  const initHash = location.hash.replace("#", "");
  navigateTo(initHash || "home");
})();
