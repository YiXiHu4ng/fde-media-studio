/**
 * 确定性影院物理引擎、Cubic-Bezier (0.22, 1, 0.36, 1) 阻尼与一镜到底运镜状态机
 * 原生支持 4K 16:9 (3840x2160) 与 4K 9:16 (2160x3840) 及任意幕数配置。
 */
import { getLayoutPreset } from '../presets/layouts.js';
import { getThemePreset } from '../presets/themes.js';

export const DEFAULT_LAYOUT = getLayoutPreset('16:9');
export const STAGE_W = DEFAULT_LAYOUT.stageW;
export const STAGE_H = DEFAULT_LAYOUT.stageH;
export const LEFT_W = DEFAULT_LAYOUT.cotWidth;
export const RIGHT_W = DEFAULT_LAYOUT.rightWidth;
export const FULL_CANVAS_W = DEFAULT_LAYOUT.fullCanvasW;
export const RIGHT_CANVAS_W = DEFAULT_LAYOUT.rightCanvasW;
export const SCENE_CANVAS_H = DEFAULT_LAYOUT.sceneCanvasH;

export const COLORS = getThemePreset('obsidian-gold');

export function clamp(v, a = 0, b = 1) {
  return v < a ? a : v > b ? b : v;
}

export function lerp(a, b, t) {
  return a + (b - a) * t;
}

export function invLerp(a, b, v) {
  if (Math.abs(b - a) < 1e-9) return v >= b ? 1 : 0;
  return clamp((v - a) / (b - a), 0, 1);
}

export function smoothstep(edge0, edge1, x) {
  const t = invLerp(edge0, edge1, x);
  return t * t * (3 - 2 * t);
}

/**
 * 解析型 Cubic-Bezier 求解器（Newton-Raphson 6 步迭代）
 */
export function makeCubicBezier(x1, y1, x2, y2) {
  const cx = 3 * x1;
  const bx = 3 * (x2 - x1) - cx;
  const ax = 1 - cx - bx;
  const cy = 3 * y1;
  const by = 3 * (y2 - y1) - cy;
  const ay = 1 - cy - by;

  const sampleX = u => ((ax * u + bx) * u + cx) * u;
  const sampleY = u => ((ay * u + by) * u + cy) * u;
  const sampleDX = u => (3 * ax * u + 2 * bx) * u + cx;

  return function solve(x) {
    const t = clamp(x, 0, 1);
    if (t <= 0) return 0;
    if (t >= 1) return 1;
    let u = t;
    for (let i = 0; i < 6; i++) {
      const err = sampleX(u) - t;
      const d = sampleDX(u);
      if (Math.abs(err) < 1e-6 || Math.abs(d) < 1e-6) break;
      u = clamp(u - err / d, 0, 1);
    }
    return sampleY(u);
  };
}

// 核心影院阻尼曲线：cubic-bezier(0.22, 1, 0.36, 1)
export const easeCinema = makeCubicBezier(0.22, 1, 0.36, 1);
export const easeGlide = makeCubicBezier(0.45, 0, 0.20, 1);
export const easeInOutQuint = makeCubicBezier(0.76, 0, 0.24, 1);

export function reveal(p, start, end) {
  return easeCinema(invLerp(start, end, p));
}

/**
 * 确定性伪随机数（Mulberry32），确保多次/多机渲染像素完全一致
 */
