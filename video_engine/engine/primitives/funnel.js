/**
 * 高定视觉积木：正面光学玻璃筛选漏斗（三道闸门 + 退回/备选分流槽 + Hero 粒子追踪与不越界胶囊）
 */
import {
  COLORS, clamp, lerp, invLerp, smoothstep, reveal, mulberry32, computeFunnelHeroY
} from '../math-motion.js';
import { drawGlassCard, drawPulseDot, drawRoundedRect, fontMono, fontSans } from './canvas-core.js';

function createFunnelDots(seed = 772026) {
  const rnd = mulberry32(seed);
  const items = [];
  for (let i = 0; i < 42; i++) {
    let fate = 'survive';
    if (i === 18) fate = 'hero';
    else if (i % 3 === 0) fate = 'reject';
    else if (i % 3 === 1) fate = 'pending';
    items.push({
      id: i,
      fate,
      laneOffset: rnd() * 2 - 1,
      enterDelay: fate === 'hero' ? 0.08 : rnd() * 0.34,
      speed: fate === 'hero' ? 0.78 : 0.66 + rnd() * 0.24,
      score: fate === 'hero' ? 0.92 : 0.45 + rnd() * 0.38,
      r: fate === 'hero' ? 11.0 : 5.6 + rnd() * 2.0
    });
  }
  return items;
}

const dotCache = new Map();

