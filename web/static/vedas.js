const VEDIC_COLORS = {
  DEITIES: "#c9a227",
  CONCEPTS: "#4a7c59",
  PLACE: "#90cdf4",
};

const corpusSelect = document.getElementById("corpus-select");
const bookSelect = document.getElementById("book-select");
const searchInput = document.getElementById("search-input");
const recordList = document.getElementById("record-list");
const listStatus = document.getElementById("list-status");
const corpusMeta = document.getElementById("corpus-meta");
const recordTitle = document.getElementById("record-title");
const recordMeta = document.getElementById("record-meta");
const recordText = document.getElementById("record-text");
const sourceLink = document.getElementById("source-link");
const analyzeBtn = document.getElementById("analyze-veda-btn");
const analyticsPanel = document.getElementById("analytics-panel");

let currentCorpus = null;
let currentRecord = null;
let searchTimer = null;

function escapeHtml(value) {
  return String(value)
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;");
}

function formatRecordLabel(record) {
  const parts = [];
  if (record.book != null) parts.push(`Book ${record.book}`);
  if (record.hymn != null) parts.push(`Hymn ${record.hymn}`);
  const loc = parts.length ? parts.join(" · ") : record.id;
  return record.title ? `${record.title}` : loc;
}

async function loadCorpora() {
  const response = await fetch("/api/vedas/corpora");
  const corpora = await response.json();
  const sorted = [...corpora].sort(
    (a, b) => (b.available - a.available) || a.name.localeCompare(b.name)
  );
  corpusSelect.innerHTML = sorted
    .map(
      (c) =>
        `<option value="${c.id}" ${c.available ? "" : "disabled"}>
          ${escapeHtml(c.name)} (${c.record_count})
        </option>`
    )
    .join("");

  const firstAvailable = corpora.find((c) => c.available) || corpora[0];
  if (firstAvailable) {
    corpusSelect.value = firstAvailable.id;
    await selectCorpus(firstAvailable.id);
  } else {
    corpusMeta.textContent =
      "No scraped texts yet. Run: python scripts/scrape_vedas.py";
  }
}

async function selectCorpus(corpusId) {
  currentCorpus = corpusId;
  currentRecord = null;
  analyzeBtn.disabled = true;
  analyticsPanel.hidden = true;

  const metaRes = await fetch(`/api/vedas/corpus/${corpusId}`);
  const meta = await metaRes.json();
  corpusMeta.innerHTML = `${escapeHtml(meta.translator)}${
    meta.year ? ` · ${meta.year}` : ""
  } · <a href="${meta.index_url}" target="_blank" rel="noopener">source</a>`;

  bookSelect.innerHTML = '<option value="">All books</option>';
  meta.books.forEach((book) => {
    const opt = document.createElement("option");
    opt.value = String(book);
    opt.textContent = `Book ${book}`;
    bookSelect.appendChild(opt);
  });

  await loadRecords();
}

async function loadRecords() {
  if (!currentCorpus) return;
  const params = new URLSearchParams({ limit: "60" });
  const q = searchInput.value.trim();
  const book = bookSelect.value;
  if (q) params.set("q", q);
  if (book) params.set("book", book);

  listStatus.textContent = "Loading…";
  const response = await fetch(
    `/api/vedas/corpus/${currentCorpus}/records?${params}`
  );
  const data = await response.json();
  listStatus.textContent = `${data.total} hymn${data.total === 1 ? "" : "s"}`;

  if (!data.records.length) {
    recordList.innerHTML =
      '<li class="record-empty">No records. Scrape this corpus first.</li>';
    return;
  }

  recordList.innerHTML = data.records
    .map(
      (r) => `
      <li>
        <button type="button" class="record-btn" data-id="${escapeHtml(r.id)}">
          <span class="record-label">${escapeHtml(formatRecordLabel(r))}</span>
          <span class="record-preview">${escapeHtml(r.preview)}…</span>
        </button>
      </li>`
    )
    .join("");

  recordList.querySelectorAll(".record-btn").forEach((btn) => {
    btn.addEventListener("click", () => loadRecord(btn.dataset.id));
  });
}

