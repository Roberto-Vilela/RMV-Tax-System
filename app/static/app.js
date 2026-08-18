const STEP_NAMES = ["Personal Info", "Income", "Deductions", "Dependents", "Review"];
const STEP_TITLES = ["Personal Information", "Income", "Deductions", "Dependents & Payments", "Review & Print"];
let step = 0;
let latestResult = null;
const form = document.getElementById("taxForm");
const stepsEl = document.getElementById("steps");
const prevBtn = document.getElementById("prevBtn");
const nextBtn = document.getElementById("nextBtn");

STEP_NAMES.forEach((name, index) => {
  const item = document.createElement("span");
  item.textContent = name;
  item.dataset.step = index;
  stepsEl.appendChild(item);
});

function fmt(value) { return "$" + Number(value || 0).toLocaleString("en-US", { maximumFractionDigits: 0 }); }
function escapeHtml(value) { return String(value).replace(/[&<>"']/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;","\"":"&quot;","'":"&#39;"}[c])); }

function showStep(index) {
  step = index;
  document.querySelectorAll(".step").forEach(field => { field.hidden = Number(field.dataset.step) !== index; });
  [...stepsEl.children].forEach((item, i) => item.classList.toggle("active", i === index));
  document.getElementById("stepTitle").textContent = STEP_TITLES[index];
  document.getElementById("stepCount").textContent = `Step ${index + 1} of ${STEP_NAMES.length}`;
  document.getElementById("progressFill").style.width = `${((index + 1) / STEP_NAMES.length) * 100}%`;
  prevBtn.disabled = index === 0;
  nextBtn.textContent = index === STEP_NAMES.length - 1 ? "Recalculate" : `Continue to ${STEP_NAMES[index + 1]} →`;
  if (index === STEP_NAMES.length - 1) compute();
}

function collect() {
  const data = Object.fromEntries(new FormData(form).entries());
  const numeric = ["wages", "interest", "dividends", "qualified_dividends", "unemployment", "capital_gain_short_term", "capital_gain_long_term", "self_employment_profit", "retirement_distributions", "social_security_benefits", "tax_exempt_interest", "adjustments", "federal_withheld", "ma_withheld", "estimated_payments", "qualifying_children", "other_dependents", "taxpayer_65_or_blind", "spouse_65_or_blind", "medical_expenses", "state_local_taxes", "mortgage_interest", "charitable", "education_expenses", "retirement_contributions"];
  numeric.forEach(key => { data[key] = Number(data[key] || 0); });
  data.year = Number(data.year);
  data.use_itemized = form.querySelector("[name=use_itemized]").checked;
  data.return_filing_date = data.return_filing_date || null;
  data.tax_payment_date = data.tax_payment_date || null;
  return data;
}

