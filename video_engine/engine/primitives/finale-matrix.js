/**
 * 高定视觉积木：架构收尾矩阵（扫光顶边双核主卡 + 三支柱 + 按需扩展侧翼 + 实测数据底座）
 */
import { COLORS, lerp, reveal } from '../math-motion.js';
import {
  drawGlassCard, drawHairline, drawPulseDot, fontMono, fontSans
} from './canvas-core.js';

export function drawFinaleArchitectureMatrix(ctx, {
  W, H, p, t = 0,
  core = {
    kicker: 'CORE ARCHITECTURE  ·  闭环决策引擎',
    title: '智能研发平台  ×  核心算法引擎',
    sub: '数据筑基 · 算法驱动 · 安全可控的工程落地架构',
    footer: 'PRECISION INDUSTRIAL INTELLIGENCE ARCHITECTURE'
  },
  pillars = [
    {
      code: 'ENGINE · 算法核心', title: '自适应寻优引擎',
      desc1: '多代理模型与策略交叉验证择优', desc2: '后台零成本试算换挡，拒绝盲试', color: COLORS.goldBright
    },
    {
      code: 'SECURITY · 安全落地', title: '企业级私有化治理',
      desc1: '分级权限管控与实时红线审核', desc2: '内网沙箱隔离 · 核心数据不出厂', color: COLORS.titanium
    },
    {
      code: 'LOOP · 干湿闭环', title: '实测回流持续进化',
      desc1: '结果自动回填修正代理模型', desc2: '多轮迭代沉淀专属工艺知识资产', color: COLORS.data
    }
  ],
  extensions = {
    kicker: 'ON-DEMAND EXTENSIONS  ·  按需扩展',
    title: '文档知识与机理工具',
    items: [
      { tag: 'DOC KNOWLEDGE', title: '文献 / SOP / 内部文档', desc: '按需抽取工艺边界与历史经验', color: COLORS.know },
      { tag: 'MECHANISM', title: '机理工具按需调用', desc: '提供趋势佐证，不替代实测判断', color: COLORS.algo },
      { tag: 'OPEN ECOSYSTEM', title: '自有工具与设备接口', desc: '内网安全挂载既有模型与仪控系统', color: COLORS.data }
    ],
    footer: '按需融合 · 轻量化外挂 · 一切以实测为准'
  },
  foundation = {
    code: 'GROUND TRUTH BASE  ·  真实数据底座',
    title: '产线与实验室真实数据闭环托底',
    sub: '让每一次研发与工艺优化，少试错、更稳落地'
  },
  colors = COLORS
}) {
  ctx.clearRect(0, 0, W, H);
  const pBase = reveal(p, 0.04, 0.28);
  const pCore = reveal(p, 0.14, 0.44);
  const pExt = reveal(p, 0.36, 0.68);

  const wide = W >= 1300;
  const hasVertExt = !wide && Boolean(extensions) && H >= 1000;
  const coreX = 0;
  const coreW = wide ? Math.round(W * 0.68) : W;
  const coreH = wide ? 436 : 454;
  const vExtH = hasVertExt ? 444 : 0;
  const vGap = 54;
  const vBaseH = 224;
  const totalVertH = coreH + (hasVertExt ? (vGap + vExtH) : 0) + vGap + vBaseH;
  const coreY = wide ? 10 : Math.max(16, Math.round((H - totalVertH) * 0.38));

  const extX = wide ? (coreW + 52) : 0;
  const extY = wide ? coreY : (coreY + coreH + vGap);
  const extW = wide ? (W - extX) : W;
  const extH = wide ? coreH : vExtH;

  const baseY = wide ? 518 : (hasVertExt ? (extY + extH + vGap) : (coreY + coreH + vGap));
  const baseH = wide ? Math.max(150, H - baseY - 22) : Math.min(250, Math.max(176, H - baseY - 24));

  // 1. 双核主卡 + 金属扫光顶边
  ctx.save();
  ctx.globalAlpha = pCore;
  ctx.translate(0, lerp(-14, 0, pCore));

  drawGlassCard(ctx, {
    x: coreX, y: coreY, w: coreW, h: coreH, r: 18,
    bgTop: 'rgba(38, 33, 25, 0.93)', bgBottom: 'rgba(13, 16, 24, 0.96)',
    borderTop: 'rgba(243, 223, 180, 0.86)', borderBottom: 'rgba(210, 216, 226, 0.16)',
    lineWidth: 1.8
  });

  const sheenX = lerp(coreX - 120, coreX + coreW + 120, (t * 0.22) % 1);
  const shG = ctx.createLinearGradient(sheenX - 100, coreY, sheenX + 100, coreY);
  shG.addColorStop(0, 'rgba(243, 223, 180, 0)');
  shG.addColorStop(0.5, 'rgba(243, 223, 180, 0.72)');
  shG.addColorStop(1, 'rgba(243, 223, 180, 0)');
  ctx.fillStyle = shG;
  ctx.fillRect(coreX + 18, coreY, coreW - 36, 2.5);

  const coreMid = coreX + coreW / 2;
  ctx.textAlign = 'center';
  ctx.font = fontMono(13.5, 600);
  ctx.fillStyle = colors.gold;
  ctx.fillText(core.kicker, coreMid, coreY + 42);

  ctx.font = fontSans(wide ? 42 : 34, 700);
  ctx.fillStyle = colors.goldBright;
  ctx.fillText(core.title, coreMid, coreY + 104);

  ctx.font = fontSans(wide ? 19 : 16, 400);
  ctx.fillStyle = colors.titanium;
  ctx.fillText(core.sub, coreMid, coreY + 148);

  drawHairline(ctx, coreX + 44, coreY + 180, coreX + coreW - 44, coreY + 180, 'rgba(222, 192, 134, 0.24)');

  const pColW = (coreW - 88) / Math.max(1, pillars.length);
  pillars.forEach((pl, i) => {
    const px = coreX + 44 + i * pColW;
    if (i > 0) drawHairline(ctx, px, coreY + 206, px, coreY + 382, 'rgba(210, 216, 226, 0.13)');
    const mid = px + pColW / 2;
    ctx.textAlign = 'center';
    ctx.font = fontMono(12.5, 600);
    ctx.fillStyle = pl.color || colors.gold;
    ctx.fillText(pl.code, mid, coreY + 230);

    ctx.font = fontSans(22, 600);
    ctx.fillStyle = colors.ivory;
    ctx.fillText(pl.title, mid, coreY + 272);

    ctx.font = fontSans(14.5, 400);
    ctx.fillStyle = '#B4BDCB';
    ctx.fillText(pl.desc1 || '', mid, coreY + 314);
    ctx.fillStyle = '#9BA4B4';
    ctx.fillText(pl.desc2 || '', mid, coreY + 342);
  });

  ctx.font = fontMono(12, 500);
  ctx.fillStyle = colors.platinum;
  ctx.fillText(core.footer, coreMid, coreY + coreH - 20);
  ctx.restore();

  // 2. 按需扩展翼（16:9 横屏位于右侧；9:16 竖屏位于主卡与底座之间纵向承接）
  if ((wide || hasVertExt) && extensions) {
    ctx.save();
    ctx.globalAlpha = pExt;
    if (wide) {
      [132, 232, 332].forEach((ly, i) => {
        const col = i === 1 ? colors.algo : colors.know;
        drawHairline(ctx, extX, ly, coreX + coreW, ly, col + '99', true);
        const u = (t * 0.72 + i * 0.31) % 1;
        drawPulseDot(ctx, lerp(extX, coreX + coreW, u), ly, 3.8, col, pExt);
      });
    } else {
      [0.24, 0.50, 0.76].forEach((ratio, i) => {
        const x = Math.round(W * ratio);
        const col = i === 1 ? colors.algo : colors.know;
        drawHairline(ctx, x, extY, x, coreY + coreH, col + '99', true);
        const u = (t * 0.72 + i * 0.31) % 1;
        drawPulseDot(ctx, x, lerp(extY, coreY + coreH, u), 3.8, col, pExt);
      });
    }

    drawGlassCard(ctx, {
      x: extX, y: extY, w: extW, h: extH, r: 16,
      bgTop: 'rgba(14, 18, 28, 0.84)', bgBottom: 'rgba(11, 15, 23, 0.90)',
      borderTop: 'rgba(154, 156, 230, 0.44)', borderBottom: 'rgba(154, 156, 230, 0.24)',
      dashed: true
    });

    ctx.textAlign = 'left';
    ctx.font = fontMono(12, 600);
    ctx.fillStyle = colors.know;
    ctx.fillText(extensions.kicker, extX + 24, extY + 38);

    ctx.font = fontSans(23, 600);
    ctx.fillStyle = colors.ivory;
    ctx.fillText(extensions.title, extX + 24, extY + 76);

    drawHairline(ctx, extX + 24, extY + 96, extX + extW - 24, extY + 96);

    (extensions.items || []).slice(0, 3).forEach((ex, i) => {
      const ey = extY + 114 + i * 94;
      if (i > 0) drawHairline(ctx, extX + 24, ey - 8, extX + extW - 24, ey - 8, 'rgba(210, 216, 226, 0.10)');
      ctx.fillStyle = ex.color || colors.know;
      ctx.fillRect(extX + 24, ey + 6, 3, 66);
      ctx.font = fontMono(11.5, 600);
      ctx.fillStyle = ex.color || colors.know;
      ctx.fillText(ex.tag, extX + 40, ey + 18);
      ctx.font = fontSans(18, 600);
      ctx.fillStyle = colors.ivory;
      ctx.fillText(ex.title, extX + 40, ey + 46);
      ctx.font = fontSans(13.5, 400);
      ctx.fillStyle = '#9BA4B4';
      ctx.fillText(ex.desc, extX + 40, ey + 70);
    });

    ctx.textAlign = 'center';
    ctx.font = fontSans(13, 400);
    ctx.fillStyle = colors.platinum;
    ctx.fillText(extensions.footer || '', extX + extW / 2, extY + extH - 20);
    ctx.restore();
  }

  // 3. 底部真实数据托底条 + 上行数据脉冲通道
  ctx.save();
  ctx.globalAlpha = pBase;
  const cx = W / 2;
  const upperBottom = hasVertExt ? (extY + extH) : (coreY + coreH);
  [0.24, 0.50, 0.76].forEach((ratio, i) => {
    const x = Math.round(coreW * ratio);
    drawHairline(ctx, x, baseY, x, upperBottom, 'rgba(123, 180, 212, 0.55)', true);
    const u = (t * 0.68 + i * 0.28) % 1;
    drawPulseDot(ctx, x, lerp(baseY, upperBottom, u), 3.6, colors.data, pBase);
  });

  drawGlassCard(ctx, {
    x: 0, y: baseY, w: W, h: baseH, r: 16,
    bgTop: 'rgba(16, 24, 35, 0.88)', bgBottom: 'rgba(10, 15, 22, 0.94)',
    borderTop: 'rgba(123, 180, 212, 0.58)', borderBottom: 'rgba(123, 180, 212, 0.20)',
    lineWidth: 1.4
  });

  const baseMidY = baseY + Math.round(baseH * 0.5);
  ctx.textAlign = 'center';
  ctx.font = fontMono(13, 600);
  ctx.fillStyle = colors.data;
  ctx.fillText(foundation.code, cx, baseMidY - 38);

  ctx.font = fontSans(wide ? 28 : 26, 600);
  ctx.fillStyle = colors.ivory;
  ctx.fillText(foundation.title, cx, baseMidY + 10);

  ctx.font = fontSans(16.5, 400);
  ctx.fillStyle = '#B4BDCB';
  ctx.fillText(foundation.sub, cx, baseMidY + 50);
  ctx.restore();
}