export function mulberry32(seed) {
  let a = seed >>> 0;
  return function () {
    a |= 0;
    a = (a + 0x6D2B79F5) | 0;
    let t = Math.imul(a ^ (a >>> 15), 1 | a);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

/**
 * 漏斗 Hero 粒子分段平滑下降轨迹（与口播三道闸门节奏锁定）
 */
export function computeFunnelHeroY(p, yEntry = 56, yGate1 = 198, yGate2 = 342, yGate3 = 486, yExit = 584) {
  const yStart = yEntry - 18;
  const yEnd = yExit + 28;
  if (p <= 0.04) return yStart;
  if (p <= 0.25) return lerp(yStart, yGate1, smoothstep(0.04, 0.25, p));
  if (p <= 0.48) return lerp(yGate1, yGate2, smoothstep(0.25, 0.48, p));
  if (p <= 0.70) return lerp(yGate2, yGate3 + 18, smoothstep(0.48, 0.70, p));
  if (p <= 0.87) return lerp(yGate3 + 18, yEnd, smoothstep(0.70, 0.87, p));
  return yEnd;
}

/**
 * 从 timeline.acts 自动识别连续分屏区间（layout === 'split'）并计算平滑 splitMix 与单调 CoT 时钟。
 */
function computeSplitAndCot(t, acts, splitSet, cotRanges) {
  const isSplit = act => splitSet ? splitSet.has(act.id) : act.layout === 'split';

  // 1. 收集所有连续分屏段落 [startTime, endTime]
  const segments = [];
  let cur = null;
  for (let i = 0; i < acts.length; i++) {
    const act = acts[i];
    if (isSplit(act)) {
      if (!cur) cur = { start: act.actStart, end: act.end, acts: [act] };
      else {
        cur.end = act.end;
        cur.acts.push(act);
      }
    } else if (cur) {
      segments.push(cur);
      cur = null;
    }
  }
  if (cur) segments.push(cur);

  // 2. 平滑分屏混合系数（严禁瞬间跳变）
  let splitMix = 0;
  for (const seg of segments) {
    const enter = easeCinema(invLerp(seg.start - 0.35, seg.start + 0.65, t));
    const exit = seg.end >= acts[acts.length - 1].end - 0.01
      ? 0
      : easeCinema(invLerp(seg.end - 0.50, seg.end + 0.45, t));
    splitMix += enter * (1 - exit);
  }
  splitMix = clamp(splitMix, 0, 1);

  // 3. 单调递增的 CoT 时钟：仅在分屏幕推进，全屏幕精确冻结
  const splitActs = acts.filter(isSplit);
  if (splitActs.length === 0) {
    return { splitMix, cotClock: 0 };
  }

  let ranges = cotRanges;
  if (!ranges) {
    const totalSplitDur = splitActs.reduce((acc, a) => acc + Math.max(0.1, a.end - a.actStart), 0);
    let acc = 0;
    ranges = new Map();
    for (const a of splitActs) {
      const dur = Math.max(0.1, a.end - a.actStart);
      const c0 = acc / totalSplitDur;
      acc += dur;
      const c1 = acc / totalSplitDur;
      ranges.set(a.id, [c0, c1]);
    }
  }

  let cotClock = 0;
  for (const a of splitActs) {
    const [c0, c1] = ranges instanceof Map ? ranges.get(a.id) : (ranges[a.id] || [0, 1]);
    if (t <= a.actStart) {
      break;
    } else if (t <= a.end) {
      cotClock = lerp(c0, c1, invLerp(a.actStart, a.end, t));
      break;
    } else {
      cotClock = c1;
    }
  }

  return { splitMix, cotClock: clamp(cotClock, 0, 1) };
}

/**
 * 计算任意时间戳 tRaw（秒）下的一镜到底完整状态机。
 * 保证任意幕边界均由 1.04s 重叠 Z 轴推拉 + 移焦模糊衔接，彻底杜绝硬切。
 */
export function computeTimelineState(tRaw, timeline, options = {}) {
  const total = Math.max(0.1, Number(timeline.totalDuration) || 0.1);
  const t = clamp(Number.isFinite(tRaw) ? tRaw : 0, 0, total);
  const acts = timeline.acts || [];
  if (!acts.length) {
    throw new Error('timeline.acts 不能为空');
  }

  const transitionDir = options.transitionDir || {};
  const TRANS_PRE = Number(options.transPre ?? 0.48);
  const TRANS_POST = Number(options.transPost ?? 0.56);

  const actStates = acts.map((act, idx) => {
    const start = Number(act.actStart ?? 0);
    const end = Number(act.end ?? total);
    const dur = Math.max(0.1, end - start);
    const localP = clamp((t - start) / dur, 0, 1);

    let alpha = 0;
    let scale = 1;
    let translateY = 0;
    let blur = 0;
    let phase = 'hidden';

    const prevAct = idx > 0 ? acts[idx - 1] : null;
    const nextAct = idx < acts.length - 1 ? acts[idx + 1] : null;

    const enterDir = prevAct
      ? (transitionDir[`${prevAct.id}->${act.id}`] ?? (idx % 2 === 1 ? +1 : -1))
      : +1;
    const exitDir = nextAct
      ? (transitionDir[`${act.id}->${nextAct.id}`] ?? ((idx + 1) % 2 === 1 ? +1 : -1))
      : +1;

    const enterStart = idx === 0 ? 0 : start - TRANS_PRE * 0.90;
    const enterEnd = idx === 0 ? Math.min(0.85, dur * 0.4) : start + TRANS_POST;
    const exitStart = nextAct ? end - TRANS_PRE * 0.90 : total + 10;
    const exitEnd = nextAct ? end + TRANS_POST * 0.90 : total + 10;

    if (t >= enterStart && t <= exitEnd) {
      let inW = 1;
      let outW = 1;
      let inBlur = 0;
      let outBlur = 0;
      let inScale = 1;
      let outScale = 1;
      let inY = 0;
      let outY = 0;

      if (t < enterEnd) {
        const rawIn = invLerp(enterStart, enterEnd, t);
        const u = easeCinema(rawIn);
        inW = idx === 0 ? smoothstep(0, Math.min(0.55, enterEnd), t) : smoothstep(0.28, 0.94, rawIn);
        inScale = idx === 0
          ? lerp(1.05, 1.0, u)
          : lerp(enterDir > 0 ? 0.92 : 1.08, 1.0, u);
        inY = idx === 0 ? 0 : lerp(enterDir > 0 ? 22 : -22, 0, u);
        inBlur = idx === 0 ? (1 - u) * 3.5 : Math.pow(1 - rawIn, 1.45) * 10.5;
        phase = 'entering';
      } else {
        phase = 'active';
      }

      if (nextAct && t > exitStart) {
        const rawOut = invLerp(exitStart, exitEnd, t);
        const u = easeGlide(rawOut);
        outW = 1 - smoothstep(0.06, 0.68, rawOut);
        outScale = lerp(1.0, exitDir > 0 ? 1.10 : 0.91, u);
        outY = lerp(0, exitDir > 0 ? -24 : 24, u);
        outBlur = Math.pow(rawOut, 1.35) * 11.0;
        phase = 'exiting';
      }

      alpha = clamp(inW * outW, 0, 1);
      scale = inScale * outScale;
      translateY = inY + outY;
      blur = Math.max(inBlur, outBlur);
    }

    return {
      id: act.id,
      key: act.key,
      label: act.label,
      shortLabel: act.shortLabel,
      layout: act.layout || 'full',
      accent: act.accent || null,
      start,
      end,
      dur,
      p: localP,
      alpha,
      scale,
      translateY,
      blur,
      phase,
      visible: alpha > 0.004
    };
  });

  let primaryIdx = 0;
  let bestAlpha = -1;
  for (let i = 0; i < actStates.length; i++) {
    if (actStates[i].alpha > bestAlpha) {
      bestAlpha = actStates[i].alpha;
      primaryIdx = i;
    }
  }

  const { splitMix, cotClock } = computeSplitAndCot(
    t,
    acts,
    options.splitActs || null,
    options.cotRanges || null
  );

  let transitionPulse = 0;
  let activeTransition = null;
  for (let i = 0; i < acts.length - 1; i++) {
    const b = acts[i].end;
    const dist = Math.abs(t - b);
    if (dist < 0.65) {
      const pulse = Math.cos((dist / 0.65) * Math.PI * 0.5) ** 2;
      if (pulse > transitionPulse) {
        transitionPulse = pulse;
        activeTransition = {
          fromId: acts[i].id,
          toId: acts[i + 1].id,
          progress: clamp((t - (b - 0.65)) / 1.30, 0, 1),
          pulse
        };
      }
    }
  }

  let subText = '';
  let subAlpha = 0;
  for (const act of acts) {
    for (const s of act.subtitles || []) {
      if (t >= s.start - 0.04 && t <= s.end + 0.06) {
        const fi = smoothstep(s.start - 0.04, s.start + 0.10, t);
        const fo = 1 - smoothstep(s.end - 0.10, s.end + 0.04, t);
        const a = clamp(fi * fo, 0, 1);
        if (a > subAlpha) {
          subAlpha = a;
          subText = s.text;
        }
      }
    }
  }

  const masterFadeIn = smoothstep(0.0, Math.min(0.55, total * 0.25), t);

  return {
    t,
    total,
    progress: clamp(t / total, 0, 1),
    actStates,
    primaryAct: actStates[primaryIdx],
    splitMix,
    cotClock,
    transitionPulse,
    activeTransition,
    subText,
    subAlpha,
    masterFadeIn
  };
}
