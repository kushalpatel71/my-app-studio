"use strict";
const form = document.getElementById("rag-form");
const button = document.getElementById("ask-button");
const status = document.getElementById("rag-status");
const result = document.getElementById("rag-result");
const gap = document.getElementById("rag-evidence-gap");
const support = document.getElementById("rag-support");
const citations = document.getElementById("rag-citations");
const retrievedPanel = document.getElementById("retrieved-panel");
const retrieved = document.getElementById("rag-retrieved");
const tracePanel = document.getElementById("trace-panel");
const trace = document.getElementById("rag-trace");

function hasSourceLink(source) {
  return typeof source?.id === "string"
    && /^CBP-S0[1-5]-v[1-9][0-9]*-[a-f0-9]{12}-[1-9][0-9]*$/.test(source.id)
    && typeof source.title === "string" && source.title.trim() !== ""
    && source.url === `/rag/sources/${source.id}`;
}

function addSourceLink(list, source, label) {
  const item = document.createElement("li");
  const link = document.createElement("a");
  link.href = source.url;
  link.textContent = label;
  item.append(link);
  list.append(item);
}

function showRetrieved(passages, scopePassages = []) {
  const ordered = [...scopePassages, ...passages.filter(p => !scopePassages.includes(p))];
  for (const passage of ordered) {
    const ordinal = passage.id.split("-").at(-1);
    addSourceLink(retrieved, passage, `${passage.title} · passage ${ordinal}`);
  }
  retrievedPanel.hidden = !ordered.length;
  retrievedPanel.open = scopePassages.length > 0;
}

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  if (button.getAttribute("aria-disabled") === "true") return;
  const question = document.getElementById("question").value;
  button.setAttribute("aria-disabled", "true");
  status.textContent = "Searching approved documents and generating an answer…";
  result.hidden = true;
  gap.hidden = true;
  support.hidden = true;
  retrievedPanel.hidden = true;
  retrievedPanel.open = false;
  tracePanel.hidden = true;
  tracePanel.open = false;
  retrieved.replaceChildren();
  trace.replaceChildren();
  citations.replaceChildren();
  const controller = new AbortController();
  const timeout = setTimeout(() => controller.abort(), 30000);
  try {
    const response = await fetch("/api/rag/ask", {
      method: "POST", headers: {"Content-Type": "application/json"},
      body: JSON.stringify({question}),
      signal: controller.signal
    });
    const data = await response.json();
    const passages = (Array.isArray(data.trace) ? data.trace : []).filter(hasSourceLink);
    for (const passage of passages) {
      addSourceLink(trace, passage, `${passage.id} · ${passage.metric} ${passage.score}`);
    }
    tracePanel.hidden = !passages.length;
    if (!response.ok) {
      let message = typeof data.detail === "string" ? data.detail : "Question rejected. Check its length and try again.";
      if (typeof data.error_code === "string") message += ` Reference: ${data.error_code}.`;
      if (data.generation === "unavailable" && passages.length) {
        message += " Retrieved passages are still available.";
        showRetrieved(passages);
      }
      status.textContent = message;
      return;
    }
    document.getElementById("rag-answer").textContent = data.answer;
    document.getElementById("answer-heading").textContent = data.insufficient ? "Evidence gap" : "Answer";
    if (data.insufficient) {
      if (data.generation === "not-called") {
        gap.textContent = passages.length
          ? "The search found no passage that met the threshold for answering."
          : "The search returned no passages from the approved guides.";
      } else {
        const scope = passages.filter(p =>
          p.id === data.horsepower_scope_passage_id && Number.isFinite(p.score) && p.score >= 0.30
        );
        gap.textContent = scope.length
          ? "The approved guides do not establish a verified horsepower figure. Modification categories alone cannot verify one."
          : "The passages available for answering do not establish the requested fact.";
        showRetrieved(passages, scope);
      }
      gap.hidden = false;
      status.textContent = "Insufficient evidence.";
    } else {
      for (const source of data.citations.filter(hasSourceLink)) {
        addSourceLink(citations, source, `${source.title} · ${source.id}`);
      }
      support.hidden = !citations.childElementCount;
      status.textContent = support.hidden ? "Answer ready." : "Answer ready. Inspect the supporting passages.";
    }
    result.hidden = false;
  } catch (error) {
    status.textContent = error.name === "AbortError" ? "Request timed out. Please try again later." : "Connection failed. Please try again later.";
  } finally {
    clearTimeout(timeout);
    button.removeAttribute("aria-disabled");
  }
});

const importButton = document.getElementById("import-corpus");
if (importButton) importButton.addEventListener("click", async () => {
  const status = document.getElementById("import-status");
  importButton.disabled = true;
  status.textContent = "Validating and indexing approved documents…";
  try {
    const csrfResponse = await fetch("/api/csrf");
    const csrf = await csrfResponse.json();
    const response = await fetch("/api/rag/import", {
      method: "POST", headers: {"X-CSRF-Token": csrf.csrf_token}
    });
    const data = await response.json();
    status.textContent = response.ok ? `${data.status}: ${data.documents} documents, ${data.chunks} chunks. Reload to update the counter.` : data.detail;
  } catch (_) {
    status.textContent = "Import connection failed. Check server status before retrying.";
  } finally {
    importButton.disabled = false;
  }
});