function renderResult(result) {
  latestResult = result;
  const outcome = result.refund > 0 ? `<span class="big refund">Estimated refund: ${fmt(result.refund)}</span>` : `<span class="big owed">Amount owed: ${fmt(result.amount_owed)}</span>`;
  const ma = result.state ? `<h4>Massachusetts — Form 1 worksheet</h4><table><tr><td>MA income after personal exemption</td><td>${fmt(result.state.massachusetts_income)}</td></tr><tr><td>MA tax</td><td>${fmt(result.state.tax)}</td></tr><tr><td>MA withholding</td><td>${fmt(result.state.withholding)}</td></tr><tr><td>MA result</td><td>${result.state.refund > 0 ? `Refund ${fmt(result.state.refund)}` : `Amount owed ${fmt(result.state.amount_owed)}`}</td></tr></table><p class="notice">${result.state.warnings.map(escapeHtml).join(" ")}</p>` : "";
  const late = result.late_return ? `<h4>Past-due planning estimate</h4><table><tr><td>Federal penalties/interest</td><td>${fmt((result.late_return.federal.filing_penalty_estimate || 0) + (result.late_return.federal.payment_penalty_estimate || 0) + (result.late_return.federal.interest_estimate || 0))}</td></tr>${result.late_return.ma ? `<tr><td>MA penalties/interest</td><td>${fmt((result.late_return.ma.filing_penalty_estimate || 0) + (result.late_return.ma.payment_penalty_estimate || 0) + (result.late_return.ma.interest_estimate || 0))}</td></tr>` : ""}</table><p class="notice">Estimate only. Confirm exact assessment with IRS/DOR.</p>` : "";
  const validation = result.validation ? `<h4>Pre-print review</h4><p class="notice ${result.validation.ready_to_print ? "" : "owed"}">${result.validation.ready_to_print ? "✓ Totals reconcile; review warnings before printing." : "✕ Correction required before printing."}</p>${result.validation.errors.map(item => `<p class="owed">${escapeHtml(item.message)}</p>`).join("")}${result.validation.warnings.map(item => `<p class="notice">${escapeHtml(item.message)}</p>`).join("")}` : "";
  document.getElementById("result").innerHTML = `${outcome}<table><tr><td>Total income</td><td>${fmt(result.total_income)}</td></tr><tr><td>AGI</td><td>${fmt(result.agi)}</td></tr><tr><td>Deduction (${escapeHtml(result.deduction_used)})</td><td>${fmt(result.deduction_amount)}</td></tr><tr><td>Taxable income</td><td>${fmt(result.taxable_income)}</td></tr><tr><td>Tax</td><td>${fmt(result.tax_before_credits)}</td></tr><tr><td>Child tax credit</td><td>${fmt(result.child_tax_credit)}</td></tr><tr><td>Additional child tax credit</td><td>${fmt(result.child_tax_credit_refundable)}</td></tr><tr><td>Qualified dividends</td><td>${fmt(result.qualified_dividends)}</td></tr><tr><td>Tax after credits</td><td>${fmt(result.tax_after_credits)}</td></tr><tr><td>Total payments</td><td>${fmt(result.total_payments)}</td></tr></table>${ma}${late}${validation}`;
  const schedules = result.schedules || [];
  document.getElementById("schedules").innerHTML = `<strong>Schedules required by these inputs:</strong> ${schedules.length ? schedules.map(item => `<span class="chip">${escapeHtml(item.code)}</span>`).join("") : "<em>Form 1040 only</em>"}`;
  ["dashboardRefund", "previewAmount", "previewRefund"].forEach(id => { const element = document.getElementById(id); if (element) element.textContent = fmt(result.refund > 0 ? result.refund : result.amount_owed); });
  const income = document.getElementById("previewIncome"); if (income) income.textContent = fmt(result.total_income);
}

async function compute() {
  const element = document.getElementById("result");
  try {
    const response = await fetch("/api/compute", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(collect()) });
    if (!response.ok) { const error = await response.json(); element.innerHTML = `<span class="owed">Error: ${escapeHtml(error.detail || "Unable to calculate")}</span>`; return; }
    renderResult(await response.json());
  } catch (error) { element.innerHTML = `<span class="owed">Error connecting to the calculation service.</span>`; }
}

function openHtml(html, autoPrint = true) {
  const windowRef = window.open("", "_blank");
  if (!windowRef) { alert("Allow pop-ups to print the tax packet."); return; }
  windowRef.document.write(html);
  windowRef.document.close();
  if (autoPrint) setTimeout(() => windowRef.print(), 350);
}
function setView(view) {
  document.querySelectorAll(".view-panel").forEach(panel => { panel.hidden = !panel.classList.contains(`${view}-view`); });
  document.querySelectorAll("[data-view]").forEach(button => button.classList.toggle("active", button.dataset.view === view));
  const titles = { dashboard: ["Dashboard", "Your tax preparation workspace at a glance."], filing: [STEP_TITLES[step], "Prepare your federal return securely and keep a complete copy for the official form."], documents: ["Documents & Uploads", "Manage required forms and supplementary files for your return."], preview: ["Print & Preview Return", "Review your completed Form 1040 before transferring information to the official form."] };
  document.getElementById("pageTitle").textContent = titles[view][0];
  document.getElementById("pageSubtitle").textContent = titles[view][1];
}

