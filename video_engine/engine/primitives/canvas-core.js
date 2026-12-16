/**
 * 瑞士光学精密 Canvas2D 核心原语：
 * - 统一使用内置开源字体 StudioSans (Noto Sans SC VF) & StudioMono (JetBrains Mono VF)
 * - 提供 HiDPI 绑定、光学磨砂卡、胶囊徽章、脉冲节点、平衡断行（算法级防单字孤行）
 */

export const FONTS = Object.freeze({
  sans: '"StudioSans", "Noto Sans SC", sans-serif',
  mono: '"StudioMono", "JetBrains Mono", monospace'
});

export function fontSans(sizePx, weight = 500) {
  return `${weight} ${sizePx}px ${FONTS.sans}`;
}

export function fontMono(sizePx, weight = 600) {
  return `${weight} ${sizePx}px ${FONTS.mono}`;
}

export function setupHiDPI(canvas, logicalW, logicalH, dpr = 2) {
  canvas.width = Math.round(logicalW * dpr);
  canvas.height = Math.round(logicalH * dpr);
  canvas.style.width = `${logicalW}px`;
  canvas.style.height = `${logicalH}px`;
  const ctx = canvas.getContext('2d');
  ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  return ctx;
}

export function drawRoundedRect(ctx, x, y, w, h, r = 12) {
  const rad = Math.min(r, w * 0.5, h * 0.5);
  ctx.beginPath();
  ctx.moveTo(x + rad, y);
  ctx.arcTo(x + w, y, x + w, y + h, rad);
  ctx.arcTo(x + w, y + h, x, y + h, rad);
  ctx.arcTo(x, y + h, x, y, rad);
  ctx.arcTo(x, y, x + w, y, rad);
  ctx.closePath();
}

/**
 * 瑞士光学磨砂卡（扁平化、1px 物理顶光边、严禁套娃嵌套）
 */
export function drawGlassCard(ctx, {
  x, y, w, h, r = 14,
  bgTop = 'rgba(24, 28, 39, 0.88)',
  bgBottom = 'rgba(12, 16, 24, 0.94)',
  borderTop = 'rgba(238, 242, 247, 0.34)',
  borderBottom = 'rgba(210, 216, 226, 0.14)',
  lineWidth = 1.2,
  dashed = false
}) {
  ctx.save();
  if (dashed) ctx.setLineDash([7, 5]);
  drawRoundedRect(ctx, x, y, w, h, r);
  const bg = ctx.createLinearGradient(x, y, x, y + h);
  bg.addColorStop(0, bgTop);
  bg.addColorStop(1, bgBottom);
  ctx.fillStyle = bg;
  ctx.fill();

  const brd = ctx.createLinearGradient(x, y, x, y + h);
  brd.addColorStop(0, borderTop);
  brd.addColorStop(1, borderBottom);
  ctx.strokeStyle = brd;
  ctx.lineWidth = lineWidth;
  ctx.stroke();
  ctx.restore();
}

export function drawBadge(ctx, {
  x, y, w, h = 30, text,
  textColor = '#B4BDCB',
  bg = 'rgba(99, 110, 130, 0.18)',
  border = 'rgba(210, 216, 226, 0.28)',
  fontSize = 13.5,
  weight = 500,
  mono = false
}) {
  ctx.save();
  drawRoundedRect(ctx, x, y, w, h, h / 2);
  ctx.fillStyle = bg;
  ctx.fill();
  ctx.strokeStyle = border;
  ctx.lineWidth = 1;
  ctx.stroke();
  ctx.textAlign = 'center';
  ctx.font = mono ? fontMono(fontSize, weight) : fontSans(fontSize, weight);
  ctx.fillStyle = textColor;
  ctx.fillText(text, x + w / 2, y + h * 0.66);
  ctx.restore();
}

export function drawPulseDot(ctx, x, y, r, color, alpha = 1) {
  ctx.save();
  ctx.globalAlpha = alpha;
  const g = ctx.createRadialGradient(x, y, 0, x, y, r * 3.3);
  g.addColorStop(0, color);
  g.addColorStop(0.45, color + '55');
  g.addColorStop(1, color + '00');
  ctx.fillStyle = g;
  ctx.beginPath();
  ctx.arc(x, y, r * 3.3, 0, Math.PI * 2);
  ctx.fill();
  ctx.fillStyle = '#EEF2F7';
  ctx.beginPath();
  ctx.arc(x, y, r * 0.65, 0, Math.PI * 2);
  ctx.fill();
  ctx.restore();
}

export function drawHairline(ctx, x1, y1, x2, y2, color = 'rgba(210, 216, 226, 0.13)', dashed = false) {
  ctx.save();
  ctx.strokeStyle = color;
  ctx.lineWidth = 1;
  if (dashed) ctx.setLineDash([4, 4]);
  ctx.beginPath();
  ctx.moveTo(x1, y1);
  ctx.lineTo(x2, y2);
  ctx.stroke();
  ctx.restore();
}

/**
 * 智能平衡断行（防止最后一行仅剩 1 个孤字）：
 * 若按 maxWidth 断行导致末行去除标点后仅有 1 个字符，则自动向前借 1~2 个字符以平衡视觉。
 */
export function splitBalancedLines(ctx, text, maxWidth) {
  const raw = String(text || '').trim();
  if (!raw) return [];
  if (ctx.measureText(raw).width <= maxWidth) return [raw];

  const chars = [...raw];
  const lines = [];
  let cur = '';
  for (const ch of chars) {
    const next = cur + ch;
    if (cur && ctx.measureText(next).width > maxWidth) {
      lines.push(cur);
      cur = ch;
    } else {
      cur = next;
    }
  }
  if (cur) lines.push(cur);

  // 防单字孤行均衡调整
  if (lines.length >= 2) {
    const last = lines[lines.length - 1];
    const cleanLast = last.replace(/[，。、；：！？""''（）()\-—,.!?;:\s]/g, '');
    if (cleanLast.length <= 1 && lines[lines.length - 2].length >= 4) {
      const prevChars = [...lines[lines.length - 2]];
      const borrow = prevChars.splice(-2).join('');
      lines[lines.length - 2] = prevChars.join('');
      lines[lines.length - 1] = borrow + last;
    }
  }
  return lines;
}

export function drawBalancedText(ctx, text, {
  x, y, maxWidth, lineHeight = 22, align = 'left', maxLines = 3
}) {
  const lines = splitBalancedLines(ctx, text, maxWidth).slice(0, maxLines);
  ctx.textAlign = align;
  lines.forEach((line, i) => {
    ctx.fillText(line, x, y + i * lineHeight);
  });
  return lines;
}
