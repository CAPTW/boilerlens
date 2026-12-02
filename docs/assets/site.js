"use strict";

// Values are preserved R2 medians from results/summary.csv. Display values are
// rounded to one decimal place; bar widths retain the full source precision.
const resultMetrics = {
  lead: {
    title: "Median strict lead",
    direction: "Longer is earlier warning",
    scope: "Seven observed functional events; primary level criterion: 0.75 m.",
    maximum: 70,
    values: [34.733333333333334, 48.9, 59.03333333333333, 59.03333333333333],
    description: "Median strict lead in minutes: state-only 34.7, flow-only 48.9, demand-only 59.0, combined 59.0. Seven observed functional events."
  },
  delay: {
    title: "Median post-onset delay",
    direction: "Shorter is earlier detection",
    scope: "All eight evaluation leak episodes; measured from leak onset to confirmed alarm.",
    maximum: 140,
    values: [127.26666666666668, 86.41666666666667, 75.93333333333334, 75.93333333333334],
    description: "Median post-onset delay in minutes: state-only 127.3, flow-only 86.4, demand-only 75.9, combined 75.9. All eight evaluation leak episodes."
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
    document.getElementById("chart-maximum").textContent = `${metric.maximum} min`;
    document.getElementById("result-chart").setAttribute("aria-label", metric.description);
    document.querySelectorAll(".bar-row").forEach((row, index) => {
      row.querySelector(".bar-fill").style.setProperty("--bar-width", `${metric.values[index] / metric.maximum * 100}%`);
      row.querySelector(".bar-value").textContent = metric.values[index].toFixed(1);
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
