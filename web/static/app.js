const LABEL_COLORS = {
  PERIODS: "#f6e05e",
  ARTIFACTS: "#fbd38d",
  MATERIALS: "#cbd5e0",
  SITE_REFERENCE: "#c6f6d5",
  CONTEXT: "#e9d8fd",
  METHOD: "#b2f5ea",
  DATE: "#faf089",
  PLACE: "#90cdf4",
};

const LABEL_NAMES = {
  PERIODS: "Periods",
  ARTIFACTS: "Artifacts",
  MATERIALS: "Materials",
  SITE_REFERENCE: "Site refs",
  CONTEXT: "Context",
  METHOD: "Methods",
  DATE: "Dates",
  PLACE: "Places",
};

const input = document.getElementById("input-text");
const analyzeBtn = document.getElementById("analyze-btn");
const clearBtn = document.getElementById("clear-btn");
const resultsPanel = document.getElementById("results-panel");
const emptyState = document.getElementById("empty-state");
const sampleButtons = document.getElementById("sample-buttons");

async function loadSamples() {
  const response = await fetch("/api/samples");
  const samples = await response.json();

  samples.forEach((sample) => {
    const button = document.createElement("button");
    button.type = "button";
    button.textContent = sample.label.replaceAll("_", " ");
    button.addEventListener("click", () => {
      input.value = sample.text;
      analyze();
    });
    sampleButtons.appendChild(button);
  });
}

function escapeHtml(value) {
  return value
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;");
}

function renderHighlightedText(text, entities) {
  const sorted = [...entities].sort((a, b) => a.start - b.start || b.end - a.end);
  let cursor = 0;
  let html = "";

  for (const entity of sorted) {
    if (entity.start < cursor) {
      continue;
    }
    html += escapeHtml(text.slice(cursor, entity.start));
    const color = LABEL_COLORS[entity.label] || "#eee";
    html += `<mark style="background:${color}" title="${entity.label}">${escapeHtml(
      text.slice(entity.start, entity.end)
    )}</mark>`;
    cursor = entity.end;
  }

  html += escapeHtml(text.slice(cursor));
  return html;
}

function renderLegend(entities) {
  const labels = [...new Set(entities.map((entity) => entity.label))];
  const legend = document.getElementById("legend");
  legend.innerHTML = labels
    .map(
      (label) => `
      <li>
        <span style="background:${LABEL_COLORS[label] || "#eee"}"></span>
        ${LABEL_NAMES[label] || label}
      </li>`
    )
    .join("");
}

function renderEntityGroups(entities) {
  const grouped = entities.reduce((acc, entity) => {
    acc[entity.label] = acc[entity.label] || [];
    acc[entity.label].push(entity.text);
    return acc;
  }, {});

  const container = document.getElementById("entity-groups");
  container.innerHTML = Object.entries(grouped)
    .map(
      ([label, values]) => `
      <div class="entity-group">
        <h4>${LABEL_NAMES[label] || label}</h4>
        <ul>${[...new Set(values)].map((value) => `<li>${escapeHtml(value)}</li>`).join("")}</ul>
      </div>`
    )
    .join("");
}

function renderScores(scores) {
  const list = document.getElementById("score-list");
  const entries = Object.entries(scores).sort((a, b) => b[1] - a[1]);
  list.innerHTML = entries
    .map(
      ([label, score]) =>
        `<li><span>${label.replaceAll("_", " ")}</span><strong>${Math.round(
          score * 100
        )}%</strong></li>`
    )
    .join("");
}

function renderLocations(locations) {
  const container = document.getElementById("locations-list");
  if (!locations?.length) {
    container.innerHTML = '<p class="meta">No place names detected in this text.</p>';
    return;
  }

  container.innerHTML = locations
    .map((loc) => {
      const arch = loc.archaeology || {};
      const sites = (arch.notable_sites || []).join(", ");
      const findings = (arch.findings || []).join("; ");
      return `
      <article class="location-card">
        <header>
          <strong>${escapeHtml(loc.matched_text)}</strong>
          <span class="confidence">${escapeHtml(loc.confidence.replaceAll("_", " "))}</span>
        </header>
        <p class="modern-name">→ ${escapeHtml(loc.modern_name)}</p>
        <p class="meta">${escapeHtml(loc.region)} · ${escapeHtml(loc.country)}</p>
        <p>${escapeHtml(arch.summary || "")}</p>
        ${sites ? `<p><em>Sites:</em> ${escapeHtml(sites)}</p>` : ""}
        ${findings ? `<p><em>Findings:</em> ${escapeHtml(findings)}</p>` : ""}
        ${arch.dating ? `<p><em>Dating:</em> ${escapeHtml(arch.dating)}</p>` : ""}
      </article>`;
    })
    .join("");
}

function renderResults(data) {
  const doc = data.document_type;
  document.getElementById("doc-type").textContent = doc.pretty_label;
  document.getElementById("confidence-label").textContent = `${Math.round(
    doc.confidence * 100
  )}% confidence`;
  document.getElementById("confidence-fill").style.width = `${Math.round(
    doc.confidence * 100
  )}%`;
  document.getElementById("status-line").textContent = "Pipeline complete";
  renderScores(doc.scores);

  const datesList = document.getElementById("dates-list");
  datesList.innerHTML = data.dates.length
    ? data.dates
        .map((date) => `<li><span>${escapeHtml(date.raw)}</span><span>${date.kind}</span></li>`)
        .join("")
    : `<li><span>No dates detected</span></li>`;

  const termsList = document.getElementById("terms-list");
  termsList.innerHTML = data.key_terms.length
    ? data.key_terms
        .map(
          (item) =>
            `<li><span>${escapeHtml(item.term)}</span><span class="count">${item.count}×</span></li>`
        )
        .join("")
    : `<li><span>No domain terms found</span></li>`;

  document.getElementById("highlighted-text").innerHTML = renderHighlightedText(
    data.text,
    data.entities
  );
  renderLegend(data.entities);
  renderEntityGroups(data.entities);
  renderLocations(data.locations);

  resultsPanel.hidden = false;
  emptyState.hidden = true;
}

async function analyze() {
  const text = input.value.trim();
  if (!text) {
    return;
  }

  analyzeBtn.disabled = true;
  analyzeBtn.textContent = "Analyzing…";
  document.getElementById("status-line").textContent = "Running pipeline…";

  try {
    const response = await fetch("/api/analyze", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ text }),
    });

    if (!response.ok) {
      throw new Error("Analysis failed");
    }

    renderResults(await response.json());
  } catch (error) {
    document.getElementById("status-line").textContent = "Something went wrong. Try again.";
  } finally {
    analyzeBtn.disabled = false;
    analyzeBtn.textContent = "Analyze text";
  }
}

analyzeBtn.addEventListener("click", analyze);
clearBtn.addEventListener("click", () => {
  input.value = "";
  resultsPanel.hidden = true;
  emptyState.hidden = false;
});

input.addEventListener("keydown", (event) => {
  if ((event.metaKey || event.ctrlKey) && event.key === "Enter") {
    analyze();
  }
});

loadSamples();
