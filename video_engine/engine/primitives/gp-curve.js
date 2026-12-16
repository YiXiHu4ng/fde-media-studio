/**
 * 高定视觉积木：高斯过程代理模型响应曲线 + 95% 置信带 + 潜力区/盲区诊断 + 推荐/实测回填
 */
import { COLORS, clamp, lerp, reveal } from '../math-motion.js';
import { drawBadge, drawPulseDot, fontMono, fontSans } from './canvas-core.js';

export function drawGpCurvePanel(ctx, {
  W, H, p, t = 0,
  headerText = 'SURROGATE DISTRIBUTION  ·  预测响应曲线 + 95% 置信带',
  demoBadge = '演示示意数据',
  xRange = [650, 800],
  yRange = [136, 162],
  xTicks = [660, 680, 700, 720, 740, 760, 780, 800],
  yTicks = [140, 145, 150, 155, 160],
  xLabel = '工艺温度 (°C)  —  演示示意',
  yLabel = '目标性能指标',
  historyPoints = [
    { x: 662, y: 146.5 }, { x: 672, y: 148.9 }, { x: 682, y: 151.7 },
    { x: 691, y: 154.0 }, { x: 697, y: 155.3 }, { x: 711, y: 155.6, best: true },
    { x: 718, y: 154.4 }, { x: 726, y: 152.3 }, { x: 734, y: 150.1 },
    { x: 742, y: 148.0 }
  ],
  meanFn = x => 143.4 + 13.0 * Math.exp(-Math.pow((x - 705) / 36, 2)) - 0.014 * Math.max(0, x - 738),
  stdFn = null,
  zones = [
    { x0: 694, x1: 722, title: '有潜力区间', sub: '694–722°C', tone: 'gold' },
    { x0: 748, x1: 795, title: '还不确定区域', sub: '高方差 · 缺样本', tone: 'muted' }
  ],
  recommendedPoint = null,
  measuredPoint = null,
  sideCards = [],
  colors = COLORS
}) {
  ctx.clearRect(0, 0, W, H);

  const pAxes = reveal(p, 0.02, 0.18);
  const pCurve = reveal(p, 0.30, 0.62);
  const pZones = reveal(p, 0.56, 0.86);

  const hasRail = sideCards.length > 0 && W >= 1000;
  const px0 = 86;
  const py0 = 82;
  const pw = hasRail ? Math.round(W * 0.60) : W - 126;
  const ph = H - 180;

  const [xMin, xMax] = xRange;
  const [yMin, yMax] = yRange;
  const mapX = v => px0 + ((v - xMin) / (xMax - xMin)) * pw;
  const mapY = v => py0 + ph - ((v - yMin) / (yMax - yMin)) * ph;

  const effectiveStd = stdFn || (x => {
    let dMin = 999;
    for (const pt of historyPoints) dMin = Math.min(dMin, Math.abs(x - pt.x));
    const localStd = 0.72 + Math.min(dMin, 14) * 0.145;
    const rightUnc = x > 742 ? Math.pow((x - 742) / 24, 1.32) * 3.2 : 0;
    const leftUnc = x < 662 ? Math.pow((662 - x) / 16, 1.2) * 1.4 : 0;
    return localStd + rightUnc + leftUnc;
  });

  // 顶部标识 + 演示示意数据胶囊（窄屏自动限制 headerText 最大宽度防碰撞）
  ctx.textAlign = 'left';
  ctx.font = fontMono(W < 900 ? 11.5 : 13.5, 600);
  ctx.fillStyle = colors.gold;
  const badgeX = px0 + pw - 146;
  const headerMaxW = demoBadge ? Math.max(200, badgeX - 46) : (W - 64);
  ctx.fillText(headerText, 32, 40, headerMaxW);

  if (demoBadge) {
    drawBadge(ctx, {
      x: badgeX,
      y: 18,
      w: 146,
      h: 30,
      text: demoBadge
    });
  }

  // 潜力区 / 不确定区高亮带
  if (pZones > 0.01) {
    ctx.save();
    ctx.globalAlpha = pZones;
    for (const z of zones) {
      const zx1 = mapX(z.x0);
      const zx2 = mapX(z.x1);
      const isGold = z.tone === 'gold';
      const grad = ctx.createLinearGradient(0, py0, 0, py0 + ph);
      grad.addColorStop(0, isGold ? 'rgba(222, 192, 134, 0.22)' : 'rgba(99, 110, 130, 0.26)');
      grad.addColorStop(1, isGold ? 'rgba(222, 192, 134, 0.03)' : 'rgba(99, 110, 130, 0.05)');
      ctx.fillStyle = grad;
      ctx.fillRect(zx1, py0, zx2 - zx1, ph);

      ctx.strokeStyle = isGold ? 'rgba(222, 192, 134, 0.55)' : 'rgba(138, 147, 162, 0.45)';
      ctx.lineWidth = 1;
      ctx.setLineDash([4, 5]);
      ctx.beginPath();
      ctx.moveTo(zx1, py0); ctx.lineTo(zx1, py0 + ph);
      ctx.moveTo(zx2, py0); ctx.lineTo(zx2, py0 + ph);
      ctx.stroke();
      ctx.setLineDash([]);

      ctx.textAlign = 'center';
      ctx.font = fontSans(18, 600);
      ctx.fillStyle = isGold ? colors.goldBright : '#C6CEDB';
      ctx.fillText(z.title, (zx1 + zx2) / 2, py0 + 36);
      ctx.font = fontMono(13, 500);
      ctx.fillStyle = isGold ? colors.gold : colors.platinum;
      ctx.fillText(z.sub, (zx1 + zx2) / 2, py0 + 58);
    }
    ctx.restore();
  }

  // 科研坐标网格
  ctx.save();
  ctx.globalAlpha = pAxes;
  ctx.strokeStyle = 'rgba(210, 216, 226, 0.09)';
  ctx.lineWidth = 1;
  for (const y of yTicks) {
    const yy = mapY(y);
    ctx.beginPath(); ctx.moveTo(px0, yy); ctx.lineTo(px0 + pw, yy); ctx.stroke();
    ctx.textAlign = 'right';
    ctx.font = fontMono(13.5, 400);
    ctx.fillStyle = colors.platinum;
    ctx.fillText(String(y), px0 - 12, yy + 5);
  }
  for (const x of xTicks) {
    const xx = mapX(x);
    ctx.beginPath(); ctx.moveTo(xx, py0); ctx.lineTo(xx, py0 + ph); ctx.stroke();
    ctx.textAlign = 'center';
    ctx.font = fontMono(13.5, 400);
    ctx.fillStyle = colors.platinum;
    ctx.fillText(String(x), xx, py0 + ph + 24);
  }

  ctx.strokeStyle = 'rgba(210, 216, 226, 0.36)';
  ctx.lineWidth = 1.4;
  ctx.beginPath();
  ctx.moveTo(px0, py0); ctx.lineTo(px0, py0 + ph); ctx.lineTo(px0 + pw, py0 + ph);
  ctx.stroke();

  ctx.textAlign = 'center';
  ctx.font = fontSans(16.5, 500);
  ctx.fillStyle = colors.titanium;
  ctx.fillText(xLabel, px0 + pw / 2, py0 + ph + 56);

  ctx.save();
  ctx.translate(28, py0 + ph / 2);
  ctx.rotate(-Math.PI / 2);
  ctx.fillText(yLabel, 0, 0);
  ctx.restore();
  ctx.restore();

  // 预测均值曲线 + 95% 置信带
  if (pCurve > 0.01) {
    const maxSampleX = lerp(xMin, xMax, pCurve);
    const steps = 140;
    const pts = [];
    for (let i = 0; i <= steps; i++) {
      const xv = xMin + (i / steps) * (xMax - xMin);
      if (xv > maxSampleX) break;
      const mu = meanFn(xv);
      const sd = effectiveStd(xv);
      pts.push({
        x: mapX(xv),
        y: mapY(clamp(mu, yMin + 0.5, yMax - 0.5)),
        yHi: mapY(clamp(mu + sd, yMin + 0.5, yMax - 0.5)),
        yLo: mapY(clamp(mu - sd, yMin + 0.5, yMax - 0.5))
      });
    }
    if (pts.length > 1) {
      ctx.save();
      ctx.beginPath();
      ctx.moveTo(pts[0].x, pts[0].yHi);
      for (const pt of pts) ctx.lineTo(pt.x, pt.yHi);
      for (let i = pts.length - 1; i >= 0; i--) ctx.lineTo(pts[i].x, pts[i].yLo);
      ctx.closePath();
      ctx.fillStyle = 'rgba(99, 110, 130, 0.28)';
      ctx.fill();

      ctx.strokeStyle = 'rgba(138, 147, 162, 0.34)';
      ctx.lineWidth = 1;
      ctx.beginPath();
      pts.forEach((pt, i) => (i === 0 ? ctx.moveTo(pt.x, pt.yHi) : ctx.lineTo(pt.x, pt.yHi)));
      ctx.stroke();
      ctx.beginPath();
      pts.forEach((pt, i) => (i === 0 ? ctx.moveTo(pt.x, pt.yLo) : ctx.lineTo(pt.x, pt.yLo)));
      ctx.stroke();

      const cg = ctx.createLinearGradient(px0, 0, px0 + pw, 0);
      cg.addColorStop(0, colors.platinum);
      cg.addColorStop(0.40, colors.goldBright);
      cg.addColorStop(0.60, colors.gold);
      cg.addColorStop(1, colors.data);
      ctx.strokeStyle = cg;
      ctx.lineWidth = 3.2;
      ctx.beginPath();
      pts.forEach((pt, i) => (i === 0 ? ctx.moveTo(pt.x, pt.y) : ctx.lineTo(pt.x, pt.y)));
      ctx.stroke();
      ctx.restore();
    }
  }

  // 历史实测落点
  historyPoints.forEach((pt, idx) => {
    const dp = reveal(p, 0.08 + idx * 0.025, 0.20 + idx * 0.025);
    if (dp <= 0.01) return;
    const xx = mapX(pt.x);
    const yy = lerp(py0 + 18, mapY(pt.y), dp);
    ctx.save();
    ctx.globalAlpha = dp;
    ctx.beginPath();
    ctx.arc(xx, yy, pt.best ? 7 : 5, 0, Math.PI * 2);
    ctx.fillStyle = pt.best ? colors.goldBright : colors.data;
    ctx.fill();
    ctx.strokeStyle = '#07090D';
    ctx.lineWidth = 1.6;
    ctx.stroke();
    ctx.restore();
  });

  // 推荐点（虚线金圈）与实测回填点（冷青脉冲）
  if (recommendedPoint) {
    const rp = reveal(p, 0.50, 0.72);
    if (rp > 0.02) {
      const rx = mapX(recommendedPoint.x);
      const ry = mapY(recommendedPoint.y);
      ctx.save();
      ctx.globalAlpha = rp;
      ctx.setLineDash([4, 3]);
      ctx.strokeStyle = colors.goldBright;
      ctx.lineWidth = 2;
      ctx.beginPath();
      ctx.arc(rx, ry, 11, 0, Math.PI * 2);
      ctx.stroke();
      ctx.setLineDash([]);
      ctx.restore();
    }
  }
  if (measuredPoint) {
    const mp = reveal(p, 0.70, 0.90);
    if (mp > 0.02) {
      const mx = mapX(measuredPoint.x);
      const my = mapY(measuredPoint.y);
      drawPulseDot(ctx, mx, my, 6.5, colors.data, mp);
    }
  }

  // 右侧扁平诊断信息栏（零套娃）
  if (hasRail) {
    const rx = px0 + pw + 34;
    const rw = W - rx - 30;
    let curY = py0 + 8;
    sideCards.forEach((card, ci) => {
      const cp = reveal(p, 0.24 + ci * 0.16, 0.48 + ci * 0.16);
      if (cp <= 0.01) return;
      ctx.save();
      ctx.globalAlpha = cp;
      if (ci > 0) {
        ctx.strokeStyle = 'rgba(210, 216, 226, 0.12)';
        ctx.beginPath();
        ctx.moveTo(rx, curY - 12);
        ctx.lineTo(rx + rw, curY - 12);
        ctx.stroke();
      }
      const accent = card.color || colors.gold;
      ctx.fillStyle = accent;
      ctx.fillRect(rx, curY + 4, 3.5, 112);

      ctx.textAlign = 'left';
      ctx.font = fontMono(12, 600);
      ctx.fillStyle = accent;
      ctx.fillText(card.code || `DIAG 0${ci + 1}`, rx + 16, curY + 18);

      ctx.font = fontSans(20, 600);
      ctx.fillStyle = colors.ivory;
      ctx.fillText(card.title, rx + 16, curY + 50);

      ctx.font = fontSans(14.5, 400);
      ctx.fillStyle = '#A8B2C2';
      (card.lines || []).slice(0, 2).forEach((ln, li) => {
        ctx.fillText(ln, rx + 16, curY + 80 + li * 24);
      });
      ctx.restore();
      curY += 156;
    });
  }

  // 轻微时间呼吸感避免静止死图
  void t;
}
