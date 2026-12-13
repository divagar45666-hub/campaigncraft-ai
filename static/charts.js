/* Tiny dependency-free SVG chart helpers (works offline). */
(function () {
  const C = { brand: "#4f46e5", teal: "#0d9488", amber: "#f59e0b", rose: "#e11d48", grid: "#e5e7eb", ink: "#0f172a", muted: "#64748b" };
  const esc = (s) => String(s).replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
  const fmt = (n) => (n >= 1e6 ? (n / 1e6).toFixed(1) + "M" : n >= 1e3 ? (n / 1e3).toFixed(1) + "k" : String(n));

  function line(el, labels, series, o = {}) {
    const W = 640, H = o.h || 250, m = { l: 42, r: 14, t: 14, b: 30 };
    const all = series.flatMap((s) => s.values);
    let lo = Math.min(...all), hi = Math.max(...all);
    const pad = (hi - lo) * 0.15 || 1; lo = Math.max(0, lo - pad); hi += pad;
    const x = (i) => m.l + (i * (W - m.l - m.r)) / (labels.length - 1);
    const y = (v) => H - m.b - ((v - lo) / (hi - lo)) * (H - m.t - m.b);
    let s = `<svg viewBox="0 0 ${W} ${H}" width="100%" role="img" aria-label="${esc(o.label || "line chart")}">`;
    for (let t = 0; t <= 4; t++) {
      const v = lo + ((hi - lo) * t) / 4, yy = y(v);
      s += `<line x1="${m.l}" x2="${W - m.r}" y1="${yy}" y2="${yy}" stroke="${C.grid}"/><text x="${m.l - 8}" y="${yy + 4}" text-anchor="end" font-size="11" fill="${C.muted}">${o.fmt ? o.fmt(v) : v.toFixed(1)}</text>`;
    }
    labels.forEach((l, i) => { if (i % Math.ceil(labels.length / 8) === 0) s += `<text x="${x(i)}" y="${H - 8}" text-anchor="middle" font-size="11" fill="${C.muted}">${esc(l)}</text>`; });
    series.forEach((se) => {
      const pts = se.values.map((v, i) => `${x(i)},${y(v)}`).join(" ");
      if (se.area) s += `<polygon points="${m.l},${H - m.b} ${pts} ${x(labels.length - 1)},${H - m.b}" fill="${se.color}" opacity=".10"/>`;
      s += `<polyline points="${pts}" fill="none" stroke="${se.color}" stroke-width="2.6" stroke-linejoin="round" stroke-linecap="round"/>`;
      se.values.forEach((v, i) => { s += `<circle cx="${x(i)}" cy="${y(v)}" r="3" fill="#fff" stroke="${se.color}" stroke-width="2"><title>${esc(labels[i])}: ${o.fmt ? o.fmt(v) : v}</title></circle>`; });
    });
    el.innerHTML = s + "</svg>";
  }

  function hbars(el, items, o = {}) {
    const max = Math.max(...items.map((i) => i.value)) || 1;
    el.innerHTML = items.map((it, idx) => `
      <div style="display:grid;grid-template-columns:${o.labelW || "150px"} 1fr 64px;gap:10px;align-items:center;margin:9px 0">
        <span style="font-size:13px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis" title="${esc(it.label)}">${esc(it.label)}</span>
        <div class="bar-track"><div class="bar-fill" style="width:${(it.value / max) * 100}%;${o.color ? "background:" + (Array.isArray(o.color) ? o.color[idx % o.color.length] : o.color) : ""}"></div></div>
        <b style="font-size:13px;text-align:right">${esc(it.text ?? it.value)}</b>
      </div>`).join("");
  }

  function funnel(el, stages) {
    const max = stages[0].value;
    el.innerHTML = stages.map((s, i) => {
      const w = Math.max((s.value / max) * 100, 6);
      const conv = i ? ((s.value / stages[i - 1].value) * 100).toFixed(1) + "% of previous" : "100%";
      return `<div style="margin:8px 0"><div style="display:flex;justify-content:space-between;font-size:13px"><span>${esc(s.stage)}</span><b>${fmt(s.value)} <span style="color:${C.muted};font-weight:500">· ${conv}</span></b></div>
      <div class="bar-track" style="height:14px"><div class="bar-fill" style="width:${w}%;opacity:${1 - i * 0.18}"></div></div></div>`;
    }).join("");
  }

  function heatmap(el, h) {
    const flat = h.values.flat(), lo = Math.min(...flat), hi = Math.max(...flat);
    const cols = h.blocks.length;
    let s = `<div class="heat" style="grid-template-columns:44px repeat(${cols},1fr)"><div></div>` + h.blocks.map((b) => `<div class="h">${b}h</div>`).join("");
    h.days.forEach((d, i) => {
      s += `<div class="h" style="text-align:right;padding-right:6px;align-self:center">${d}</div>`;
      h.values[i].forEach((v) => {
        const t = (v - lo) / (hi - lo || 1);
        const bg = `rgba(79,70,229,${0.08 + t * 0.85})`;
        s += `<div class="c" style="background:${bg};color:${t > 0.55 ? "#fff" : C.ink}" title="${v}% engagement">${v.toFixed(1)}</div>`;
      });
    });
    el.innerHTML = s + "</div>";
  }

  window.Charts = { line, hbars, funnel, heatmap, fmt, esc, C };
})();