document.querySelectorAll("[data-view]").forEach(button => button.addEventListener("click", () => setView(button.dataset.view)));
document.getElementById("newFilingBtn").onclick = () => { form.reset(); document.getElementById("itemized").hidden = true; document.querySelectorAll("[data-toggle]").forEach(toggle => syncConditional(toggle.dataset.toggle, toggle.checked)); syncConditional("qualified-dividends", false); showStep(0); setView("filing"); };
document.getElementById("saveExitBtn").onclick = () => { saveReturn(); setView("dashboard"); };
nextBtn.onclick = () => { if (step < STEP_NAMES.length - 1) showStep(step + 1); else compute(); };
prevBtn.onclick = () => { if (step > 0) showStep(step - 1); };
stepsEl.onclick = event => { if (event.target.dataset.step !== undefined) showStep(Number(event.target.dataset.step)); };
form.querySelector("[name=use_itemized]").addEventListener("change", event => { document.getElementById("itemized").hidden = !event.target.checked; });
document.querySelectorAll("[data-toggle]").forEach(toggle => {
  toggle.addEventListener("change", () => syncConditional(toggle.dataset.toggle, toggle.checked));
  syncConditional(toggle.dataset.toggle, toggle.checked);
});
form.querySelector("[name=dividends]").addEventListener("input", event => syncConditional("qualified-dividends", Number(event.target.value || 0) > 0));

function syncConditional(name, visible) {
  document.querySelectorAll(`[data-conditional="${name}"]`).forEach(container => {
    container.hidden = !visible;
    container.querySelectorAll("input").forEach(input => { input.disabled = !visible; if (!visible) input.value = 0; });
  });
}

document.getElementById("pdfBtn").onclick = async () => { const response = await fetch("/form/preview", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(collect()) }); openHtml(await response.text()); };
document.getElementById("packetBtn").onclick = async () => { const response = await fetch("/packet/preview", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(collect()) }); openHtml(await response.text()); };
document.getElementById("officialPdfBtn").onclick = async () => {
  const response = await fetch("/official/form1040/preview", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(collect()) });
  if (!response.ok) { const error = await response.json(); alert(error.detail || "Unable to generate official-template PDF"); return; }
  const blobUrl = URL.createObjectURL(await response.blob());
  const link = document.createElement("a"); link.href = blobUrl; link.download = `RMV-Form-1040-${collect().year}.pdf`; link.click();
  setTimeout(() => URL.revokeObjectURL(blobUrl), 1000);
};
document.getElementById("previewPdfBtn").onclick = () => document.getElementById("pdfBtn").click();

async function saveReturn() {
  const label = document.getElementById("saveLabel").value || "Minha declaração";
  const response = await fetch("/api/returns", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ label, data: collect() }) });
  if (response.ok) loadSaved();
}
document.getElementById("saveBtn").onclick = saveReturn;

async function loadSaved() {
  const response = await fetch("/api/returns");
  if (!response.ok) return;
  const { returns } = await response.json();
  const element = document.getElementById("savedList");
  if (!returns.length) { element.textContent = "No saved returns yet."; return; }
  element.innerHTML = returns.map(item => { const outcome = item.refund > 0 ? `<span class="refund">refund ${fmt(item.refund)}</span>` : `<span class="owed">owe ${fmt(item.amount_owed)}</span>`; return `<div class="saved-row"><span><strong>${escapeHtml(item.label)}</strong> · ${item.year} · ${outcome}</span><span><a href="/packet/${encodeURIComponent(item.id)}" target="_blank" rel="noopener">Packet</a><a href="/form/${encodeURIComponent(item.id)}" target="_blank" rel="noopener">1040</a><button class="del" data-id="${escapeHtml(item.id)}">Delete</button></span></div>`; }).join("");
  element.querySelectorAll(".del").forEach(button => button.onclick = async () => { await fetch(`/api/returns/${encodeURIComponent(button.dataset.id)}`, { method: "DELETE" }); loadSaved(); });
}

(async function init() {
  const response = await fetch("/api/years");
  if (response.ok) { const { years } = await response.json(); const select = document.getElementById("year"); years.slice().reverse().forEach(year => { const option = document.createElement("option"); option.value = year; option.textContent = year; select.appendChild(option); }); const current = select.value; document.getElementById("sideYear").textContent = current; document.getElementById("dashboardYear").textContent = current; }
  showStep(0); loadSaved();
})();
