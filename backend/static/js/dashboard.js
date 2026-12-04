/* ============================================================================
   Support System — dashboard client
   Vanilla JS: REST helper, toasts, live WebSocket updates and tiny charts.
   ========================================================================== */
(function () {
  "use strict";

  const body = document.body;
  const CSRF = body.dataset.csrf || "";
  const PAGE = body.dataset.page || "";

  /* ─────────────────────────────── REST helper ─────────────────────────── */
  async function api(path, options = {}) {
    const opts = { method: options.method || "GET", headers: {} };
    if (options.body !== undefined) {
      opts.headers["Content-Type"] = "application/json";
      opts.body = JSON.stringify(options.body);
    }
    if (opts.method !== "GET") opts.headers["X-CSRF-Token"] = CSRF;
    const response = await fetch(path, opts);
    if (response.status === 401) { window.location.href = "/login"; throw new Error("unauthorized"); }
    let data = null;
    const text = await response.text();
    if (text) { try { data = JSON.parse(text); } catch (e) { data = { detail: text }; } }
    if (!response.ok) throw new Error((data && data.detail) || response.statusText);
    return data;
  }

  /* ─────────────────────────────── toasts ──────────────────────────────── */
  function toast(message, kind = "ok") {
    const box = document.getElementById("toasts");
    if (!box) return;
    const el = document.createElement("div");
    el.className = "toast " + kind;
    el.textContent = message;
    box.appendChild(el);
    setTimeout(() => { el.style.opacity = "0"; setTimeout(() => el.remove(), 250); }, 3200);
  }

  /* ─────────────────────────────── websocket ───────────────────────────── */
  let socket = null;
  let reconnectTimer = null;

  function setLive(on, label) {
    const dot = document.getElementById("ws-dot");
    const text = document.getElementById("ws-label");
    if (dot) dot.className = "dot " + (on ? "on" : "off");
    if (text) text.textContent = label;
  }

  function connect() {
    const proto = window.location.protocol === "https:" ? "wss" : "ws";
    try { socket = new WebSocket(`${proto}://${window.location.host}/ws`); }
    catch (e) { setLive(false, "offline"); return; }

    socket.onopen = () => setLive(true, "live");
    socket.onclose = () => { setLive(false, "reconnecting…"); scheduleReconnect(); };
    socket.onerror = () => { try { socket.close(); } catch (e) {} };
    socket.onmessage = (event) => {
      let msg; try { msg = JSON.parse(event.data); } catch (e) { return; }
      document.dispatchEvent(new CustomEvent("sdb:event", { detail: msg }));
    };
  }

  function scheduleReconnect() {
    clearTimeout(reconnectTimer);
    reconnectTimer = setTimeout(connect, 3000);
  }

  /* ─────────────────────────────── charts ──────────────────────────────── */
  function prep(canvas) {
    const dpr = window.devicePixelRatio || 1;
    const rect = canvas.getBoundingClientRect();
    canvas.width = Math.max(1, rect.width * dpr);
    canvas.height = Math.max(1, rect.height * dpr);
    const ctx = canvas.getContext("2d");
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    return { ctx, w: rect.width, h: rect.height };
  }

  function lineChart(canvas, rows) {
    if (!canvas || !rows || !rows.length) return;
    const { ctx, w, h } = prep(canvas);
    const pad = { top: 16, right: 14, bottom: 26, left: 34 };
    const iw = w - pad.left - pad.right;
    const ih = h - pad.top - pad.bottom;
    const maxVal = Math.max(1, ...rows.map(r => Math.max(r.created, r.resolved)));
    ctx.clearRect(0, 0, w, h);

    ctx.strokeStyle = "#1c2333"; ctx.lineWidth = 1;
    for (let i = 0; i <= 4; i++) {
      const y = pad.top + (ih * i) / 4;
      ctx.beginPath(); ctx.moveTo(pad.left, y); ctx.lineTo(pad.left + iw, y); ctx.stroke();
    }

    const step = rows.length > 1 ? iw / (rows.length - 1) : iw;
    const xAt = i => pad.left + step * i;
    const yAt = v => pad.top + ih - (v / maxVal) * ih;

    function series(key, color) {
      ctx.beginPath();
      rows.forEach((r, i) => { const x = xAt(i), y = yAt(r[key]); i ? ctx.lineTo(x, y) : ctx.moveTo(x, y); });
      ctx.strokeStyle = color; ctx.lineWidth = 2; ctx.stroke();
      ctx.lineTo(xAt(rows.length - 1), pad.top + ih);
      ctx.lineTo(xAt(0), pad.top + ih);
      ctx.closePath();
      const grad = ctx.createLinearGradient(0, pad.top, 0, pad.top + ih);
      grad.addColorStop(0, color + "44"); grad.addColorStop(1, color + "00");
      ctx.fillStyle = grad; ctx.fill();
    }
    series("created", "#6d5efc");
    series("resolved", "#22d3ee");

    ctx.fillStyle = "#616a80"; ctx.font = "10px sans-serif"; ctx.textAlign = "center";
    const every = Math.ceil(rows.length / 7);
    rows.forEach((r, i) => {
      if (i % every !== 0 && i !== rows.length - 1) return;
      ctx.fillText(r.date.slice(5), xAt(i), h - 8);
    });
  }

  function renderBars(container, entries, colors) {
    if (!container) return;
    const max = Math.max(1, ...entries.map(e => e.value));
    container.innerHTML = entries.map(e => `
      <div class="bar-row">
        <div class="bar-label">${escapeHtml(e.label)}</div>
        <div class="bar-track"><div class="bar-fill" style="width:${(e.value / max) * 100}%;background:${(colors && colors[e.label]) || ""}"></div></div>
        <div class="bar-value">${e.value}</div>
      </div>`).join("");
  }

  function escapeHtml(text) {
    return String(text == null ? "" : text).replace(/[&<>"']/g, c => (
      { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]
    ));
  }

  /* ─────────────────────────────── page data ───────────────────────────── */
  function pageData() {
    const node = document.getElementById("page-data");
    if (!node) return {};
    try { return JSON.parse(node.textContent); } catch (e) { return {}; }
  }

  /* ─────────────────────────────── init ────────────────────────────────── */
  document.addEventListener("DOMContentLoaded", () => {
    connect();

    document.querySelectorAll("[data-modal-open]").forEach(btn => {
      btn.addEventListener("click", () => {
        const modal = document.getElementById(btn.dataset.modalOpen);
        if (modal) modal.classList.add("open");
      });
    });
    document.querySelectorAll("[data-modal-close]").forEach(btn => {
      btn.addEventListener("click", () => {
        const modal = btn.closest(".modal-backdrop");
        if (modal) modal.classList.remove("open");
      });
    });

    const page = (window.SDB_PAGES || {})[PAGE];
    if (typeof page === "function") page({ api, toast, lineChart, renderBars, pageData, escapeHtml });
  });

  window.SDB = { api, toast, lineChart, renderBars, pageData, escapeHtml };
})();
