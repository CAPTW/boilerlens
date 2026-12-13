"use strict";

// Values are from the reconstructed-configuration study run recon24_20261213
// (results_reconstructed/recon24_20261213/analysis/report_detection_summary.csv, evaluation E1-E8).
// Delay medians cover detected blocks only; the detected counts are shown with them.
const resultMetrics = {
  delay: {
    title: "Median post-onset delay",
    direction: "Shorter is earlier detection",
    scope: "Median over detected blocks only: state 7 of 8, flow 8 of 8, command 1 of 8, combined 8 of 8.",
    maximum: 200,
    unit: "min",
    decimals: 1,
    values: [152.6, 100.9, 166.5, 111.7],
    description: "Median post-onset delay in minutes over detected evaluation blocks: state 152.6 (7 of 8 detected), flow 100.9 (8 of 8), command 166.5 (1 of 8), combined 111.7 (8 of 8)."
  },
  detected: {
    title: "Evaluation leak blocks detected",
    direction: "More is better; out of 8",
    scope: "Blocks with a confirmed alarm before the run end or a protection trip. Command: 3 not detected, 4 ended by a trip first.",
    maximum: 8,
    unit: "",
    decimals: 0,
    values: [7, 8, 1, 8],
    description: "Evaluation leak blocks with a confirmed alarm, out of 8: state 7, flow 8, command 1, combined 8."
  }
};

document.querySelectorAll("[data-metric]").forEach((button) => {
  button.addEventListener("click", () => {
    const metric = resultMetrics[button.dataset.metric];
    if (!metric) return;
    document.querySelectorAll("[data-metric]").forEach((item) => {
      const active = item === button;
      item.classList.toggle("is-active", active);
      item.setAttribute("aria-pressed", String(active));
    });
    document.getElementById("chart-title").textContent = metric.title;
    document.getElementById("chart-direction").textContent = metric.direction;
    document.getElementById("chart-scope").textContent = metric.scope;
    document.getElementById("chart-midpoint").textContent = String(metric.maximum / 2);
    document.getElementById("chart-maximum").textContent = metric.unit ? `${metric.maximum} ${metric.unit}` : String(metric.maximum);
    document.getElementById("result-chart").setAttribute("aria-label", metric.description);
    document.querySelectorAll(".bar-row").forEach((row, index) => {
      row.querySelector(".bar-fill").style.setProperty("--bar-width", `${metric.values[index] / metric.maximum * 100}%`);
      row.querySelector(".bar-value").textContent = metric.values[index].toFixed(metric.decimals);
    });
  });
});

const workflowTabs = Array.from(document.querySelectorAll(".workflow-tabs [role='tab']"));
function selectWorkflow(tab) {
  workflowTabs.forEach((item) => {
    const selected = item === tab;
    item.setAttribute("aria-selected", String(selected));
    item.tabIndex = selected ? 0 : -1;
    document.getElementById(item.getAttribute("aria-controls")).hidden = !selected;
  });
}
workflowTabs.forEach((tab, index) => {
  tab.addEventListener("click", () => selectWorkflow(tab));
  tab.addEventListener("keydown", (event) => {
    let nextIndex;
    if (event.key === "ArrowRight") nextIndex = (index + 1) % workflowTabs.length;
    if (event.key === "ArrowLeft") nextIndex = (index - 1 + workflowTabs.length) % workflowTabs.length;
    if (event.key === "Home") nextIndex = 0;
    if (event.key === "End") nextIndex = workflowTabs.length - 1;
    if (nextIndex === undefined) return;
    event.preventDefault();
    selectWorkflow(workflowTabs[nextIndex]);
    workflowTabs[nextIndex].focus();
  });
});

document.querySelectorAll("[data-copy]").forEach((button) => {
  button.addEventListener("click", async () => {
    const source = document.getElementById(button.dataset.copy);
    const status = document.getElementById("copy-status");
    if (!source) return;
    try {
      if (!navigator.clipboard || !window.isSecureContext) throw new Error("Clipboard unavailable");
      await navigator.clipboard.writeText(source.textContent.trim());
      button.querySelector("span").textContent = "Copied";
      status.textContent = "Commands copied to the clipboard.";
      window.setTimeout(() => { button.querySelector("span").textContent = "Copy"; }, 2200);
    } catch {
      const selection = window.getSelection();
      const range = document.createRange();
      range.selectNodeContents(source);
      selection.removeAllRanges();
      selection.addRange(range);
      button.querySelector("span").textContent = "Select";
      status.textContent = "Automatic copying is unavailable. The commands are selected; use your device’s copy command.";
    }
  });
});