async function loadRecord(recordId) {
  const response = await fetch(`/api/vedas/record/${encodeURIComponent(recordId)}`);
  if (!response.ok) return;
  currentRecord = await response.json();
  analyzeBtn.disabled = false;

  recordList.querySelectorAll(".record-btn").forEach((btn) => {
    btn.classList.toggle("active", btn.dataset.id === recordId);
  });

  recordTitle.textContent = currentRecord.title || currentRecord.id;
  const loc = [];
  if (currentRecord.book != null) loc.push(`Book ${currentRecord.book}`);
  if (currentRecord.hymn != null) loc.push(`Hymn ${currentRecord.hymn}`);
  recordMeta.textContent = [
    loc.join(" · "),
    currentRecord.translator,
    `${currentRecord.char_count} characters`,
  ]
    .filter(Boolean)
    .join(" · ");

  recordText.classList.remove("empty-record");
  recordText.textContent = currentRecord.text;

  sourceLink.href = currentRecord.source_url;
  sourceLink.hidden = false;
}

function renderHighlighted(text, entities) {
  const sorted = [...entities].sort((a, b) => a.start - b.start || b.end - a.end);
  let cursor = 0;
  let html = "";
  for (const entity of sorted) {
    if (entity.start < cursor) continue;
    html += escapeHtml(text.slice(cursor, entity.start));
    const color = VEDIC_COLORS[entity.label] || "#e8dfd1";
    html += `<mark style="background:${color}" title="${entity.label}">${escapeHtml(
      text.slice(entity.start, entity.end)
    )}</mark>`;
    cursor = entity.end;
  }
  html += escapeHtml(text.slice(cursor));
  return html;
}

function renderLocations(locations) {
  const container = document.getElementById("locations-list");
  if (!locations?.length) {
    container.innerHTML = '<p class="meta">No mapped place names in this hymn.</p>';
    return;
  }
  container.innerHTML = locations
    .map((loc) => {
      const arch = loc.archaeology || {};
      return `
      <article class="location-card">
        <header>
          <strong>${escapeHtml(loc.matched_text)}</strong>
        </header>
        <p class="modern-name">→ ${escapeHtml(loc.modern_name)}</p>
        <p class="meta">${escapeHtml(loc.region || "")}</p>
        <p>${escapeHtml(arch.summary || "")}</p>
        ${
          arch.notable_sites?.length
            ? `<p><em>Sites:</em> ${escapeHtml(arch.notable_sites.join(", "))}</p>`
            : ""
        }
        ${
          arch.dating
            ? `<p><em>Dating:</em> ${escapeHtml(arch.dating)}</p>`
            : ""
        }
      </article>`;
    })
    .join("");
}

function renderVedicAnalysis(data) {
  document.getElementById("stat-words").textContent = data.word_count;
  document.getElementById("stat-unique").textContent = data.unique_words;
  document.getElementById("stat-lines").textContent = data.line_count;
  document.getElementById("stat-avg").textContent = data.avg_word_length;

  const termsList = document.getElementById("top-terms-list");
  termsList.innerHTML = data.top_terms.length
    ? data.top_terms
        .map(
          (t) =>
            `<li><span>${escapeHtml(t.term)}</span><span class="count">${t.count}×</span></li>`
        )
        .join("")
    : "<li><span>No terms</span></li>";

  const entities = data.entities || [];
  document.getElementById("vedic-highlight").innerHTML = renderHighlighted(
    data.text,
    entities
  );
  renderLocations(data.locations);

  const labels = [...new Set(entities.map((e) => e.label))];
  document.getElementById("vedic-legend").innerHTML = labels
    .map(
      (label) => `
      <li>
        <span style="background:${VEDIC_COLORS[label] || "#ccc"}"></span>
        ${label.charAt(0) + label.slice(1).toLowerCase()}
      </li>`
    )
    .join("");

  document.getElementById("analytics-status").textContent = "Analysis complete";
  analyticsPanel.hidden = false;
}

async function analyzeCurrent() {
  if (!currentRecord?.text) return;
  analyzeBtn.disabled = true;
  analyzeBtn.textContent = "Analyzing…";
  document.getElementById("analytics-status").textContent = "Running…";

  try {
    const response = await fetch("/api/text/analyze", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ text: currentRecord.text }),
    });
    if (!response.ok) throw new Error("failed");
    renderVedicAnalysis(await response.json());
  } catch {
    document.getElementById("analytics-status").textContent = "Analysis failed.";
  } finally {
    analyzeBtn.disabled = false;
    analyzeBtn.textContent = "Analyze text";
  }
}

corpusSelect.addEventListener("change", () => selectCorpus(corpusSelect.value));
bookSelect.addEventListener("change", loadRecords);
searchInput.addEventListener("input", () => {
  clearTimeout(searchTimer);
  searchTimer = setTimeout(loadRecords, 280);
});
analyzeBtn.addEventListener("click", analyzeCurrent);

loadCorpora();