export function drawScreeningFunnel(ctx, {
  W, H, p, t = 0,
  seed = 772026,
  entryLabel = '入口 · 384 组候选实验池（每枚圆点 = 一组候选）',
  gates = [
    { code: 'GATE 01', name: '工艺约束硬筛查', color: COLORS.reject },
    { code: 'GATE 02', name: '高潜力与补盲区统筹', color: COLORS.data },
    { code: 'GATE 03', name: '抗波动稳健性综合排序', color: COLORS.gold }
  ],
  rejectCard = {
    code: 'GATE 01 · REJECTED · 直接退回',
    title: '违背工艺约束退回',
    sub: '越过温度 / 设备 / SOP 红线直接剔除'
  },
  robustCard = {
    code: 'GATE 03 · ROBUST MULTI-CRITERIA',
    title: '抗波动稳健性综合排序',
    lines: ['统筹高潜力突破 · 补盲区探索', '叠加扰动容差锁定最优试车点']
  },
  telemetryCard = {
    code: 'SCREENING TELEMETRY · 筛选收敛',
    metric: '384  →  01',
    sub: '三道精密把关 · 显著压缩试车成本'
  },
  reserveCard = {
    code: 'GATE 02 · RESERVE · 分流备选',
    title: '低价值 / 重复工况分流',
    sub: '优先保留高潜力与补盲区候选'
  },
  heroLabel = '推荐候选 #01',
  pedestalTitle = '下一轮推荐实验 · 待验证',
  pedestalSub = '稳健评分 0.92 · 综合排序 #01 · 等待工程师复核确认',
  colors = COLORS
}) {
  ctx.clearRect(0, 0, W, H);
  if (!dotCache.has(seed)) dotCache.set(seed, createFunnelDots(seed));
  const dots = dotCache.get(seed);

  const cx = W * 0.50;
  const yEntry = 56;
  const yGate1 = Math.round(H * 0.25);
  const yGate2 = Math.round(H * 0.43);
  const yGate3 = Math.round(H * 0.61);
  const yExit = Math.round(H * 0.74);

  const wide = W >= 1400;
  const topHW = wide ? 310 : Math.round(W * 0.32);
  const g1HW = Math.round(topHW * 0.70);
  const g2HW = Math.round(topHW * 0.46);
  const g3HW = Math.round(topHW * 0.26);
  const exitHW = Math.max(36, Math.round(topHW * 0.14));

  const funnelHalfW = y => {
    if (y <= yEntry) return topHW;
    if (y <= yGate1) return lerp(topHW, g1HW, invLerp(yEntry, yGate1, y));
    if (y <= yGate2) return lerp(g1HW, g2HW, invLerp(yGate1, yGate2, y));
    if (y <= yGate3) return lerp(g2HW, g3HW, invLerp(yGate2, yGate3, y));
    return lerp(g3HW, exitHW, invLerp(yGate3, yExit, y));
  };

  const pFrame = reveal(p, 0.00, 0.16);
  const pPedestal = reveal(p, 0.72, 0.94);

  const boxW = wide ? 356 : 0;
  const rejBoxX = 56;
  const rejBoxY = 124;
  const rejBoxH = 180;
  const penBoxX = W - 56 - boxW;
  const penBoxY = 254;
  const penBoxH = 180;

  // 1. 光学玻璃漏斗主体
  ctx.save();
  ctx.globalAlpha = pFrame;

  const sampleYs = [];
  for (let y = yEntry; y <= yExit; y += 6) sampleYs.push(y);

  ctx.beginPath();
  ctx.moveTo(cx - funnelHalfW(yEntry), yEntry);
  for (const y of sampleYs) ctx.lineTo(cx - funnelHalfW(y), y);
  for (let i = sampleYs.length - 1; i >= 0; i--) ctx.lineTo(cx + funnelHalfW(sampleYs[i]), sampleYs[i]);
  ctx.closePath();

  const fGrad = ctx.createLinearGradient(cx - topHW, yEntry, cx + topHW, yExit);
  fGrad.addColorStop(0, 'rgba(28, 35, 49, 0.54)');
  fGrad.addColorStop(0.5, 'rgba(13, 17, 26, 0.70)');
  fGrad.addColorStop(1, 'rgba(30, 27, 22, 0.58)');
  ctx.fillStyle = fGrad;
  ctx.fill();

  ctx.strokeStyle = 'rgba(210, 216, 226, 0.44)';
  ctx.lineWidth = 1.8;
  ctx.beginPath();
  sampleYs.forEach((y, i) => (i === 0 ? ctx.moveTo(cx - funnelHalfW(y), y) : ctx.lineTo(cx - funnelHalfW(y), y)));
  ctx.stroke();
  ctx.beginPath();
  sampleYs.forEach((y, i) => (i === 0 ? ctx.moveTo(cx + funnelHalfW(y), y) : ctx.lineTo(cx + funnelHalfW(y), y)));
  ctx.stroke();

  // 顶部椭圆入口
  ctx.beginPath();
  ctx.ellipse(cx, yEntry, topHW, 16, 0, 0, Math.PI * 2);
  ctx.fillStyle = 'rgba(210, 216, 226, 0.06)';
  ctx.fill();
  ctx.strokeStyle = 'rgba(210, 216, 226, 0.48)';
  ctx.lineWidth = 1.6;
  ctx.stroke();

  ctx.textAlign = 'center';
  ctx.font = fontMono(14.5, 600);
  ctx.fillStyle = colors.titanium;
  ctx.fillText(entryLabel, cx, yEntry - 24);

  const gateYs = [yGate1, yGate2, yGate3];
  gates.forEach((g, gi) => {
    const gy = gateYs[gi];
    const hw = funnelHalfW(gy);
    ctx.beginPath();
    ctx.moveTo(cx - hw, gy);
    ctx.lineTo(cx + hw, gy);
    ctx.strokeStyle = (g.color || colors.gold) + '88';
    ctx.lineWidth = 1.6;
    ctx.setLineDash([7, 6]);
    ctx.stroke();
    ctx.setLineDash([]);

    ctx.textAlign = 'center';
    ctx.font = fontMono(12, 600);
    ctx.fillStyle = g.color || colors.gold;
    ctx.fillText(`${g.code} · ${g.name}`, cx, gy - 10);
  });

  // 出口喷嘴
  ctx.beginPath();
  ctx.ellipse(cx, yExit, exitHW, 8, 0, 0, Math.PI * 2);
  ctx.strokeStyle = 'rgba(243, 223, 180, 0.76)';
  ctx.lineWidth = 2;
  ctx.stroke();

  // 左右侧信息卡片（横屏模式）
  if (wide) {
    // 左上退回槽
    ctx.beginPath();
    ctx.moveTo(cx - funnelHalfW(yGate1), yGate1);
    ctx.bezierCurveTo(cx - 340, yGate1 + 4, rejBoxX + boxW + 76, rejBoxY + 126, rejBoxX + boxW, rejBoxY + 126);
    ctx.strokeStyle = 'rgba(168, 85, 85, 0.62)';
    ctx.lineWidth = 2;
    ctx.stroke();

    drawGlassCard(ctx, {
      x: rejBoxX, y: rejBoxY, w: boxW, h: rejBoxH,
      bgTop: 'rgba(28, 15, 17, 0.86)', bgBottom: 'rgba(20, 12, 14, 0.90)',
      borderTop: 'rgba(168, 85, 85, 0.64)', borderBottom: 'rgba(168, 85, 85, 0.25)'
    });
    ctx.textAlign = 'left';
    ctx.font = fontMono(12.5, 600);
    ctx.fillStyle = colors.reject;
    ctx.fillText(rejectCard.code, rejBoxX + 22, rejBoxY + 32);
    ctx.font = fontSans(22, 600);
    ctx.fillStyle = colors.ivory;
    ctx.fillText(rejectCard.title, rejBoxX + 22, rejBoxY + 66);
    ctx.font = fontSans(14.5, 400);
    ctx.fillStyle = '#A8B2C2';
    ctx.fillText(rejectCard.sub, rejBoxX + 22, rejBoxY + 96);

    // 左下稳健排序卡
    const ucbY = 392;
    drawGlassCard(ctx, {
      x: rejBoxX, y: ucbY, w: boxW, h: 152,
      borderTop: 'rgba(222, 192, 134, 0.45)'
    });
    ctx.font = fontMono(12.5, 600);
    ctx.fillStyle = colors.gold;
    ctx.fillText(robustCard.code, rejBoxX + 22, ucbY + 32);
    ctx.font = fontSans(20, 600);
    ctx.fillStyle = colors.goldBright;
    ctx.fillText(robustCard.title, rejBoxX + 22, ucbY + 64);
    ctx.font = fontSans(14.5, 400);
    ctx.fillStyle = '#B4BDCB';
    (robustCard.lines || []).slice(0, 2).forEach((ln, i) => {
      ctx.fillText(ln, rejBoxX + 22, ucbY + 98 + i * 26);
    });

    // 右上统计遥测卡
    drawGlassCard(ctx, { x: penBoxX, y: 66, w: boxW, h: 148 });
    ctx.font = fontMono(12.5, 600);
    ctx.fillStyle = colors.platinum;
    ctx.fillText(telemetryCard.code, penBoxX + 22, 98);
    ctx.font = fontMono(32, 600);
    ctx.fillStyle = colors.goldBright;
    ctx.fillText(telemetryCard.metric, penBoxX + 22, 148);
    ctx.font = fontSans(14.5, 400);
    ctx.fillStyle = '#B4BDCB';
    ctx.fillText(telemetryCard.sub, penBoxX + 22, 184);

    // 右下备选分流槽
    ctx.beginPath();
    ctx.moveTo(cx + funnelHalfW(yGate2), yGate2);
    ctx.bezierCurveTo(cx + 280, yGate2 + 6, penBoxX - 76, penBoxY + 126, penBoxX, penBoxY + 126);
    ctx.strokeStyle = 'rgba(123, 180, 212, 0.56)';
    ctx.lineWidth = 2;
    ctx.stroke();

    drawGlassCard(ctx, {
      x: penBoxX, y: penBoxY, w: boxW, h: penBoxH,
      borderTop: 'rgba(123, 180, 212, 0.54)'
    });
    ctx.font = fontMono(12.5, 600);
    ctx.fillStyle = colors.data;
    ctx.fillText(reserveCard.code, penBoxX + 22, penBoxY + 32);
    ctx.font = fontSans(22, 600);
    ctx.fillStyle = colors.ivory;
    ctx.fillText(reserveCard.title, penBoxX + 22, penBoxY + 66);
    ctx.font = fontSans(14.5, 400);
    ctx.fillStyle = colors.platinum;
    ctx.fillText(reserveCard.sub, penBoxX + 22, penBoxY + 96);
  }
  ctx.restore();

  // 2. 候选粒子流
  for (const d of dots) {
    if (d.fate === 'hero') continue;
    const localU = clamp((p - d.enterDelay * 0.9) / Math.max(0.45, d.speed), 0, 1);
    if (localU <= 0.005) continue;

    let x = cx;
    let y = yEntry;
    let col = '#C8D0DC';
    let alpha = 0.80;
    const uSmooth = smoothstep(0, 1, localU);

    if (d.fate === 'reject') {
      if (localU < 0.44 || !wide) {
        const k = smoothstep(0, 0.44, Math.min(localU, 0.44));
        y = lerp(yEntry - 16, yGate1, k);
        x = cx + d.laneOffset * (funnelHalfW(y) - 20);
        if (!wide && localU >= 0.44) alpha = lerp(0.8, 0.1, smoothstep(0.44, 0.85, localU));
      } else {
        const k = smoothstep(0.44, 1.0, localU);
        x = lerp(cx - funnelHalfW(yGate1) * 0.65, rejBoxX + boxW * 0.5 + d.laneOffset * 125, k);
        y = lerp(yGate1, rejBoxY + 144 + ((d.id % 2) * 2 - 1) * 10, k) - Math.sin(k * Math.PI) * 14;
        col = colors.reject;
        alpha = lerp(0.90, 0.76, k);
      }
    } else if (d.fate === 'pending') {
      if (localU < 0.60 || !wide) {
        const k = smoothstep(0, 0.60, Math.min(localU, 0.60));
        y = lerp(yEntry - 16, yGate2, k);
        x = cx + d.laneOffset * (funnelHalfW(y) - 18);
        if (!wide && localU >= 0.60) alpha = lerp(0.8, 0.1, smoothstep(0.60, 0.95, localU));
      } else {
        const k = smoothstep(0.60, 1.0, localU);
        x = lerp(cx + funnelHalfW(yGate2) * 0.65, penBoxX + boxW * 0.5 + d.laneOffset * 125, k);
        y = lerp(yGate2, penBoxY + 144 + ((d.id % 2) * 2 - 1) * 10, k) - Math.sin(k * Math.PI) * 12;
        col = colors.data;
        alpha = lerp(0.86, 0.78, k);
      }
    } else {
      y = lerp(yEntry - 14, yGate3 + 18 + (1 - d.score) * 52, uSmooth);
      x = cx + d.laneOffset * (funnelHalfW(y) - 16) * (1 - uSmooth * 0.45);
      col = colors.titanium;
      alpha = 0.72;
    }

    ctx.save();
    ctx.globalAlpha = alpha;
    ctx.beginPath();
    ctx.arc(x, y, d.r, 0, Math.PI * 2);
    ctx.fillStyle = col;
    ctx.fill();
    ctx.restore();
  }

  // 3. Hero 胜出粒子与碰撞安全追踪胶囊
  const hy = computeFunnelHeroY(p, yEntry, yGate1, yGate2, yGate3, yExit);
  const hNorm = invLerp(yEntry - 18, yExit + 28, hy);
  const hx = cx + Math.sin(hNorm * Math.PI * 2.1 + t * 0.4) * funnelHalfW(Math.min(hy, yExit)) * 0.16 * (1 - hNorm);
  drawPulseDot(ctx, hx, hy, 10.5, colors.goldBright, 1);

  if (wide && p < 0.84) {
    const pillW = 166;
    const pillH = 34;
    const wallR = cx + funnelHalfW(Math.min(hy, yExit));
    const maxPx = penBoxX - pillW - 22;
    const px = Math.min(maxPx, Math.max(hx + 52, wallR + 20));
    const py = clamp(hy - pillH / 2, 70, yExit - 24);
    if (px >= wallR + 12 && px + pillW <= penBoxX - 10) {
      ctx.save();
      ctx.globalAlpha = reveal(p, 0.08, 0.22) * (1 - smoothstep(0.76, 0.84, p));
      drawRoundedRect(ctx, px, py, pillW, pillH, 17);
      ctx.fillStyle = 'rgba(30, 26, 18, 0.90)';
      ctx.fill();
      ctx.strokeStyle = 'rgba(243, 223, 180, 0.65)';
      ctx.lineWidth = 1.2;
      ctx.stroke();
      ctx.textAlign = 'center';
      ctx.font = fontSans(13.5, 600);
      ctx.fillStyle = colors.goldBright;
      ctx.fillText(heroLabel, px + pillW / 2, py + 22);
      ctx.restore();
    }
  }

  // 4. 底部胜出底座卡
  if (pPedestal > 0.01) {
    const pedW = Math.min(760, W - 96);
    const pedH = 112;
    const pedX = cx - pedW / 2;
    const pedY = H - pedH - 18;
    ctx.save();
    ctx.globalAlpha = pPedestal;
    ctx.translate(0, lerp(14, 0, pPedestal));
    drawGlassCard(ctx, {
      x: pedX, y: pedY, w: pedW, h: pedH,
      bgTop: 'rgba(36, 32, 24, 0.92)', bgBottom: 'rgba(14, 17, 26, 0.96)',
      borderTop: 'rgba(243, 223, 180, 0.78)', borderBottom: 'rgba(222, 192, 134, 0.28)',
      lineWidth: 1.5
    });
    ctx.textAlign = 'center';
    ctx.font = fontSans(25, 600);
    ctx.fillStyle = colors.goldBright;
    ctx.fillText(pedestalTitle, cx, pedY + 48);
    ctx.font = fontSans(15.5, 400);
    ctx.fillStyle = '#B4BDCB';
    ctx.fillText(pedestalSub, cx, pedY + 82);
    ctx.restore();
  }
}
