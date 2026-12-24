/* AgriSmart AI — Phase 6 Offline Inference UI */
(() => {
  const $ = (id) => document.getElementById(id);
  let selectedFile = null;

  function esc(str) {
    return String(str ?? "")
      .replaceAll("&", "&amp;")
      .replaceAll("<", "&lt;")
      .replaceAll(">", "&gt;")
      .replaceAll('"', "&quot;");
  }

  function showError(msg) {
    const box = $("error-box");
    box.textContent = msg;
    box.classList.remove("hidden");
  }

  function clearError() {
    $("error-box").classList.add("hidden");
    $("error-box").textContent = "";
  }

  function setFile(file) {
    clearError();
    if (!file) return;
    selectedFile = file;
    const reader = new FileReader();
    reader.onload = (e) => {
      $("preview-img").src = e.target.result;
      $("preview-img").classList.remove("hidden");
      $("dropzone-prompt").classList.add("hidden");
    };
    reader.readAsDataURL(file);
    $("btn-analyze").disabled = false;
    $("btn-clear").classList.remove("hidden");
  }

  function resetUI() {
    selectedFile = null;
    $("file-input").value = "";
    $("preview-img").src = "";
    $("preview-img").classList.add("hidden");
    $("dropzone-prompt").classList.remove("hidden");
    $("btn-analyze").disabled = true;
    $("btn-clear").classList.add("hidden");
    $("result-content").classList.add("hidden");
    $("result-empty").classList.remove("hidden");
    $("uncertainty-banner").classList.add("hidden");
    $("heatmap-box").classList.add("hidden");
    $("heatmap-img").src = "";
    clearError();
  }

  async function loadModelInfo() {
    const badge = $("status-badge");
    try {
      const resp = await fetch("/api/model-info");
      if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
      const info = await resp.json();
      badge.textContent = "Modèle prêt (CPU)";
      badge.className = "status-pill status-ok";
      $("provisional-banner").classList.toggle("hidden", !info.is_provisional);

      const tm = info.test_metrics || {};
      const items = [
        ["Architecture", info.architecture],
        ["Classes", info.num_classes],
        ["Statut", info.dataset_state],
        ["Accuracy test", tm.accuracy != null ? `${(tm.accuracy * 100).toFixed(2)} %` : "—"],
        ["Macro F1 test", tm.macro_f1 != null ? tm.macro_f1.toFixed(4) : "—"],
        ["Images test", tm.num_samples != null ? tm.num_samples.toLocaleString("fr-FR") : "—"],
      ];
      $("model-info-grid").innerHTML = items.map(([label, val]) => `
        <div class="info-item">
          <div class="info-label">${esc(label)}</div>
          <div class="info-value">${esc(val)}</div>
        </div>
      `).join("");
    } catch (err) {
      badge.textContent = "Modèle indisponible";
      badge.className = "status-pill status-err";
      $("model-info-grid").innerHTML = `<div class="info-item"><span class="muted">Erreur de chargement : ${esc(err.message)}</span></div>`;
    }
  }

  async function analyze() {
    if (!selectedFile) return;
    clearError();
    const btn = $("btn-analyze");
    btn.disabled = true;
    btn.textContent = "Analyse en cours…";

    try {
      const form = new FormData();
      form.append("file", selectedFile, selectedFile.name);
      const explain = $("chk-explain")?.checked ? "true" : "false";
      const resp = await fetch(`/api/predict?explain=${explain}`, { method: "POST", body: form });
      const data = await resp.json().catch(() => ({ detail: `HTTP ${resp.status}` }));
      if (!resp.ok) {
        throw new Error(data.detail || `Erreur HTTP ${resp.status}`);
      }

      $("result-empty").classList.add("hidden");
      $("result-content").classList.remove("hidden");
      $("pred-label-fr").textContent = data.predicted_label_fr;
      $("pred-class").textContent = data.predicted_class;
      $("pred-conf").textContent = `${(data.confidence * 100).toFixed(1)} %`;
      $("pred-latency").textContent = `${data.latency_ms.toFixed(1)} ms (CPU)`;
      $("provisional-banner").classList.toggle("hidden", !data.is_provisional);

      const uncBanner = $("uncertainty-banner");
      if (data.is_uncertain && data.uncertainty_message) {
        uncBanner.textContent = data.uncertainty_message;
        uncBanner.classList.remove("hidden");
      } else {
        uncBanner.classList.add("hidden");
      }

      const hmBox = $("heatmap-box");
      if (data.heatmap_base64) {
        $("heatmap-img").src = data.heatmap_base64;
        hmBox.classList.remove("hidden");
      } else {
        hmBox.classList.add("hidden");
        $("heatmap-img").src = "";
      }

      $("prob-bars").innerHTML = data.probabilities.map((p, idx) => {
        const pct = (p.probability * 100).toFixed(1);
        return `
          <div>
            <div class="prob-row-head">
              <span>${esc(p.label_fr)}</span>
              <strong>${pct} %</strong>
            </div>
            <div class="prob-track">
              <div class="prob-fill ${idx === 0 ? "top" : ""}" style="width:${pct}%"></div>
            </div>
          </div>
        `;
      }).join("");
    } catch (err) {
      showError(`Échec de l'analyse : ${err.message}`);
    } finally {
      btn.disabled = !selectedFile;
      btn.textContent = "Analyser la feuille";
    }
  }

  const dropzone = $("dropzone");
  const fileInput = $("file-input");

  dropzone.addEventListener("click", () => fileInput.click());
  dropzone.addEventListener("dragover", (e) => { e.preventDefault(); dropzone.classList.add("dragover"); });
  dropzone.addEventListener("dragleave", () => dropzone.classList.remove("dragover"));
  dropzone.addEventListener("drop", (e) => {
    e.preventDefault();
    dropzone.classList.remove("dragover");
    if (e.dataTransfer.files?.length) setFile(e.dataTransfer.files[0]);
  });
  fileInput.addEventListener("change", () => {
    if (fileInput.files?.length) setFile(fileInput.files[0]);
  });

  $("btn-camera").addEventListener("click", () => $("camera-input").click());
  $("camera-input").addEventListener("change", () => {
    if ($("camera-input").files?.length) setFile($("camera-input").files[0]);
  });

  $("btn-analyze").addEventListener("click", analyze);
  $("btn-clear").addEventListener("click", resetUI);

  if ("serviceWorker" in navigator) {
    navigator.serviceWorker.register("/sw.js").catch(() => {});
  }

  loadModelInfo();
})();
