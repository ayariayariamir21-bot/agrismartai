/* AgriSmart AI — Phase 4D Local Human Review SPA (100% offline Vanilla ES6) */
(() => {
  const SECTION_META = {
    dashboard: { title: "Tableau de bord", subtitle: "Indicateurs temps réel calculés depuis human_review_v2/" },
    group_a: { title: "Groupe A — Conflits inter-classes", subtitle: "268 clusters (comparaison côte à côte et décision de cluster)" },
    group_b: { title: "Groupe B — Antracnosis", subtitle: "248 images (inspection organe : feuille, fruit, insecte, diapositive…)" },
    group_c: { title: "Groupe C — Tuberculosis", subtitle: "252 images (branches, nœuds, feuilles, filigranes)" },
    group_d: { title: "Groupe D — Autres suspects", subtitle: "629 candidats (similarité visuelle, frontaliers 0.80–0.85, écarts)" },
    canonical_dependencies: { title: "Dépendances canoniques", subtitle: "118 doublons exclus liés à une référence encore en attente" },
    all_images: { title: "Toutes les images", subtitle: "Exploration complète des 12 157 images de classification" },
  };

  const NON_ORGAN_TAGS = ["INSECT_OR_LARVA", "DIAGRAM_OR_SLIDE", "WATERMARKED", "IRRELEVANT_OBJECT"];

  const state = {
    section: "dashboard",
    dashboard: null,
    imagePage: 1,
    imageItems: [],
    imageTotalPages: 1,
    selectedImageId: null,
    clusterPage: 1,
    clusterTotalPages: 1,
    selectedClusterId: null,
    selectedClusterMemberId: null,
    returnToDependentId: null,
    zoom: 1.0,
    rgbaBg: "gray",
    isDirty: false,
  };

  const $ = (id) => document.getElementById(id);

  function esc(str) {
    return String(str ?? "")
      .replaceAll("&", "&amp;")
      .replaceAll("<", "&lt;")
      .replaceAll(">", "&gt;")
      .replaceAll('"', "&quot;");
  }

  function showToast(msg, type = "info") {
    const area = $("toast-area");
    const el = document.createElement("div");
    el.className = `toast toast-${type}`;
    el.textContent = msg;
    area.innerHTML = "";
    area.appendChild(el);
    if (type !== "err") {
      setTimeout(() => { if (el.parentNode) el.remove(); }, 5000);
    }
  }

  function setDirty(flag) {
    state.isDirty = flag;
    $("unsaved-banner").classList.toggle("hidden", !flag);
  }

  function confirmDiscardIfDirty() {
    if (!state.isDirty) return true;
    const ok = window.confirm("Des modifications ne sont pas encore enregistrées. Voulez-vous vraiment quitter cet élément ?");
    if (ok) setDirty(false);
    return ok;
  }

  window.addEventListener("beforeunload", (e) => {
    if (state.isDirty) {
      e.preventDefault();
      e.returnValue = "";
    }
  });

  async function apiGet(url) {
    const resp = await fetch(url);
    if (!resp.ok) {
      const txt = await resp.text();
      throw new Error(`HTTP ${resp.status}: ${txt}`);
    }
    return resp.json();
  }

  async function apiPost(url, body) {
    const resp = await fetch(url, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    });
    const data = await resp.json().catch(() => ({ ok: false, errors: [`HTTP ${resp.status}`] }));
    return { status: resp.status, data };
  }

  function populateSelectOptions(selectId, items, defaultText) {
    const sel = $(selectId);
    if (sel.dataset.loaded === "1") return;
    sel.innerHTML = `<option value="">${esc(defaultText)}</option>` +
      items.map((x) => `<option value="${esc(x)}">${esc(x)}</option>`).join("");
    sel.dataset.loaded = "1";
  }

  async function loadDashboard() {
    const d = await apiGet("/api/dashboard");
    state.dashboard = d;

    $("nav-badge-a").textContent = `${d.cross_class_clusters_unresolved}/${d.cross_class_clusters_total}`;
    $("nav-badge-b").textContent = d.progress.group_b_antracnosis.total;
    $("nav-badge-c").textContent = d.progress.group_c_tuberculosis.total;
    $("nav-badge-d").textContent = d.progress.group_d_other.total;
    $("nav-badge-canon").textContent = d.canonical_dependencies_unresolved;
    $("nav-badge-all").textContent = d.total_classification_images;

    populateSelectOptions("filter-label", d.meta.classes, "Toutes classes");
    populateSelectOptions("filter-source", d.meta.sources, "Toutes sources");
    populateSelectOptions("filter-subtype", d.meta.group_d_subtypes, "Toutes sous-catégories D");

    if (d.session_state && (d.session_state.last_image_id || d.session_state.last_cluster_id)) {
      $("btn-resume").classList.remove("hidden");
    }

    const kpis = [
      { label: "Images classification", value: d.total_classification_images.toLocaleString("fr-FR"), sub: "Périmètre total", cls: "" },
      { label: "File prioritaire", value: d.priority_review_total.toLocaleString("fr-FR"), sub: `${d.reviewed_priority} revues / ${d.pending_priority} en attente`, cls: "kpi-amber" },
      { label: "Track A (olive_leaf) approuvées", value: d.track_a_approved, sub: "Éligibles entraînement", cls: d.track_a_approved > 0 ? "kpi-green" : "kpi-amber" },
      { label: "Track B (olive_tree_health) approuvées", value: d.track_b_approved, sub: "Éligibles entraînement", cls: d.track_b_approved > 0 ? "kpi-green" : "kpi-amber" },
      { label: "Clusters inter-classes", value: `${d.cross_class_clusters_unresolved} / ${d.cross_class_clusters_total}`, sub: `${d.cross_class_clusters_cross_split} inter-splits`, cls: "kpi-red" },
      { label: "Dépendances canoniques", value: `${d.canonical_dependencies_unresolved} / ${d.canonical_dependencies_total}`, sub: "Non résolues", cls: "kpi-red" },
      { label: "Exclues (Phase 4 / Humain)", value: `${d.phase4_mono_class_excluded} / ${d.human_excluded_count}`, sub: "Doublons mono-classe / décisions", cls: "" },
      { label: "Reclassées", value: d.reclassified_count, sub: "RECLASSIFY validées", cls: "" },
      { label: "Filigranes bloqués", value: d.watermarked_flagged_total, sub: "Licence à vérifier", cls: "kpi-red" },
    ];
    $("kpi-grid").innerHTML = kpis.map((k) => `
      <div class="kpi-card ${k.cls}">
        <div class="kpi-label">${esc(k.label)}</div>
        <div class="kpi-value">${esc(k.value)}</div>
        <div class="kpi-sub">${esc(k.sub)}</div>
      </div>
    `).join("");

    const progItems = [
      ["Groupe A — Clusters résolus", d.progress.group_a_clusters],
      ["Groupe A — Images membres revues", d.progress.group_a_images],
      ["Groupe B — Antracnosis", d.progress.group_b_antracnosis],
      ["Groupe C — Tuberculosis", d.progress.group_c_tuberculosis],
      ["Groupe D — Autres suspects", d.progress.group_d_other],
      ["Dépendances canoniques résolues", d.progress.canonical_dependencies],
    ];
    $("progress-list").innerHTML = progItems.map(([label, p]) => {
      const pct = p.total > 0 ? Math.round((p.reviewed / p.total) * 100) : 0;
      return `
        <div>
          <div class="progress-row-head"><span>${esc(label)}</span><strong>${p.reviewed} / ${p.total} (${pct}%)</strong></div>
          <div class="progress-track"><div class="progress-fill ${pct === 100 ? "green" : ""}" style="width:${pct}%"></div></div>
        </div>
      `;
    }).join("");
  }

  function switchSection(section) {
    if (!confirmDiscardIfDirty()) return;
    state.section = section;
    document.querySelectorAll(".nav-item").forEach((b) => {
      b.classList.toggle("active", b.dataset.section === section);
    });
    const meta = SECTION_META[section] || SECTION_META.dashboard;
    $("page-title").textContent = meta.title;
    $("page-subtitle").textContent = meta.subtitle;

    $("view-dashboard").classList.toggle("hidden", section !== "dashboard");
    $("view-group-a").classList.toggle("hidden", section !== "group_a");
    $("view-images").classList.toggle("hidden", section === "dashboard" || section === "group_a");
    $("filter-subtype").classList.toggle("hidden", section !== "group_d");

    apiPost("/api/state", { active_section: section }).catch(() => {});

    if (section === "dashboard") {
      loadDashboard();
    } else if (section === "group_a") {
      state.clusterPage = 1;
      loadClusters();
    } else {
      state.imagePage = 1;
      loadImages();
    }
  }

  async function loadClusters() {
    const params = new URLSearchParams({
      page: state.clusterPage,
      page_size: 20,
      resolution_status: $("cluster-status-filter").value,
      cross_split_only: $("cluster-cross-split-only").checked,
      search: $("cluster-search").value.trim(),
    });
    const data = await apiGet(`/api/clusters?${params}`);
    state.clusterTotalPages = data.total_pages;
    $("cluster-total-label").textContent = `${data.total} clusters`;
    $("cluster-page-info").textContent = `${data.page}/${data.total_pages}`;
    $("cluster-list").innerHTML = data.items.map((c) => `
      <div class="cluster-item ${state.selectedClusterId === c.cluster_id ? "selected" : ""}" data-cid="${esc(c.cluster_id)}">
        <div><strong>${esc(c.cluster_id)}</strong> (n=${c.cluster_size})
          <span class="pill ${c.cluster_resolution_status === "RESOLVED" ? "pill-green" : "pill-amber"}">${esc(c.cluster_resolution_status)}</span>
        </div>
        <div style="margin-top:3px;">
          ${c.is_cross_split ? '<span class="pill pill-red">INTER-SPLITS</span>' : ""}
          ${c.is_transitive_non_clique ? '<span class="pill pill-amber">TRANSITIF</span>' : ""}
        </div>
        <div class="img-card-meta">${esc(c.classes.join(", "))} • ${esc(c.splits.join(", "))}</div>
      </div>
    `).join("") || `<div class="empty-state">Aucun cluster.</div>`;

    document.querySelectorAll(".cluster-item").forEach((el) => {
      el.addEventListener("click", () => {
        if (!confirmDiscardIfDirty()) return;
        loadClusterDetail(el.dataset.cid);
      });
    });
  }

  async function loadClusterDetail(cid, inlineImageId = null) {
    state.selectedClusterId = cid;
    state.selectedClusterMemberId = inlineImageId || null;
    document.querySelectorAll(".cluster-item").forEach((el) => {
      el.classList.toggle("selected", el.dataset.cid === cid);
    });
    const c = await apiGet(`/api/clusters/${cid}`);
    const refLabel = c.members[0]?.original_label || "";

    const memberCards = c.members.map((m) => `
      <div class="member-card ${m.original_label !== refLabel ? "diff-label" : ""} ${state.selectedClusterMemberId === m.image_id ? "active-member" : ""}" data-member-card="${esc(m.image_id)}">
        <img src="/api/images/${esc(m.image_id)}/raw" alt="${esc(m.filename)}" data-open-img="${esc(m.image_id)}">
        <div style="margin-top:5px;">
          <strong>${esc(m.image_id)}</strong>
          <span class="pill ${m.original_label !== refLabel ? "pill-red" : "pill-blue"}">${esc(m.original_label)}</span>
          <span class="pill ${c.is_cross_split ? "pill-amber" : "pill-green"}">${esc(m.original_split)}</span>
        </div>
        <div class="img-card-meta" title="${esc(m.filename)}">${esc(m.filename)}</div>
        <div class="img-card-meta">${m.width}×${m.height} ${esc(m.color_mode)} • ${esc(m.source)}</div>
        <div style="margin-top:4px;">
          Statut : <strong>${esc(m.review.review_status)}</strong> | Décision : <strong>${esc(m.review.approved_decision)}</strong>
        </div>
        <button class="btn btn-sm" style="margin-top:5px;width:100%;" data-inline-img="${esc(m.image_id)}">Annoter cette image</button>
      </div>
    `).join("");

    const pairRows = c.pairs.map((p) => `
      <tr>
        <td>${esc(p.image_id_a)} ↔ ${esc(p.image_id_b)}</td>
        <td>${esc(p.class_a)} (${esc(p.split_a)}) / ${esc(p.class_b)} (${esc(p.split_b)})</td>
        <td>${esc(p.pair_category)}</td>
        <td>${p.mae_128.toFixed(2)}</td>
        <td>${p.rgb_pearson_corr.toFixed(4)}</td>
        <td>${p.grad_pearson_corr.toFixed(4)}</td>
      </tr>
    `).join("");

    $("cluster-detail-panel").innerHTML = `
      <div class="panel-header">
        <div>
          <h2 style="margin:0;">${esc(c.cluster_id)} — ${c.cluster_size} images</h2>
          <div>
            ${c.is_cross_split ? '<span class="pill pill-red">FUITE INTER-SPLITS</span>' : ""}
            ${c.is_transitive_non_clique ? '<span class="pill pill-amber">CLUSTER TRANSITIF NON-CLIQUE (Union-Find)</span>' : ""}
            <span class="pill ${c.cluster_resolution_status === "RESOLVED" ? "pill-green" : "pill-amber"}">${esc(c.cluster_resolution_status)}</span>
          </div>
        </div>
      </div>
      <div class="alert-box alert-blue">
        <strong>Procédure sécurisée en 2 étapes :</strong><br>
        <strong>Étape 1 :</strong> Cliquez sur <em>Annoter cette image</em> sur chaque membre (<code>EXCLUDE</code> pour les copies redondantes/erronées ; <code>KEEP</code> ou <code>RECLASSIFY</code> avec <code>Track A/B = PENDING</code> tant que le cluster est <code>UNRESOLVED</code>).<br>
        <strong>Étape 2 :</strong> Enregistrez la décision de cluster en <code>RESOLVED</code> (<code>SAME_CONDITION</code> si même photo/condition, <code>DIFFERENT_CONDITIONS</code> si cluster transitif avec photos distinctes), puis repassez les pistes éligibles du survivant à <code>APPROVE</code>.
      </div>
      ${c.is_transitive_non_clique ? `<div class="alert-box alert-amber">Attention : ce cluster est relié par transitivité Union-Find (toutes les paires internes ne sont pas des doublons confirmés directs). Vérifiez chaque image attentivement.</div>` : ""}
      <div class="cluster-members-grid">${memberCards}</div>
      <div id="cluster-inline-inspector" class="inline-inspector-box hidden"></div>
      <h3>Métriques de similarité par paire</h3>
      <table class="pair-table">
        <thead><tr><th>Paire</th><th>Classes / Splits</th><th>Catégorie</th><th>MAE</th><th>RGB r</th><th>Grad r</th></tr></thead>
        <tbody>${pairRows || '<tr><td colspan="6">Aucune paire directe enregistrée.</td></tr>'}</tbody>
      </table>
      <h3>Décision au niveau du cluster (ne réécrit jamais automatiquement les images)</h3>
      <div class="form-grid">
        <div class="form-group">
          <label>Statut de résolution</label>
          <select id="clu-res-status">
            <option value="UNRESOLVED" ${c.cluster_resolution_status === "UNRESOLVED" ? "selected" : ""}>UNRESOLVED</option>
            <option value="RESOLVED" ${c.cluster_resolution_status === "RESOLVED" ? "selected" : ""}>RESOLVED</option>
          </select>
        </div>
        <div class="form-group">
          <label>Décision de cluster</label>
          <select id="clu-decision">
            <option value="PENDING" ${c.cluster_decision === "PENDING" ? "selected" : ""}>PENDING</option>
            <option value="SAME_CONDITION" ${c.cluster_decision === "SAME_CONDITION" ? "selected" : ""}>SAME_CONDITION</option>
            <option value="DIFFERENT_CONDITIONS" ${c.cluster_decision === "DIFFERENT_CONDITIONS" ? "selected" : ""}>DIFFERENT_CONDITIONS</option>
            <option value="CANNOT_DETERMINE" ${c.cluster_decision === "CANNOT_DETERMINE" ? "selected" : ""}>CANNOT_DETERMINE</option>
            <option value="REQUIRES_EXPERT_REVIEW" ${c.cluster_decision === "REQUIRES_EXPERT_REVIEW" ? "selected" : ""}>REQUIRES_EXPERT_REVIEW</option>
          </select>
        </div>
        <div class="form-group full">
          <label>Notes du réviseur</label>
          <textarea id="clu-notes" rows="3">${esc(c.reviewer_notes)}</textarea>
        </div>
      </div>
      <button id="btn-save-cluster" class="btn btn-primary">Enregistrer la décision de cluster</button>
    `;

    document.querySelectorAll("[data-open-img]").forEach((img) => {
      img.addEventListener("click", () => openFullscreen(img.dataset.openImg));
    });
    document.querySelectorAll("[data-inline-img]").forEach((btn) => {
      btn.addEventListener("click", async () => {
        if (!confirmDiscardIfDirty()) return;
        const targetId = btn.dataset.inlineImg;
        await openClusterMemberInline(cid, targetId, true);
      });
    });

    if (inlineImageId) {
      await openClusterMemberInline(cid, inlineImageId, false);
    }

    $("btn-save-cluster").addEventListener("click", async () => {
      const { status, data } = await apiPost(`/api/clusters/${cid}/decision`, {
        cluster_resolution_status: $("clu-res-status").value,
        cluster_decision: $("clu-decision").value,
        reviewer_notes: $("clu-notes").value,
      });
      if (status === 200 && data.ok) {
        showToast(`Cluster ${cid} enregistré avec succès.`, "ok");
        setDirty(false);
        await loadDashboard();
        await loadClusters();
        await loadClusterDetail(cid, state.selectedClusterMemberId);
      } else {
        showToast(`Validation refusée : ${(data.errors || ["Erreur inconnue"]).join(" | ")}`, "err");
      }
    });
  }

  async function openClusterMemberInline(cid, targetId, shouldScroll = false) {
    state.selectedClusterMemberId = targetId;
    state.zoom = 1.0;
    setDirty(false);
    document.querySelectorAll("[data-member-card]").forEach((el) => {
      el.classList.toggle("active-member", el.dataset.memberCard === targetId);
    });
    const item = await apiGet(`/api/images/${targetId}`);
    const box = $("cluster-inline-inspector");
    if (!box) return;
    box.classList.remove("hidden");
    renderImageInspector(box, item, { mode: "cluster_inline", clusterId: cid });
    if (shouldScroll) {
      box.scrollIntoView({ behavior: "smooth", block: "nearest" });
    }
  }

  async function loadImages() {
    const params = new URLSearchParams({
      section: state.section,
      page: state.imagePage,
      page_size: 24,
      search: $("filter-search").value.trim(),
      original_label: $("filter-label").value,
      original_split: $("filter-split").value,
      source: $("filter-source").value,
      visible_organ: $("filter-organ").value,
      review_status: $("filter-status").value,
      approved_decision: $("filter-decision").value,
      track_a: $("filter-track-a").value,
      track_b: $("filter-track-b").value,
      group_d_subtype: state.section === "group_d" ? $("filter-subtype").value : "",
      shortcut_flag: $("filter-shortcut").value,
      cluster_id: $("filter-cluster").value.trim(),
    });
    const data = await apiGet(`/api/images?${params}`);
    state.imageItems = data.items;
    state.imageTotalPages = data.total_pages;
    state.imagePage = data.page;
    $("images-total-label").textContent = `${data.total.toLocaleString("fr-FR")} images`;
    $("img-page-info").textContent = `${data.page}/${data.total_pages}`;

    $("image-grid").innerHTML = data.items.map((it) => {
      const revPill = it.review.review_status === "REVIEWED"
        ? '<span class="pill pill-green">REVUE</span>'
        : '<span class="pill pill-amber">ATTENTE</span>';
      const wmPill = it.watermark_flag ? '<span class="pill pill-red">FILIGRANE</span>' : "";
      const p4Pill = it.phase4_decision === "EXCLUDE" ? '<span class="pill pill-red">EXCL P4</span>' : "";
      return `
        <div class="img-card ${state.selectedImageId === it.image_id ? "selected" : ""}" data-id="${esc(it.image_id)}">
          <img src="/api/images/${esc(it.image_id)}/raw" alt="${esc(it.filename)}" loading="lazy">
          <div class="img-card-body">
            <div class="img-card-id">${esc(it.image_id)}</div>
            <div class="img-card-meta">${esc(it.original_label)} • ${esc(it.original_split)}</div>
            <div class="img-card-meta">${it.width}×${it.height} ${esc(it.color_mode)}</div>
            <div>${revPill}${wmPill}${p4Pill}</div>
          </div>
        </div>
      `;
    }).join("") || `<div class="empty-state">Aucune image ne correspond aux filtres.</div>`;

    document.querySelectorAll(".img-card").forEach((card) => {
      card.addEventListener("click", () => {
        if (!confirmDiscardIfDirty()) return;
        selectImage(card.dataset.id);
      });
    });
  }

  function applyZoom(containerEl) {
    const root = containerEl || document;
    const img = root.querySelector('[data-role="inspect-img"]');
    if (img) img.style.transform = `scale(${state.zoom})`;
    const lbl = root.querySelector('[data-role="zoom-label"]');
    if (lbl) lbl.textContent = `${Math.round(state.zoom * 100)}%`;
  }

  function openFullscreen(imageId) {
    $("modal-title").textContent = `Aperçu haute résolution — ${imageId}`;
    $("modal-img").src = `/api/images/${imageId}/raw`;
    $("modal-canvas").className = `modal-canvas ${state.rgbaBg === "checker" ? "bg-checker" : "bg-gray"}`;
    $("fullscreen-modal").classList.remove("hidden");
  }

  async function selectImage(imageId, opts = {}) {
    if (!opts.keepReturnBreadcrumb && state.returnToDependentId && imageId !== state.returnToDependentId) {
      state.returnToDependentId = null;
    }
    state.selectedImageId = imageId;
    state.zoom = 1.0;
    setDirty(false);
    document.querySelectorAll(".img-card").forEach((c) => c.classList.toggle("selected", c.dataset.id === imageId));

    const item = await apiGet(`/api/images/${imageId}`);
    renderImageInspector($("inspector-panel"), item, { mode: "standard" });
  }

  function renderImageInspector(containerEl, item, options = { mode: "standard" }) {
    const mode = options.mode || "standard";
    const isInline = mode === "cluster_inline";
    const rev = item.review;
    const classesOpts = (state.dashboard?.meta.classes || []).filter((c) => c !== item.original_label);

    const blocksHtml = [];
    if (item.blocks.watermark_flagged) {
      blocksHtml.push(`<div class="alert-box alert-red"><strong>BLOCAGE LICENCE / FILIGRANE :</strong> ${esc(item.watermark_flag)}. APPROVE interdit sur Track A et Track B.</div>`);
    }
    if (item.blocks.in_unresolved_cross_class_cluster) {
      blocksHtml.push(`<div class="alert-box alert-red"><strong>BLOCAGE CONFLIT INTER-CLASSES :</strong> Membre du cluster ${esc(item.cluster_id)} non résolu.</div>`);
    }
    if (item.blocks.canonical_is_pending) {
      blocksHtml.push(`<div class="alert-box alert-amber"><strong>DÉPENDANCE CANONIQUE NON RÉSOLUE :</strong> L'image de référence ${esc(item.canonical_image_id)} est encore en attente. Révisez d'abord la référence avant de retenir ou d'approuver ce doublon.</div>`);
    } else if (item.blocks.canonical_is_active) {
      const cSplit = item.canonical_reference?.original_split || "";
      blocksHtml.push(`<div class="alert-box alert-red"><strong>DOUBLON MONO-CLASSE VERROUILLÉ :</strong> La référence canonique ${esc(item.canonical_image_id)} (${esc(cSplit)}) est déjà retenue. Ce doublon doit rester <code>EXCLUDE</code> (sauf si ${esc(item.canonical_image_id)} est exclu en premier).</div>`);
    } else if (item.blocks.active_rescued_siblings?.length) {
      blocksHtml.push(`<div class="alert-box alert-red"><strong>DOUBLON MONO-CLASSE VERROUILLÉ :</strong> Un autre doublon du groupe canonique ${esc(item.canonical_image_id)} est déjà sauvé et actif (${esc(item.blocks.active_rescued_siblings.join(", "))}). Excluez-le d'abord avant de retenir cette copie.</div>`);
    } else if (item.blocks.canonical_is_excluded) {
      blocksHtml.push(`<div class="alert-box alert-green"><strong>RÉFÉRENCE CANONIQUE EXCLUE (SAUVETAGE DÉBLOQUÉ) :</strong> ${esc(item.canonical_image_id)} a été exclue. Cette image peut être évaluée pour <code>KEEP</code> / <code>RECLASSIFY</code> et <code>APPROVE</code> selon les règles habituelles.</div>`);
    }
    if (item.blocks.active_rescued_dependents?.length) {
      blocksHtml.push(`<div class="alert-box alert-red"><strong>RÉACTIVATION CANONIQUE BLOQUÉE :</strong> Un doublon dépendant a déjà été sauvé et reste actif (${esc(item.blocks.active_rescued_dependents.join(", "))}). Excluez-le d'abord avant de réactiver cette référence canonique.</div>`);
    }

    const canonHtml = item.canonical_reference ? `
      <div class="card" style="padding:10px;background:#f8fafc;">
        <strong>Référence canonique : ${esc(item.canonical_reference.image_id)}</strong>
        (${esc(item.canonical_reference.original_label)} • ${esc(item.canonical_reference.original_split)} • Statut : ${esc(item.canonical_reference.review_status)} • Décision : ${esc(item.canonical_reference.approved_decision)})
        <div class="compare-strip">
          <div class="compare-card">
            <img src="/api/images/${esc(item.canonical_reference.image_id)}/raw" alt="canonique">
            <div>${esc(item.canonical_reference.filename)}</div>
          </div>
        </div>
        ${!isInline ? `
          <div class="canon-actions">
            <button type="button" class="btn btn-sm btn-secondary" data-open-canon="${esc(item.canonical_reference.image_id)}">Ouvrir l'image canonique (${esc(item.canonical_reference.image_id)})</button>
          </div>
        ` : ""}
      </div>
    ` : "";

    const partnersHtml = (item.similarity_partners || []).length ? `
      <div class="card" style="padding:10px;background:#f8fafc;">
        <strong>Paires similaires (${item.similarity_partners.length})</strong>
        <div class="compare-strip">
          ${item.similarity_partners.slice(0, 4).map((p) => `
            <div class="compare-card">
              <img src="/api/images/${esc(p.partner_id)}/raw" alt="${esc(p.partner_filename)}">
              <div><strong>${esc(p.partner_id)}</strong> (${esc(p.partner_label)} • ${esc(p.partner_split)})</div>
              <div>${esc(p.pair_category)}</div>
              <div>MAE=${p.mae_128.toFixed(2)} • r=${p.rgb_pearson_corr.toFixed(4)}</div>
            </div>
          `).join("")}
        </div>
      </div>
    ` : "";

    const headerHtml = isInline ? `
      <div class="inline-inspector-header">
        <strong>Annotation inline — ${esc(item.image_id)} (${esc(item.original_label)} • ${esc(item.original_split)})</strong>
        <button type="button" class="btn btn-sm btn-secondary" data-role="close-inline">Fermer</button>
      </div>
    ` : (state.returnToDependentId && state.returnToDependentId !== item.image_id ? `
      <div class="canon-actions" style="margin-top:0;margin-bottom:8px;">
        <button type="button" class="btn btn-sm btn-secondary" data-role="return-dep">← Revenir à l'image dépendante (${esc(state.returnToDependentId)})</button>
      </div>
    ` : "");

    const isJumpedCanon = !isInline && Boolean(state.returnToDependentId && state.returnToDependentId !== item.image_id);

    const actionsHtml = isInline
      ? `<button type="submit" class="btn btn-primary" data-submit-action="save" style="width:100%;">Enregistrer la décision</button>`
      : isJumpedCanon
        ? `<div class="form-actions">
             <button type="submit" class="btn btn-primary" data-submit-action="save">Enregistrer la décision</button>
             <button type="submit" class="btn btn-secondary" data-submit-action="save-return">Enregistrer &amp; Revenir →</button>
           </div>`
        : `<div class="form-actions">
             <button type="submit" class="btn btn-primary" data-submit-action="save">Enregistrer la décision</button>
             <button type="submit" class="btn btn-secondary" data-submit-action="save-next">Enregistrer &amp; Suivant →</button>
           </div>`;

    containerEl.innerHTML = `
      ${headerHtml}
      <div class="viewer-toolbar">
        <div>
          ${!isInline ? `<button type="button" class="btn btn-sm" data-role="prev-img">← Préc.</button>
          <button type="button" class="btn btn-sm" data-role="next-img">Suiv. →</button>` : ""}
        </div>
        <div>
          <button type="button" class="btn btn-sm" data-role="zoom-out">−</button>
          <span data-role="zoom-label" style="font-size:12px;margin:0 4px;">100%</span>
          <button type="button" class="btn btn-sm" data-role="zoom-in">+</button>
          <button type="button" class="btn btn-sm" data-role="zoom-reset">100%</button>
          <button type="button" class="btn btn-sm" data-role="toggle-bg">Fond RGBA</button>
          <button type="button" class="btn btn-sm" data-role="fullscreen">Plein écran</button>
        </div>
      </div>

      <div data-role="viewer-stage" class="viewer-stage ${state.rgbaBg === "checker" ? "bg-checker" : "bg-gray"}">
        <img data-role="inspect-img" src="/api/images/${esc(item.image_id)}/raw" alt="${esc(item.filename)}">
      </div>

      ${blocksHtml.join("")}

      <table class="meta-table">
        <tr><th>image_id</th><td><strong>${esc(item.image_id)}</strong></td></tr>
        <tr><th>filename</th><td>${esc(item.filename)}</td></tr>
        <tr><th>original_label (immuable)</th><td><span class="pill pill-blue">${esc(item.original_label)}</span></td></tr>
        <tr><th>original_split (immuable)</th><td>${esc(item.original_split)}</td></tr>
        <tr><th>source</th><td>${esc(item.source)}</td></tr>
        <tr><th>dimensions / mode</th><td>${item.width}×${item.height} • ${esc(item.color_mode)} (${(item.file_size_bytes / 1024).toFixed(1)} Ko)</td></tr>
        <tr><th>cluster_id</th><td>${esc(item.cluster_id || "—")}</td></tr>
        <tr><th>Décision Phase 4</th><td>${esc(item.phase4_decision)} ${item.phase4_reason ? `— ${esc(item.phase4_reason)}` : ""}</td></tr>
        <tr><th>Statut revue v2</th><td><strong>${esc(rev.review_status)}</strong> ${rev.updated_at_utc ? `(${esc(rev.updated_at_utc)})` : ""}</td></tr>
      </table>

      ${canonHtml}
      ${partnersHtml}

      <form data-role="decision-form">
        <div class="form-grid">
          <div class="form-group">
            <label>Organe visible (visible_organ)</label>
            <select data-field="organ">
              ${["UNKNOWN", "LEAF", "FRUIT", "BRANCH", "TRUNK", "MULTIPLE"].map((o) =>
                `<option value="${o}" ${rev.visible_organ === o ? "selected" : ""}>${o}</option>`
              ).join("")}
            </select>
          </div>
          <div class="form-group">
            <label>Revue diagnostic (condition_review)</label>
            <select data-field="cond">
              ${["PENDING_EXPERT_REVIEW", "CONFIRMED", "NOT_CONFIRMED", "UNCERTAIN", "NOT_ASSESSABLE"].map((c) =>
                `<option value="${c}" ${rev.condition_review === c ? "selected" : ""}>${c}</option>`
              ).join("")}
            </select>
          </div>
          <div class="form-group full">
            <label>Anomalies / Contenus non-organes</label>
            <div class="tag-checks">
              ${NON_ORGAN_TAGS.map((t) =>
                `<label><input type="checkbox" class="f-tag" value="${t}" ${rev.non_organ_tags.includes(t) ? "checked" : ""}> ${t}</label>`
              ).join("")}
            </div>
          </div>
          <div class="form-group">
            <label>Décision de curation</label>
            <select data-field="decision">
              ${["NEEDS_MORE_INFORMATION", "KEEP", "EXCLUDE", "RECLASSIFY"].map((d) =>
                `<option value="${d}" ${rev.approved_decision === d ? "selected" : ""}>${d}</option>`
              ).join("")}
            </select>
          </div>
          <div class="form-group">
            <label>Nouvelle classe (si RECLASSIFY)</label>
            <select data-field="new-label" ${rev.approved_decision === "RECLASSIFY" ? "" : "disabled"}>
              <option value="">—</option>
              ${classesOpts.map((c) => `<option value="${esc(c)}" ${rev.approved_new_label === c ? "selected" : ""}>${esc(c)}</option>`).join("")}
            </select>
          </div>
          <div class="form-group">
            <label>Éligibilité Track A (olive_leaf)</label>
            <select data-field="track-a">
              ${["PENDING", "APPROVE", "REJECT"].map((v) =>
                `<option value="${v}" ${rev.track_a_eligibility === v ? "selected" : ""}>${v}</option>`
              ).join("")}
            </select>
          </div>
          <div class="form-group">
            <label>Éligibilité Track B (olive_tree_health)</label>
            <select data-field="track-b">
              ${["PENDING", "APPROVE", "REJECT"].map((v) =>
                `<option value="${v}" ${rev.track_b_eligibility === v ? "selected" : ""}>${v}</option>`
              ).join("")}
            </select>
          </div>
          <div class="form-group full">
            <label>Justification / Notes du réviseur</label>
            <textarea data-field="notes" rows="3" placeholder="Obligatoire pour EXCLUDE, RECLASSIFY et APPROVE">${esc(rev.reviewer_justification)}</textarea>
          </div>
        </div>
        ${actionsHtml}
      </form>
    `;

    const q = (sel) => containerEl.querySelector(sel);
    q('[data-role="zoom-in"]').addEventListener("click", () => { state.zoom = Math.min(4, state.zoom + 0.25); applyZoom(containerEl); });
    q('[data-role="zoom-out"]').addEventListener("click", () => { state.zoom = Math.max(0.5, state.zoom - 0.25); applyZoom(containerEl); });
    q('[data-role="zoom-reset"]').addEventListener("click", () => { state.zoom = 1.0; applyZoom(containerEl); });
    q('[data-role="fullscreen"]').addEventListener("click", () => openFullscreen(item.image_id));
    q('[data-role="toggle-bg"]').addEventListener("click", () => {
      state.rgbaBg = state.rgbaBg === "gray" ? "checker" : "gray";
      q('[data-role="viewer-stage"]').className = `viewer-stage ${state.rgbaBg === "checker" ? "bg-checker" : "bg-gray"}`;
    });

    const closeBtn = q('[data-role="close-inline"]');
    if (closeBtn) {
      closeBtn.addEventListener("click", () => {
        if (!confirmDiscardIfDirty()) return;
        state.selectedClusterMemberId = null;
        containerEl.classList.add("hidden");
        containerEl.innerHTML = "";
        document.querySelectorAll("[data-member-card]").forEach((el) => el.classList.remove("active-member"));
      });
    }

    const openCanonBtn = q("[data-open-canon]");
    if (openCanonBtn) {
      openCanonBtn.addEventListener("click", () => {
        if (!confirmDiscardIfDirty()) return;
        state.returnToDependentId = item.image_id;
        selectImage(openCanonBtn.dataset.openCanon, { keepReturnBreadcrumb: true });
      });
    }

    const retDepBtn = q('[data-role="return-dep"]');
    if (retDepBtn) {
      retDepBtn.addEventListener("click", () => {
        if (!confirmDiscardIfDirty()) return;
        const depId = state.returnToDependentId;
        state.returnToDependentId = null;
        selectImage(depId);
      });
    }

    if (!isInline) {
      const curIdx = state.imageItems.findIndex((x) => x.image_id === item.image_id);
      q('[data-role="prev-img"]').addEventListener("click", () => {
        if (curIdx > 0 && confirmDiscardIfDirty()) selectImage(state.imageItems[curIdx - 1].image_id);
      });
      q('[data-role="next-img"]').addEventListener("click", () => {
        if (curIdx >= 0 && curIdx < state.imageItems.length - 1 && confirmDiscardIfDirty()) {
          selectImage(state.imageItems[curIdx + 1].image_id);
        }
      });
    }

    const form = q('[data-role="decision-form"]');
    const fOrgan = q('[data-field="organ"]');
    const fCond = q('[data-field="cond"]');
    const fDecision = q('[data-field="decision"]');
    const fNewLabel = q('[data-field="new-label"]');
    const fTrackA = q('[data-field="track-a"]');
    const fTrackB = q('[data-field="track-b"]');
    const fNotes = q('[data-field="notes"]');

    form.addEventListener("change", () => setDirty(true));
    form.addEventListener("input", () => setDirty(true));
    fDecision.addEventListener("change", () => {
      const isReclass = fDecision.value === "RECLASSIFY";
      fNewLabel.disabled = !isReclass;
      if (!isReclass) fNewLabel.value = "";
    });

    form.addEventListener("submit", async (e) => {
      e.preventDefault();
      const submitAction = e.submitter?.dataset?.submitAction || "save";
      const decVal = fDecision.value;
      if (decVal === "EXCLUDE" || decVal === "RECLASSIFY") {
        const ok = window.confirm(`Confirmer l'enregistrement de la décision '${decVal}' pour ${item.image_id} ?`);
        if (!ok) return;
      }
      const tags = Array.from(containerEl.querySelectorAll(".f-tag:checked")).map((c) => c.value);
      const payload = {
        original_label: item.original_label,
        original_split: item.original_split,
        visible_organ: fOrgan.value,
        non_organ_tags: tags,
        condition_review: fCond.value,
        approved_decision: decVal,
        approved_new_label: fNewLabel.value,
        track_a_eligibility: fTrackA.value,
        track_b_eligibility: fTrackB.value,
        reviewer_justification: fNotes.value,
      };
      const { status, data } = await apiPost(`/api/images/${item.image_id}/decision`, payload);
      if (status === 200 && data.ok) {
        setDirty(false);
        showToast(`Enregistré : ${item.image_id} (${decVal})`, "ok");
        await loadDashboard();
        if (isInline) {
          await loadClusters();
          await loadClusterDetail(options.clusterId, item.image_id);
        } else if (submitAction === "save-return" && state.returnToDependentId) {
          const depId = state.returnToDependentId;
          state.returnToDependentId = null;
          await loadImages();
          await selectImage(depId);
        } else if (submitAction === "save-next") {
          const curIdx = state.imageItems.findIndex((x) => x.image_id === item.image_id);
          const prevPage = state.imagePage;
          await loadImages();
          const newIdx = state.imageItems.findIndex((x) => x.image_id === item.image_id);
          if (newIdx >= 0) {
            if (newIdx < state.imageItems.length - 1) {
              await selectImage(state.imageItems[newIdx + 1].image_id);
            } else if (state.imagePage < state.imageTotalPages) {
              state.imagePage++;
              await loadImages();
              if (state.imageItems.length) {
                await selectImage(state.imageItems[0].image_id);
              }
            } else {
              await selectImage(item.image_id);
              showToast("Fin de la liste atteinte.", "info");
            }
          } else if (curIdx >= 0 && curIdx < state.imageItems.length && state.imagePage === prevPage) {
            await selectImage(state.imageItems[curIdx].image_id);
          } else if (state.imageItems.length > 0) {
            await selectImage(state.imageItems[0].image_id);
            if (state.imagePage < prevPage) {
              showToast("Fin de la page atteinte — retour aux éléments restants.", "info");
            }
          } else {
            state.selectedImageId = null;
            $("inspector-panel").innerHTML = '<div class="empty-state">Toutes les images de cette vue filtrée ont été traitées.</div>';
            showToast("Fin de la liste atteinte.", "info");
          }
        } else {
          await loadImages();
          await selectImage(item.image_id, { keepReturnBreadcrumb: isJumpedCanon });
        }
      } else {
        showToast(`Validation refusée : ${(data.errors || ["Erreur inconnue"]).join(" | ")}`, "err");
      }
    });
  }

  // Event bindings
  document.querySelectorAll(".nav-item").forEach((btn) => {
    btn.addEventListener("click", () => switchSection(btn.dataset.section));
  });
  $("btn-refresh").addEventListener("click", () => loadDashboard());
  $("btn-resume").addEventListener("click", () => {
    const s = state.dashboard?.session_state || {};
    if (s.last_cluster_id) {
      switchSection("group_a");
      loadClusterDetail(s.last_cluster_id);
    } else if (s.last_image_id) {
      switchSection("all_images");
      $("filter-search").value = s.last_image_id;
      loadImages().then(() => selectImage(s.last_image_id));
    }
  });

  $("btn-cluster-filter").addEventListener("click", () => { state.clusterPage = 1; loadClusters(); });
  $("cluster-prev-page").addEventListener("click", () => { if (state.clusterPage > 1) { state.clusterPage--; loadClusters(); } });
  $("cluster-next-page").addEventListener("click", () => { if (state.clusterPage < state.clusterTotalPages) { state.clusterPage++; loadClusters(); } });

  $("btn-apply-filters").addEventListener("click", () => { state.imagePage = 1; loadImages(); });
  $("btn-reset-filters").addEventListener("click", () => {
    ["filter-search", "filter-label", "filter-split", "filter-source", "filter-organ", "filter-status",
     "filter-decision", "filter-track-a", "filter-track-b", "filter-subtype", "filter-shortcut", "filter-cluster"]
      .forEach((id) => { $(id).value = ""; });
    state.imagePage = 1;
    loadImages();
  });
  $("img-prev-page").addEventListener("click", () => { if (state.imagePage > 1) { state.imagePage--; loadImages(); } });
  $("img-next-page").addEventListener("click", () => { if (state.imagePage < state.imageTotalPages) { state.imagePage++; loadImages(); } });

  function closeModal() { $("fullscreen-modal").classList.add("hidden"); }
  $("modal-close").addEventListener("click", closeModal);
  $("modal-close-bg").addEventListener("click", closeModal);
  document.addEventListener("keydown", (e) => { if (e.key === "Escape") closeModal(); });

  // Initial load
  loadDashboard().catch((err) => showToast(`Erreur de chargement initial : ${err.message}`, "err"));
})();
