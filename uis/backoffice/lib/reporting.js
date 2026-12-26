(function () {
  "use strict";
  const byId = (id) => document.getElementById(id);
  const number = new Intl.NumberFormat("en-US", { maximumFractionDigits: 0 });
  const percentage = new Intl.NumberFormat("en-US", { style: "percent", maximumFractionDigits: 1 });
  const labels = { los_angeles: "Los Angeles", zaragoza: "Zaragoza" };

  function formatWeek(value) {
    if (!value) return "No weekly report available yet";
    const start = new Date(`${value}T00:00:00Z`);
    const end = new Date(start);
    end.setUTCDate(end.getUTCDate() + 6);
    const date = new Date(Date.UTC(start.getUTCFullYear(), start.getUTCMonth(), start.getUTCDate()));
    date.setUTCDate(date.getUTCDate() + 4 - (date.getUTCDay() || 7));
    const yearStart = new Date(Date.UTC(date.getUTCFullYear(), 0, 1));
    const week = Math.ceil((((date - yearStart) / 86400000) + 1) / 7);
    const fmt = new Intl.DateTimeFormat("en-US", { month: "short", day: "numeric", timeZone: "UTC" });
    return `Week ${week}, ${start.getUTCFullYear()} · ${fmt.format(start)}–${fmt.format(end)}`;
  }

  function render(data) {
    const entries = Array.isArray(data.entries) ? data.entries : [];
    byId("report-week").textContent = formatWeek(data.week_start);
    byId("entry-count").textContent = `${number.format(entries.length)} CLIENT / WAREHOUSE ROWS`;
    const totals = entries.reduce((sum, row) => {
      sum.inbound += Number(row.inbound_units_count) || 0;
      sum.outbound += Number(row.outbound_orders_count) || 0;
      sum.stockouts += Number(row.stockout_events_count) || 0;
      sum.discrepancyRateNumerator += (Number(row.discrepancy_rate) || 0) * (Number(row.outbound_orders_count) || 0);
      return sum;
    }, { inbound: 0, outbound: 0, stockouts: 0, discrepancyRateNumerator: 0 });
    byId("kpi-inbound").textContent = number.format(totals.inbound);
    byId("kpi-outbound").textContent = number.format(totals.outbound);
    byId("kpi-stockout").textContent = number.format(totals.stockouts);
    byId("kpi-discrepancy").textContent = percentage.format(totals.outbound ? totals.discrepancyRateNumerator / totals.outbound : 0);
    const body = byId("report-entries");
    body.replaceChildren();
    if (!entries.length) {
      const row = document.createElement("tr");
      const cell = document.createElement("td");
      cell.colSpan = 6;
      cell.className = "report-empty";
      cell.textContent = "No business activity was recorded for this reporting week.";
      row.append(cell);
      body.append(row);
      return;
    }
    for (const entry of entries) {
      const row = document.createElement("tr");
      const values = [labels[entry.warehouse] || entry.warehouse, entry.client_id,
        number.format(Number(entry.inbound_units_count) || 0),
        number.format(Number(entry.outbound_orders_count) || 0),
        number.format(Number(entry.stockout_events_count) || 0),
        percentage.format(Number(entry.discrepancy_rate) || 0)];
      for (const value of values) {
        const cell = document.createElement("td");
        cell.textContent = value;
        row.append(cell);
      }
      body.append(row);
    }
  }

  async function loadLatestRun(origin) {
    const status = byId("run-status");
    const detail = byId("run-detail");
    try {
      const response = await fetch(`${origin}/reporting/pipeline-runs/latest`, {
        headers: window.TrackFlowAuth?.authHeaders?.() || {},
      });
      if (!response.ok) throw new Error(`HTTP ${response.status}`);
      const run = await response.json();
      if (!run) {
        status.textContent = "No pipeline run recorded";
        detail.textContent = "Freshness cannot be verified until a run completes.";
        return;
      }
      const state = String(run.status || "Unknown");
      status.textContent = `Latest run: ${state}`;
      const finished = run.finished_at ? new Date(run.finished_at) : null;
      detail.textContent = finished && !Number.isNaN(finished.getTime())
        ? `Completed ${new Intl.DateTimeFormat("en-US", { dateStyle: "medium", timeStyle: "short" }).format(finished)} · ${run.window_start || ""}`
        : `Started ${run.started_at || "time unavailable"}; completion time not recorded.`;
      if (state.toLowerCase() !== "completed") status.setAttribute("data-state", "warning");
    } catch {
      status.textContent = "Run status unavailable";
      detail.textContent = "The weekly report may still load; freshness could not be checked.";
    }
  }

  async function loadReport() {
    const button = byId("refresh-report");
    const section = byId("report-kpis");
    button.disabled = true;
    section.setAttribute("aria-busy", "true");
    byId("report-error").hidden = true;
    try {
      const origin = window.TrackFlowApiConfig.resolveApiOrigin();
      await loadLatestRun(origin);
      const response = await fetch(`${origin}/reporting/weekly-warehouse-client-performance`, {
        headers: window.TrackFlowAuth?.authHeaders?.() || {},
      });
      if (!response.ok) throw new Error(`The reporting service returned HTTP ${response.status}.`);
      render(await response.json());
    } catch (error) {
      byId("report-error-text").textContent = error instanceof Error ? error.message : "Unable to load the weekly report.";
      byId("report-error").hidden = false;
    } finally {
      button.disabled = false;
      section.setAttribute("aria-busy", "false");
    }
  }

  document.addEventListener("DOMContentLoaded", () => {
    if (window.TrackFlowAuth?.guard && !window.TrackFlowAuth.guard()) return;
    byId("logout-button")?.addEventListener("click", () => {
      window.TrackFlowAuth?.clearToken?.();
      window.location.assign("login.html");
    });
    byId("refresh-report").addEventListener("click", loadReport);
    loadReport();
  });
})();