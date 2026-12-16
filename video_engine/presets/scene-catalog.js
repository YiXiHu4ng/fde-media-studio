/**
 * 声明式场景目录（Scene Catalog）
 * 新建宣传片可直接通过 project.config.json 的 act.sceneType 复用经过实战验证的 4K 高定幕模板，
 * 也可在项目的 scenes.js 中传入自定义渲染器覆盖任意幕。
 */
import { COLORS, clamp, lerp, reveal } from '../engine/math-motion.js';
import {
  drawDocKnowledgeReview,
  drawFinaleArchitectureMatrix,
  drawGlassCard,
  drawGpCurvePanel,
  drawScreeningFunnel,
  fontMono,
  fontSans
} from '../engine/primitives/index.js';

function renderHeroManifold(ctx, { W, H, p, actConfig, colors = COLORS }) {
  ctx.clearRect(0, 0, W, H);
  const expand = reveal(p, 0.03, 0.26);
  const converge = reveal(p, 0.48, 0.82);

  // Phase A: 三维工艺空间轴标
  const spaceAlpha = expand * clamp(1 - converge * 1.45, 0, 1);
  if (spaceAlpha > 0.01) {
    ctx.save();
    ctx.globalAlpha = spaceAlpha;
    const axes = actConfig.sceneProps?.axes || [
      { code: 'AXIS X · PARAMETERS', label: '工艺参数 · 温度 / 时长 / 压力' },
      { code: 'AXIS Y · FLUCTUATION', label: '复杂工况 · 批次 / 环境波动' },
      { code: 'AXIS Z · FORMULATION', label: '配方控制 · 成分 / 曲线 / 速率' }
    ];
    const positions = [
      { x: Math.round(W * 0.14), y: 170, align: 'left' },
      { x: Math.round(W * 0.86), y: 170, align: 'right' },
      { x: Math.round(W * 0.86), y: Math.round(H * 0.60), align: 'right' }
    ];
    axes.slice(0, 3).forEach((ax, i) => {
      const pos = positions[i];
      ctx.textAlign = pos.align;
      ctx.font = fontMono(13, 500);
      ctx.fillStyle = colors.gold;
      ctx.fillText(ax.code, pos.x, pos.y - 10);
      ctx.font = fontSans(20, 500);
      ctx.fillStyle = colors.ivory;
      ctx.fillText(ax.label, pos.x, pos.y + 20);
    });
    ctx.restore();
  }

  // Phase B: 三路汇聚信息卡 + 底部引擎核心卡（与 WebGL2 3D 流形锚点对齐）
  if (converge > 0.01) {
    ctx.save();
    ctx.globalAlpha = converge;
    const pillars = actConfig.sceneProps?.pillars || [
      { code: 'DATA · 数据根基', title: '产线历史实测', desc: '清洗治理与分布洞察', color: colors.data },
      { code: 'CORE · 算法引擎', title: 'AgenticBO 核心', desc: '自适应建模与稳健寻优', color: colors.goldBright },
      { code: 'KNOW · 文档辅证', title: '知识与机理参考', desc: '按需抽取文献与 SOP', color: colors.know }
    ];
    const marginX = Math.round(W * 0.12);
    const gap = 28;
    const cardW = Math.round((W - marginX * 2 - gap * 2) / 3);
    const cardH = 128;
    const cardY = 24;

    pillars.slice(0, 3).forEach((pl, i) => {
      const cx = marginX + i * (cardW + gap);
      drawGlassCard(ctx, {
        x: cx, y: cardY, w: cardW, h: cardH,
        borderTop: (pl.color || colors.gold) + '99'
      });
      ctx.textAlign = 'center';
      ctx.font = fontMono(12, 600);
      ctx.fillStyle = pl.color || colors.gold;
      ctx.fillText(pl.code, cx + cardW / 2, cardY + 32);
      ctx.font = fontSans(22, 600);
      ctx.fillStyle = colors.ivory;
      ctx.fillText(pl.title, cx + cardW / 2, cardY + 68);
      ctx.font = fontSans(14.5, 400);
      ctx.fillStyle = '#A8B2C2';
      ctx.fillText(pl.desc, cx + cardW / 2, cardY + 102);
    });

    const coreW = W - marginX * 2;
    const coreH = 178;
    const coreY = H - coreH - 42;
    drawGlassCard(ctx, {
      x: marginX, y: coreY, w: coreW, h: coreH, r: 16,
      bgTop: 'rgba(36, 31, 23, 0.90)', bgBottom: 'rgba(13, 17, 25, 0.95)',
      borderTop: 'rgba(243, 223, 180, 0.72)', lineWidth: 1.6
    });
    const heroCard = actConfig.sceneProps?.heroCard || {
      kicker: 'CLOSED-LOOP DECISION ENGINE',
      title: '数据驱动 × 算法择优 × 干湿闭环',
      sub: '让每一次研发与工艺试车，更准、更省、更稳落地'
    };
    ctx.textAlign = 'center';
    ctx.font = fontMono(13, 600);
    ctx.fillStyle = colors.gold;
    ctx.fillText(heroCard.kicker, W / 2, coreY + 42);
    ctx.font = fontSans(34, 700);
    ctx.fillStyle = colors.goldBright;
    ctx.fillText(heroCard.title, W / 2, coreY + 96);
    ctx.font = fontSans(18, 400);
    ctx.fillStyle = colors.titanium;
    ctx.fillText(heroCard.sub, W / 2, coreY + 140);
    ctx.restore();
  }
}

export const BUILTIN_SCENES = {
  'hero-manifold': renderHeroManifold,
  'gp-distribution': (ctx, args) => drawGpCurvePanel(ctx, {
    W: args.W, H: args.H, p: args.p, t: args.t,
    colors: args.colors,
    ...(args.actConfig.sceneProps || {})
  }),
  'doc-review': (ctx, args) => drawDocKnowledgeReview(ctx, {
    W: args.W, H: args.H, p: args.p, t: args.t,
    colors: args.colors,
    ...(args.actConfig.sceneProps || {})
  }),
  'screening-funnel': (ctx, args) => drawScreeningFunnel(ctx, {
    W: args.W, H: args.H, p: args.p, t: args.t,
    colors: args.colors,
    ...(args.actConfig.sceneProps || {})
  }),
  'finale-matrix': (ctx, args) => drawFinaleArchitectureMatrix(ctx, {
    W: args.W, H: args.H, p: args.p, t: args.t,
    colors: args.colors,
    ...(args.actConfig.sceneProps || {})
  })
};
