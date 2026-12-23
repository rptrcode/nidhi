/**
 * Lightweight, crisp SVG charts styled after app1.webp:
 * 1) Striped Violet Bar Chart for Week / Month / Qtr / Year analytics
 * 2) Smooth Lavender Area Chart for Wealth Trend
 */

import { esc, formatCompactINR, formatINR } from "./api.js";

export function renderAnalyticsBarChart(bars = []) {
  if (!bars.length) {
    return `<div class="empty-state"><p>No period data yet.</p></div>`;
  }
  const width = 460;
  const height = 152;
  const padTop = 14;
  const padBottom = 26;
  const plotH = height - padTop - padBottom;

  const maxVal = Math.max(...bars.map((b) => Math.max(b.expense || 0, b.income || 0, b.value || 0)), 1);
  const count = bars.length;
  const gap = count > 8 ? 8 : 14;
  const barW = Math.min(54, Math.floor((width - gap * (count - 1)) / count));
  const totalW = count * barW + (count - 1) * gap;
  const offsetX = Math.max(0, Math.floor((width - totalW) / 2));

  const rects = bars
    .map((b, i) => {
      const val = b.expense > 0 ? b.expense : b.value || 0;
      const ratio = val > 0 ? Math.max(0.14, val / maxVal) : 0.14;
      const h = Math.round(ratio * plotH);
      const x = offsetX + i * (barW + gap);
      const y = padTop + (plotH - h);
      const fill = b.active ? "url(#activeStripe)" : "#EDF0FA";
      const textFill = b.active ? "#181A26" : "#8A92A8";
      const weight = b.active ? "700" : "500";
      const tip = `${b.label}: Spend ${formatINR(b.expense)} · Income ${formatINR(b.income)}`;
      return `
        <g class="bar-group">
          <title>${esc(tip)}</title>
          <rect x="${x}" y="${y}" width="${barW}" height="${h}" rx="10" fill="${fill}" />
          <text x="${x + barW / 2}" y="${height - 6}" text-anchor="middle" font-size="11" font-weight="${weight}" fill="${textFill}">${esc(b.label)}</text>
        </g>
      `;
    })
    .join("");

  return `
    <svg viewBox="0 0 ${width} ${height}" width="100%" height="${height}" role="img" aria-label="Period analytics bar chart">
      <defs>
        <pattern id="activeStripe" width="10" height="10" patternUnits="userSpaceOnUse" patternTransform="rotate(32)">
          <rect width="10" height="10" fill="#7C69EF" />
          <line x1="0" y1="0" x2="0" y2="10" stroke="rgba(255,255,255,0.22)" stroke-width="4" />
        </pattern>
      </defs>
      ${rects}
    </svg>
  `;
}

export function renderWealthAreaChart(points = []) {
  if (!points.length) {
    return `<div class="empty-state"><p>Add an account or transaction to see your wealth trend.</p></div>`;
  }
  const width = 560;
  const height = 178;
  const padL = 56;
  const padR = 18;
  const padT = 36;
  const padB = 26;
  const plotW = width - padL - padR;
  const plotH = height - padT - padB;

  const vals = points.map((p) => Number(p.net_worth || 0));
  let minV = Math.min(...vals);
  let maxV = Math.max(...vals);
  if (minV === maxV) {
    minV = minV - 1000;
    maxV = maxV + 1000;
  } else {
    const pad = (maxV - minV) * 0.18;
    minV -= pad;
    maxV += pad;
  }

  const coords = points.map((p, idx) => {
    const x = padL + (points.length === 1 ? plotW / 2 : (idx / (points.length - 1)) * plotW);
    const y = padT + plotH - ((Number(p.net_worth || 0) - minV) / (maxV - minV)) * plotH;
    return { x, y, ...p };
  });

  const linePath = coords
    .map((c, i) => `${i === 0 ? "M" : "L"}${c.x.toFixed(1)},${c.y.toFixed(1)}`)
    .join(" ");
  const areaPath = `${linePath} L${coords[coords.length - 1].x.toFixed(1)},${(padT + plotH).toFixed(1)} L${coords[0].x.toFixed(1)},${(padT + plotH).toFixed(1)} Z`;

  const focus = coords[coords.length - 1];
  const midY = padT + plotH / 2;
  const midVal = (minV + maxV) / 2;

  const xLabels = coords
    .map((c, i) => {
      if (coords.length > 8 && i % 2 !== 0 && i !== coords.length - 1) return "";
      const isLast = i === coords.length - 1;
      return `<text x="${c.x.toFixed(1)}" y="${height - 6}" text-anchor="middle" font-size="10.5" font-weight="${isLast ? "700" : "500"}" fill="${isLast ? "#181A26" : "#8A92A8"}">${esc(c.label)}</text>`;
    })
    .join("");

  const badgeX = Math.min(width - 126, Math.max(padL, focus.x - 60));
  const badgeY = Math.max(4, focus.y - 34);

  return `
    <svg viewBox="0 0 ${width} ${height}" width="100%" height="${height}" role="img" aria-label="Wealth net worth trend chart">
      <defs>
        <linearGradient id="wealthAreaGrad" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0%" stop-color="#8A7BF2" stop-opacity="0.45" />
          <stop offset="100%" stop-color="#8A7BF2" stop-opacity="0.03" />
        </linearGradient>
      </defs>

      <!-- Horizontal guides -->
      <line x1="${padL}" y1="${padT}" x2="${width - padR}" y2="${padT}" stroke="#ECEFFA" stroke-dasharray="4 4" />
      <line x1="${padL}" y1="${midY}" x2="${width - padR}" y2="${midY}" stroke="#ECEFFA" stroke-dasharray="4 4" />
      <text x="${padL - 8}" y="${padT + 4}" text-anchor="end" font-size="10" fill="#8A92A8">${esc(formatCompactINR(maxV))}</text>
      <text x="${padL - 8}" y="${midY + 4}" text-anchor="end" font-size="10" fill="#8A92A8">${esc(formatCompactINR(midVal))}</text>

      <!-- Area & line -->
      <path d="${areaPath}" fill="url(#wealthAreaGrad)" />
      <path d="${linePath}" fill="none" stroke="#7C69EF" stroke-width="2.5" stroke-linejoin="round" stroke-linecap="round" />

      <!-- Focus marker -->
      <line x1="${focus.x.toFixed(1)}" y1="${focus.y.toFixed(1)}" x2="${focus.x.toFixed(1)}" y2="${(padT + plotH).toFixed(1)}" stroke="#7C69EF" stroke-dasharray="4 3" stroke-width="1.2" />
      <circle cx="${focus.x.toFixed(1)}" cy="${focus.y.toFixed(1)}" r="5" fill="#7C69EF" stroke="#fff" stroke-width="2.2" />

      <!-- Floating pill -->
      <g transform="translate(${badgeX.toFixed(1)}, ${badgeY.toFixed(1)})">
        <rect width="120" height="24" rx="8" fill="#F5F6FC" stroke="#E5E8F5" />
        <text x="60" y="15.5" text-anchor="middle" font-size="11" font-weight="700" fill="#181A26">${esc(formatINR(focus.net_worth))}</text>
      </g>

      ${xLabels}
    </svg>
  `;
}
