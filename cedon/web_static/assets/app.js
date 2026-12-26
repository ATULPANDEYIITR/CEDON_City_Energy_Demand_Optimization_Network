(() => {
  "use strict";

  const byId = (id) => document.getElementById(id);
  const form = byId("dispatch-form");
  const fileInput = byId("csv-file");
  const fileDrop = byId("file-drop");
  const fileName = byId("file-name");
  const fileHelp = byId("file-help");
  const tokenInput = byId("api-token");
  const runButton = byId("run-button");
  const compareButton = byId("compare-button");
  const comparisonPanel = byId("comparison-panel");
  const comparisonBody = byId("comparison-body");
  const comparisonNote = byId("comparison-note");
  const downloadComparisonButton = byId("download-comparison");
  const errorMessage = byId("error-message");
  const serviceStatus = byId("service-status");
  const emptyState = byId("empty-state");
  const resultsState = byId("results-state");
  const tableEmpty = byId("table-empty");
  const tableScroll = byId("table-scroll");
  const resultsBody = byId("results-body");
  const downloadButton = byId("download-button");
  const chart = byId("profile-chart");
  const ctx = chart.getContext("2d");
  let latestCsv = null;
  let latestTimeline = [];
  let latestComparison = null;

  const number = (value, digits = 1) =>
    new Intl.NumberFormat(undefined, { maximumFractionDigits: digits }).format(Number(value || 0));
  const money = (value) => number(value, 2);
  const showError = (message) => {
    errorMessage.textContent = message;
    errorMessage.hidden = !message;
  };

  async function checkHealth() {
    try {
      const response = await fetch("/api/v1/health", { cache: "no-store" });
      if (!response.ok) throw new Error("Health check failed");
      const data = await response.json();
      serviceStatus.textContent = "Service online";
      serviceStatus.className = "status-pill online";
      byId("token-hint").textContent = data.authentication_required
        ? "required for this deployment" : "optional for local development";
    } catch {
      serviceStatus.textContent = "Service unavailable";
      serviceStatus.className = "status-pill offline";
      byId("token-hint").textContent = "service connection unavailable";
    }
  }

  fileInput.addEventListener("change", () => {
    const file = fileInput.files && fileInput.files[0];
    fileName.textContent = file ? file.name : "Choose a city load CSV";
    fileHelp.textContent = file ? number(file.size / 1024, 0) + " KB · selected locally" : "UTF-8 · up to 5 MB · multi-zone timestamps must align";
    showError("");
    latestComparison = null;
    comparisonPanel.hidden = true;
    downloadComparisonButton.disabled = true;
    compareButton.disabled = !file;
  });

  ["dragenter", "dragover"].forEach((eventName) => fileDrop.addEventListener(eventName, (event) => {
    event.preventDefault();
    fileDrop.classList.add("dragover");
  }));
  ["dragleave", "drop"].forEach((eventName) => fileDrop.addEventListener(eventName, (event) => {
    event.preventDefault();
    fileDrop.classList.remove("dragover");
  }));
  fileDrop.addEventListener("drop", (event) => {
    const file = event.dataTransfer && event.dataTransfer.files[0];
    if (file && file.name.toLowerCase().endsWith(".csv")) {
      const transfer = new DataTransfer();
      transfer.items.add(file);
      fileInput.files = transfer.files;
      fileInput.dispatchEvent(new Event("change", { bubbles: true }));
    }
  });

  function addMetric(container, label, value, accent = false) {
    const card = document.createElement("div");
    card.className = accent ? "kpi-card accent" : "kpi-card";
    const caption = document.createElement("small");
    caption.textContent = label;
    const metric = document.createElement("strong");
    metric.textContent = value;
    card.append(caption, metric);
    container.append(card);
  }

  function renderMetrics(summary) {
    const grid = byId("kpi-grid");
    grid.replaceChildren();
    addMetric(grid, "Estimated cost savings", number(summary.cost_savings_percent, 2) + "%", true);
    addMetric(grid, "Baseline cost", money(summary.baseline_cost));
    addMetric(grid, "Dispatch cost", money(summary.optimized_cost));
    addMetric(grid, "Baseline city peak", number(summary.baseline_peak_grid_kw) + " kW");
    addMetric(grid, "Dispatch city peak", number(summary.optimized_peak_grid_kw) + " kW");
    addMetric(grid, "Installed battery energy", number(summary.battery_energy_capacity_kwh) + " kWh");
    byId("scenario-state").textContent = summary.zones + " zones · " + summary.intervals + " rows";
    byId("result-count").textContent = number(summary.intervals, 0) + " interval rows";
  }

  function renderTable(rows) {
    resultsBody.replaceChildren();
    rows.slice(0, 12).forEach((row) => {
      const tr = document.createElement("tr");
      const values = [
        row.timestamp, row.zone, number(row.baseline_grid_import_kw),
        number(row.grid_import_kw), number(row.battery_charge_kw),
        number(row.battery_discharge_kw), number(row.state_of_charge_kwh),
      ];
      values.forEach((value) => {
        const td = document.createElement("td");
        td.textContent = String(value);
        tr.append(td);
      });
      resultsBody.append(tr);
    });
    tableEmpty.hidden = rows.length > 0;
    tableScroll.hidden = rows.length === 0;
  }


  function renderComparison(scenarios) {
    latestComparison = scenarios;
    comparisonBody.replaceChildren();
    scenarios.forEach((item) => {
      const row = document.createElement("tr");
      if (item.rank === 1) row.className = "best-row";
      const values = [
        item.rank,
        item.name,
        money(item.summary.optimized_cost),
        number(item.summary.cost_savings_percent, 2) + "%",
        number(item.summary.optimized_peak_grid_kw),
        number(item.summary.equivalent_full_cycles, 3),
      ];
      values.forEach((value) => {
        const cell = document.createElement("td");
        cell.textContent = String(value);
        row.append(cell);
      });
      comparisonBody.append(row);
    });
    comparisonNote.textContent =
      "Lowest modeled import cost among these settings: " +
      scenarios[0].name +
      ". " +
      number(scenarios.length, 0) +
      " settings evaluated over " +
      number(scenarios[0].summary.intervals, 0) +
      " interval rows across " +
      number(scenarios[0].summary.zones, 0) +
      " zones.";
    comparisonPanel.hidden = false;
    downloadComparisonButton.disabled = false;
  }

  function drawChart() {
    const ratio = Math.max(1, window.devicePixelRatio || 1);
    const width = Math.max(320, chart.clientWidth);
    const height = Math.max(150, chart.clientHeight);
    chart.width = Math.floor(width * ratio);
    chart.height = Math.floor(height * ratio);
    ctx.setTransform(ratio, 0, 0, ratio, 0, 0);
    ctx.clearRect(0, 0, width, height);
    if (!latestTimeline.length) return;

    const pad = { left: 42, right: 14, top: 15, bottom: 25 };
    const plotWidth = width - pad.left - pad.right;
    const plotHeight = height - pad.top - pad.bottom;
    const maximum = latestTimeline.reduce((highest, point) => Math.max(
      highest,
      Number(point.baseline_grid_import_kw),
      Number(point.grid_import_kw),
    ), 1) * 1.12;
    ctx.font = "9px system-ui";
    ctx.textBaseline = "middle";
    for (let index = 0; index <= 4; index += 1) {
      const y = pad.top + (plotHeight * index) / 4;
      ctx.strokeStyle = "rgba(158,181,184,.14)";
      ctx.lineWidth = 1;
      ctx.beginPath(); ctx.moveTo(pad.left, y); ctx.lineTo(width - pad.right, y); ctx.stroke();
      ctx.fillStyle = "#789198";
      ctx.textAlign = "right";
      ctx.fillText(number(maximum * (1 - index / 4), 0), pad.left - 8, y);
    }
    const drawLine = (key, color) => {
      ctx.beginPath();
      latestTimeline.forEach((point, index) => {
        const x = pad.left + (latestTimeline.length < 2 ? 0 : (index / (latestTimeline.length - 1)) * plotWidth);
        const y = pad.top + plotHeight - (Number(point[key]) / maximum) * plotHeight;
        if (index === 0) ctx.moveTo(x, y); else ctx.lineTo(x, y);
      });
      ctx.strokeStyle = color;
      ctx.lineWidth = 2.2;
      ctx.lineJoin = "round";
      ctx.lineCap = "round";
      ctx.stroke();
    };
    drawLine("baseline_grid_import_kw", "#82baf1");
    drawLine("grid_import_kw", "#c7ef7a");
    ctx.fillStyle = "#789198";
    ctx.textAlign = "left";
    ctx.textBaseline = "alphabetic";
    ctx.fillText("Start", pad.left, height - 7);
    ctx.textAlign = "right";
    ctx.fillText("End", width - pad.right, height - 7);
  }

  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    showError("");
    const file = fileInput.files && fileInput.files[0];
    if (!file) { showError("Choose a CSV dataset before running a scenario."); return; }
    if (file.size > 5 * 1024 * 1024) { showError("The selected CSV exceeds the 5 MB browser upload limit."); return; }
    if (!file.name.toLowerCase().endsWith(".csv")) { showError("Choose a .csv file."); return; }

    const values = {
      interval_hours: byId("interval-hours").value,
      efficiency: byId("efficiency").value,
      charge_quantile: byId("charge-quantile").value,
      discharge_quantile: byId("discharge-quantile").value,
      peak_quantile: byId("peak-quantile").value,
    };
    if (Number(values.charge_quantile) >= Number(values.discharge_quantile)) {
      showError("Charge quantile must be lower than discharge quantile.");
      return;
    }

    runButton.disabled = true;
    compareButton.disabled = true;
    runButton.querySelector("span").textContent = "Running scenario…";
    try {
      const query = new URLSearchParams(values);
      const headers = { "Content-Type": "text/csv" };
      const token = tokenInput.value.trim();
      if (token) headers.Authorization = "Bearer " + token;
      const response = await fetch("/api/v1/dispatch?" + query.toString(), {
        method: "POST",
        headers,
        body: await file.arrayBuffer(),
        cache: "no-store",
      });
      const data = await response.json();
      if (!response.ok) throw new Error(data.detail || data.error?.message || "Request failed (" + response.status + ")");
      latestCsv = data.dispatch_csv;
      latestTimeline = data.timeline || [];
      renderMetrics(data.summary);
      renderTable(data.preview || []);
      drawChart();
      byId("chart-description").textContent = latestTimeline.length + " city intervals · timeline sums all submitted zones.";
      emptyState.hidden = true;
      resultsState.hidden = false;
      downloadButton.disabled = false;
      showError("");
    } catch (error) {
      showError(error instanceof Error ? error.message : "Scenario could not be completed.");
    } finally {
      runButton.disabled = false;
      compareButton.disabled = !(fileInput.files && fileInput.files[0]);
      runButton.querySelector("span").textContent = "Run dispatch scenario";
    }
  });


  compareButton.addEventListener("click", async () => {
    showError("");
    const file = fileInput.files && fileInput.files[0];
    if (!file) {
      showError("Choose a CSV dataset before comparing scenarios.");
      return;
    }
    if (!form.reportValidity()) return;
    if (file.size > 5 * 1024 * 1024) {
      showError("The selected CSV exceeds the 5 MiB upload limit.");
      return;
    }
    if (!file.name.toLowerCase().endsWith(".csv")) {
      showError("Choose a .csv file.");
      return;
    }
    const intervalHours = Number(byId("interval-hours").value);
    const efficiency = Number(byId("efficiency").value);
    const charge = Number(byId("charge-quantile").value);
    const discharge = Number(byId("discharge-quantile").value);
    const peak = Number(byId("peak-quantile").value);
    if (charge >= discharge) {
      showError("Charge quantile must be lower than discharge quantile.");
      return;
    }
    const scenarios = [
      {
        name: "Current settings",
        charge_quantile: charge,
        discharge_quantile: discharge,
        peak_quantile: peak,
        efficiency,
      },
      {
        name: "Conservative",
        charge_quantile: 0.25,
        discharge_quantile: 0.75,
        peak_quantile: 0.85,
        efficiency,
      },
      {
        name: "Wide price spread",
        charge_quantile: 0.15,
        discharge_quantile: 0.85,
        peak_quantile: 0.70,
        efficiency,
      },
    ];
    compareButton.disabled = true;
    const originalLabel = compareButton.textContent;
    compareButton.textContent = "Comparing settings…";
    try {
      const csvText = new TextDecoder("utf-8", { fatal: true }).decode(
        await file.arrayBuffer()
      );
      const headers = { "Content-Type": "application/json" };
      const token = tokenInput.value.trim();
      if (token) headers.Authorization = "Bearer " + token;
      const response = await fetch("/api/v1/compare", {
        method: "POST",
        headers,
        body: JSON.stringify({ csv_text: csvText, interval_hours: intervalHours, scenarios }),
        cache: "no-store",
      });
      const data = await response.json();
      if (!response.ok) {
        throw new Error(data.detail || "Comparison failed (" + response.status + ")");
      }
      renderComparison(data.scenarios || []);
    } catch (error) {
      showError(error instanceof Error ? error.message : "Scenario comparison could not be completed.");
    } finally {
      compareButton.textContent = originalLabel;
      compareButton.disabled = !(fileInput.files && fileInput.files[0]);
    }
  });

  downloadComparisonButton.addEventListener("click", () => {
    if (!latestComparison || !latestComparison.length) return;
    const rows = [[
      "rank", "scenario", "modeled_cost", "estimated_savings_percent",
      "optimized_city_peak_kw", "equivalent_full_cycles",
    ]];
    latestComparison.forEach((item) => rows.push([
      item.rank,
      item.name,
      item.summary.optimized_cost,
      item.summary.cost_savings_percent,
      item.summary.optimized_peak_grid_kw,
      item.summary.equivalent_full_cycles,
    ]));
    const csv = rows.map((row) => row.map((value) => {
      const text = String(value);
      return '"' + text.replaceAll('"', '""') + '"';
    }).join(",")).join("\r\n") + "\r\n";
    const blob = new Blob([csv], { type: "text/csv;charset=utf-8" });
    const url = URL.createObjectURL(blob);
    const anchor = document.createElement("a");
    anchor.href = url;
    anchor.download = "cedon-scenario-comparison.csv";
    document.body.append(anchor);
    anchor.click();
    anchor.remove();
    URL.revokeObjectURL(url);
  });


  downloadButton.addEventListener("click", () => {
    if (!latestCsv) return;
    const blob = new Blob([latestCsv], { type: "text/csv;charset=utf-8" });
    const url = URL.createObjectURL(blob);
    const anchor = document.createElement("a");
    anchor.href = url;
    anchor.download = "cedon-dispatch-results.csv";
    document.body.append(anchor);
    anchor.click();
    anchor.remove();
    URL.revokeObjectURL(url);
  });

  window.addEventListener("resize", drawChart);
  checkHealth();
})();
