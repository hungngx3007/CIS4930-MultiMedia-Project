// Module 1 UI: sends the form to POST /analyze and shows the JSON report. Display only, no analysis.
"use strict";

const form = document.getElementById("post-form");
const submitButton = document.getElementById("submit");
const errorsBox = document.getElementById("errors");
const results = document.getElementById("results");

const LABEL_CLASSES = {
  "Likely Misleading": "label-misleading",
  "Needs Verification": "label-verify",
  "Supported by Evidence": "label-supported",
  "Insufficient Information": "label-insufficient",
};

function el(tag, text, className) {
  const node = document.createElement(tag);
  if (text !== undefined) node.textContent = text;  // textContent: never inject HTML
  if (className) node.className = className;
  return node;
}

function showErrors(messages) {
  errorsBox.replaceChildren(el("h2", "Please fix the following"));
  const list = el("ul");
  messages.forEach((m) => list.appendChild(el("li", m)));
  errorsBox.appendChild(list);
  errorsBox.hidden = false;
}

function showReport(report) {
  const label = document.getElementById("label");
  label.textContent = report.label;
  label.className = "label " + (LABEL_CLASSES[report.label] || "");
  document.getElementById("risk-score").textContent = report.risk_score;
  document.getElementById("explanation").textContent = report.explanation;

  const rules = document.getElementById("rules");
  rules.replaceChildren();
  if (report.triggered_rules.length === 0) {
    rules.appendChild(el("li", "No rules fired.", "muted"));
  }
  report.triggered_rules.forEach((rule) => {
    const item = el("li");
    const title = [rule.id, rule.name].filter(Boolean).join(": ");
    item.appendChild(el("strong", title));
    item.appendChild(el("span", ` (${rule.effect || "no effect"}, weight ${rule.weight})`, "muted"));
    item.appendChild(el("div", rule.explanation));
    rules.appendChild(item);
  });

  const facts = document.getElementById("facts");
  facts.replaceChildren();
  report.facts.forEach((fact) => {
    const row = el("tr");
    row.appendChild(el("td", fact.name, "mono"));
    row.appendChild(el("td", String(fact.value)));
    row.appendChild(el("td", fact.source));
    row.appendChild(el("td", String(fact.confidence)));
    row.appendChild(el("td", fact.note));
    facts.appendChild(row);
  });

  results.hidden = false;
}

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  errorsBox.hidden = true;
  results.hidden = true;
  submitButton.disabled = true;
  submitButton.textContent = "Analyzing...";
  try {
    const response = await fetch("/analyze", { method: "POST", body: new FormData(form) });
    let data = null;
    try {
      data = await response.json();
    } catch (_) {
      data = null;
    }
    if (!response.ok) {
      showErrors((data && data.errors) || [`The server returned an error (HTTP ${response.status}).`]);
    } else {
      showReport(data);
    }
  } catch (err) {
    showErrors(["Could not reach the server: " + err.message]);
  } finally {
    submitButton.disabled = false;
    submitButton.textContent = "Analyze post";
  }
});
