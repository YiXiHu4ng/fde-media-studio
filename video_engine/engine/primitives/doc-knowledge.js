/**
 * 高定视觉积木：综合把关主卡 + 轻量化多源文档知识抽取扩展槽（文献 / 企业 SOP / 内部文档 + 机理参考）
 * 严格使用平衡两行文案，杜绝 14 字硬切导致的单字孤行。
 */
import { COLORS, lerp, reveal } from '../math-motion.js';
import {
  drawBadge, drawGlassCard, drawHairline, drawPulseDot, fontMono, fontSans
} from './canvas-core.js';

export function drawDocKnowledgeReview(ctx, {
  W, H, p, t = 0,
  primaryHeader = 'PRIMARY ASSESSMENT  ·  产线数据表现 × 工艺红线拉通评估',
  authorityBadge = '权威主判 · 一切以产线实测为准',
  candidateTitle = '候选方案  OPT-231',
  candidateMeta = '705°C × 8h  ·  目标置信窗',
  auditRows = [
    {
      idx: '01', source: '真实数据表现', title: '高潜力预测与历史锚点核验',
      detail: '邻域多组历史实测密集支撑，无外推失真风险', status: '数据达标 ✓', color: COLORS.data
    },
    {
      idx: '02', source: '工艺红线约束', title: '温度 / 设备 / 安全红线硬校验',
      detail: '严格落入产线安全工艺窗口，零越界触发记录', status: '红线通过 ✓', color: COLORS.gold
    },
    {
      idx: '03', source: '工况抗波动稳健度', title: '批次与温压漂移容差评估',
      detail: '叠加扰动模拟性能衰减 < 0.8%，具备量产稳健性', status: '稳健 0.92 ✓', color: COLORS.ok
    }
  ],
  scoreValue = '0.91',
  scoreVerdict = '主评通过 ✓',
  scoreSub = '准予进入漏斗筛选排序',
  docSources = [
    {
      code: 'DOC 01 · 行业文献', rule: '经验参数参考区间',
      note1: '提炼工艺机理与文献先验边界', note2: '辅助收敛初始寻优搜索范围', color: COLORS.know
    },
    {
      code: 'DOC 02 · 企业 SOP', rule: '安全操作与红线规程',
      note1: '自动提取车间隔爆与安全规程', note2: '同步校验现场执行红线条件', color: COLORS.data
    },
    {
      code: 'DOC 03 · 内部研发文档', rule: '历史失效与复盘结论',
      note1: '沉淀过往异常批次与边界教训', note2: '避免新方案重复触发已知缺陷', color: COLORS.gold
    }
  ],
  mechanismPlugin = {
    code: 'OPTIONAL MECHANISM PLUGIN',
    title: '物理趋势与合理性佐证',
    lines: ['• 按需调用机理仿真工具作参考', '• 仅作辅助佐证，不替代实测']
  },
  colors = COLORS
}) {
  ctx.clearRect(0, 0, W, H);
  const pMain = reveal(p, 0.02, 0.28);
  const pExt = reveal(p, 0.42, 0.82);
  const pVerdict = reveal(p, 0.60, 0.92);

  const wide = W >= 1000;
  const mY = 4;
  const mH = wide ? Math.round(H * 0.61) : Math.min(672, Math.round(H * 0.47));
  const extY = mY + mH + (wide ? 44 : 52);
  const extH = wide ? (H - extY - 4) : Math.min(680, H - extY - 8);

  // 1. 上方权威主评卡
  ctx.save();
  ctx.globalAlpha = pMain;
  drawGlassCard(ctx, {
    x: 0, y: mY, w: W, h: mH, r: 16,
    bgTop: 'rgba(24, 27, 37, 0.92)', bgBottom: 'rgba(12, 16, 24, 0.95)',
    borderTop: 'rgba(243, 223, 180, 0.66)', borderBottom: 'rgba(210, 216, 226, 0.14)',
    lineWidth: 1.5
  });

  ctx.textAlign = 'left';
  ctx.font = fontMono(wide ? 13 : 11.5, 600);
  ctx.fillStyle = colors.gold;
  ctx.fillText(primaryHeader, 32, mY + 34, wide ? (W - 340) : (W - 64));

  if (wide) {
    drawBadge(ctx, {
      x: W - 296, y: mY + 14, w: 264, h: 32,
      text: authorityBadge,
      textColor: colors.goldBright,
      bg: 'rgba(222, 192, 134, 0.14)',
      border: 'rgba(243, 223, 180, 0.62)',
      fontSize: 13.5, weight: 600
    });
  }

  ctx.textAlign = 'left';
  ctx.font = fontSans(wide ? 28 : 24, 600);
  ctx.fillStyle = colors.ivory;
  ctx.fillText(candidateTitle, 32, mY + 76);

  ctx.textAlign = 'right';
  ctx.font = fontMono(wide ? 15.5 : 13.5, 500);
  ctx.fillStyle = '#B4BDCB';
  ctx.fillText(candidateMeta, W - 32, mY + 74);

  const splitX = wide ? Math.round(W * 0.62) : (W - 32);
  drawHairline(ctx, 32, mY + 96, W - 32, mY + 96);
  if (wide) drawHairline(ctx, splitX, mY + 112, splitX, mY + mH - 22);

  const verdictBandH = wide ? 0 : 156;
  const rowsAvailH = mH - 122 - verdictBandH;
  const rowStep = Math.floor(rowsAvailH / Math.max(1, auditRows.length));
  auditRows.forEach((row, ri) => {
    const rp = reveal(p, 0.12 + ri * 0.10, 0.34 + ri * 0.10);
    const ry = mY + 112 + ri * rowStep;
    ctx.save();
    ctx.globalAlpha = pMain * rp;
    if (ri > 0) drawHairline(ctx, 32, ry - 4, wide ? (splitX - 24) : (W - 32), ry - 4, 'rgba(210, 216, 226, 0.10)');

    ctx.fillStyle = row.color || colors.data;
    ctx.fillRect(32, ry + 10, 3.5, Math.max(58, rowStep - 28));

    ctx.textAlign = 'left';
    ctx.font = fontMono(12, 600);
    ctx.fillStyle = row.color || colors.data;
    ctx.fillText(`${row.idx} · ${row.source}`, 50, ry + 24);

    ctx.font = fontSans(wide ? 19 : 17.5, 600);
    ctx.fillStyle = colors.ivory;
    ctx.fillText(row.title, 50, ry + 54);

    ctx.font = fontSans(wide ? 14.5 : 13.5, 400);
    ctx.fillStyle = '#A8B2C2';
    ctx.fillText(row.detail, 50, ry + 82, (wide ? splitX - 160 : W - 180));

    ctx.textAlign = 'right';
    ctx.font = fontMono(wide ? 15 : 14, 600);
    ctx.fillStyle = colors.ok;
    ctx.fillText(row.status, wide ? (splitX - 24) : (W - 32), ry + 50);
    ctx.restore();
  });

  if (wide) {
    const rx = splitX + 28;
    const rw = W - rx - 32;
    ctx.save();
    ctx.globalAlpha = pMain * pVerdict;
    ctx.textAlign = 'left';
    ctx.font = fontMono(12.5, 600);
    ctx.fillStyle = colors.platinum;
    ctx.fillText('CORE VERDICT  ·  综合主判', rx, mY + 132);

    ctx.font = fontMono(58, 700);
    ctx.fillStyle = colors.goldBright;
    ctx.fillText(scoreValue, rx, mY + 216);

    ctx.font = fontSans(17, 600);
    ctx.fillStyle = colors.ok;
    ctx.fillText(scoreVerdict, rx, mY + 260);

    drawHairline(ctx, rx, mY + 284, rx + rw, mY + 284, 'rgba(222, 192, 134, 0.36)');

    ctx.font = fontSans(20, 600);
    ctx.fillStyle = colors.goldBright;
    ctx.fillText(scoreSub, rx, mY + 324);

    ctx.font = fontSans(14.5, 400);
    ctx.fillStyle = '#9BA4B4';
    ctx.fillText('辅证信息仅作参考 · 最终以实测为准', rx, mY + 356);
    ctx.restore();
  } else {
    // 9:16 竖屏在主评卡底部完整呈现综合主判条（0.91 + 权威主判徽章）
    const vy = mY + mH - verdictBandH + 6;
    ctx.save();
    ctx.globalAlpha = pMain * pVerdict;
    drawHairline(ctx, 32, vy, W - 32, vy, 'rgba(222, 192, 134, 0.34)');

    ctx.textAlign = 'left';
    ctx.font = fontMono(12, 600);
    ctx.fillStyle = colors.platinum;
    ctx.fillText('CORE VERDICT · 综合主判', 32, vy + 28);

    ctx.font = fontMono(52, 700);
    ctx.fillStyle = colors.goldBright;
    ctx.fillText(scoreValue, 32, vy + 94);

    ctx.font = fontSans(16, 600);
    ctx.fillStyle = colors.ok;
    ctx.fillText(scoreVerdict, 32, vy + 126);

    const rightColX = 216;
    drawBadge(ctx, {
      x: rightColX, y: vy + 18, w: Math.min(276, W - rightColX - 32), h: 30,
      text: authorityBadge,
      textColor: colors.goldBright,
      bg: 'rgba(222, 192, 134, 0.14)',
      border: 'rgba(243, 223, 180, 0.62)',
      fontSize: 12.5, weight: 600
    });

    ctx.textAlign = 'left';
    ctx.font = fontSans(18.5, 600);
    ctx.fillStyle = colors.goldBright;
    ctx.fillText(scoreSub, rightColX, vy + 84, W - rightColX - 32);

    ctx.font = fontSans(13.5, 400);
    ctx.fillStyle = '#9BA4B4';
    ctx.fillText('辅证信息仅作参考 · 最终以实测为准', rightColX, vy + 118, W - rightColX - 32);
    ctx.restore();
  }
  ctx.restore();

  // 2. 上行虚线辅证通道
  ctx.save();
  ctx.globalAlpha = pExt;
  const conduitPositions = wide ? [0.20, 0.48, 0.80] : [0.24, 0.70];
  const conduitLabels = ['文献边界参考 ↑', 'SOP / 文档辅证 ↑', '机理趋势佐证 ↑'];
  conduitPositions.forEach((ratio, i) => {
    const lx = Math.round(W * ratio);
    const col = i === 2 ? colors.algo : colors.know;
    drawHairline(ctx, lx, extY, lx, mY + mH, col + '88', true);
    const u = (t * 0.7 + i * 0.33) % 1;
    drawPulseDot(ctx, lx, lerp(extY, mY + mH, u), 3.6, col, pExt * 0.85);
    ctx.textAlign = 'left';
    ctx.font = fontSans(13, 500);
    ctx.fillStyle = col;
    ctx.fillText(conduitLabels[i] || '', lx + 10, (extY + mY + mH) / 2 + 5);
  });
  ctx.restore();

  // 3. 底部按需扩展槽：多源文档知识抽取 + 可选机理外挂
  ctx.save();
  ctx.globalAlpha = pExt;
  ctx.translate(0, lerp(14, 0, pExt));
  drawGlassCard(ctx, {
    x: 0, y: extY, w: W, h: extH, r: 14,
    bgTop: 'rgba(13, 17, 26, 0.78)', bgBottom: 'rgba(11, 15, 22, 0.84)',
    borderTop: 'rgba(154, 156, 230, 0.42)', borderBottom: 'rgba(154, 156, 230, 0.28)',
    dashed: true
  });

  ctx.textAlign = 'left';
  ctx.font = fontMono(wide ? 12.5 : 11.5, 600);
  ctx.fillStyle = colors.know;
  ctx.fillText('OPTIONAL AUXILIARY EXTENSION SLOT  ·  多源文档知识抽取与机理按需扩展', 26, extY + 30, W - 52);
  drawHairline(ctx, 26, extY + 46, W - 26, extY + 46);

  if (wide) {
    const hasMech = Boolean(mechanismPlugin);
    const docAreaW = hasMech ? Math.round(W * 0.64) : W - 52;
    const dColW = docAreaW / Math.max(1, docSources.length);

    docSources.forEach((dc, i) => {
      const dx = 26 + i * dColW;
      if (i > 0) drawHairline(ctx, dx - 8, extY + 62, dx - 8, extY + extH - 18, 'rgba(210, 216, 226, 0.10)');
      ctx.fillStyle = dc.color || colors.know;
      ctx.fillRect(dx, extY + 68, 3, Math.max(96, extH - 96));

      ctx.textAlign = 'left';
      ctx.font = fontSans(13.5, 600);
      ctx.fillStyle = dc.color || colors.know;
      ctx.fillText(dc.code, dx + 14, extY + 84);

      ctx.font = fontSans(17, 600);
      ctx.fillStyle = colors.ivory;
      ctx.fillText(dc.rule, dx + 14, extY + 116);

      ctx.font = fontSans(13.5, 400);
      ctx.fillStyle = '#9BA4B4';
      ctx.fillText(dc.note1 || '', dx + 14, extY + 148);
      ctx.fillText(dc.note2 || '', dx + 14, extY + 172);
    });

    if (hasMech) {
      const mx = 26 + docAreaW + 24;
      drawHairline(ctx, mx - 18, extY + 60, mx - 18, extY + extH - 18);
      ctx.fillStyle = colors.algo;
      ctx.fillRect(mx, extY + 68, 3, Math.max(96, extH - 96));
      ctx.font = fontMono(12.5, 600);
      ctx.fillStyle = colors.algo;
      ctx.fillText(mechanismPlugin.code, mx + 14, extY + 84);
      ctx.font = fontSans(17, 600);
      ctx.fillStyle = colors.titanium;
      ctx.fillText(mechanismPlugin.title, mx + 14, extY + 116);
      ctx.font = fontSans(13.5, 400);
      ctx.fillStyle = '#9BA4B4';
      (mechanismPlugin.lines || []).slice(0, 2).forEach((ln, li) => {
        ctx.fillText(ln, mx + 14, extY + 148 + li * 24);
      });
    }
  } else {
    // 9:16 竖屏：3 源文档纵向舒展排列 + 底部完整机理扩展区，零窄列碰撞、零空洞
    const mechBandH = mechanismPlugin ? 154 : 0;
    const docListH = extH - 64 - mechBandH;
    const dStep = Math.floor(docListH / Math.max(1, docSources.length));

    docSources.forEach((dc, i) => {
      const dy = extY + 62 + i * dStep;
      if (i > 0) drawHairline(ctx, 26, dy - 8, W - 26, dy - 8, 'rgba(210, 216, 226, 0.10)');
      ctx.fillStyle = dc.color || colors.know;
      ctx.fillRect(26, dy + 6, 3.5, Math.max(76, dStep - 28));

      ctx.textAlign = 'left';
      ctx.font = fontMono(12, 600);
      ctx.fillStyle = dc.color || colors.know;
      ctx.fillText(dc.code, 42, dy + 22);

      ctx.font = fontSans(18, 600);
      ctx.fillStyle = colors.ivory;
      ctx.fillText(dc.rule, 42, dy + 52);

      ctx.font = fontSans(14, 400);
      ctx.fillStyle = '#9BA4B4';
      const combinedNote = [dc.note1, dc.note2].filter(Boolean).join(' · ');
      ctx.fillText(combinedNote, 42, dy + 82, W - 74);
    });

    if (mechanismPlugin) {
      const my = extY + extH - mechBandH + 6;
      drawHairline(ctx, 26, my, W - 26, my, 'rgba(209, 146, 102, 0.32)');
      ctx.fillStyle = colors.algo;
      ctx.fillRect(26, my + 20, 3.5, 104);

      ctx.textAlign = 'left';
      ctx.font = fontMono(12, 600);
      ctx.fillStyle = colors.algo;
      ctx.fillText(mechanismPlugin.code, 42, my + 36);

      ctx.font = fontSans(18, 600);
      ctx.fillStyle = colors.titanium;
      ctx.fillText(mechanismPlugin.title, 42, my + 66);

      ctx.font = fontSans(14, 400);
      ctx.fillStyle = '#9BA4B4';
      (mechanismPlugin.lines || []).slice(0, 2).forEach((ln, li) => {
        ctx.fillText(ln, 42, my + 96 + li * 24, W - 74);
      });
    }
  }
  ctx.restore();
}
