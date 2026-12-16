/**
 * cinema-promo-studio 声明式 4K 渲染引擎引导器
 * - 自动绑定画幅（16:9 / 9:16）、强制预加载内置开源字体（零跨 OS 字宽差异）
 * - 自动挂载 WebGL2 影棚基底 + 2.5% 动态胶片微噪点 + 左侧思维链 + 各幕场景
 * - 对外暴露确定性接口：window.renderAt(tSec, frameIdx) 与 window.getEngineDiagnostics()
 */
import { computeTimelineState, lerp } from './math-motion.js';
import { CinemaWebGLEngine } from './webgl-pbr.js';
import { buildCotTrack, measureCotMetrics, updateCotTrack } from './cot-track.js';
import { setupHiDPI } from './primitives/canvas-core.js';
import { getLayoutPreset } from '../presets/layouts.js';
import { getThemePreset } from '../presets/themes.js';
import { BUILTIN_SCENES } from '../presets/scene-catalog.js';

function escapeHtml(str) {
  return String(str ?? '')
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&#39;');
}

function formatTimecode(sec) {
  const m = Math.floor(sec / 60);
  const s = sec % 60;
  return `${String(m).padStart(2, '0')}:${s.toFixed(1).padStart(4, '0')}`;
}

function measureRectHidden(layerEl, targetEl) {
  if (!layerEl || !targetEl) return null;
  const prevDisp = layerEl.style.display;
  const prevVis = layerEl.style.visibility;
  const prevTrans = layerEl.style.transform;
  layerEl.style.display = 'block';
  layerEl.style.visibility = 'hidden';
  layerEl.style.transform = 'none';
  const rect = targetEl.getBoundingClientRect();
  layerEl.style.display = prevDisp;
  layerEl.style.visibility = prevVis;
  layerEl.style.transform = prevTrans;
  return rect;
}

/**
 * 强制预加载全部内置可变字体字重，避免首帧 Canvas2D 回退到系统默认字体
 */
async function preloadStudioFonts() {
  const specs = [
    '400 24px "StudioSans"',
    '500 24px "StudioSans"',
    '600 24px "StudioSans"',
    '700 24px "StudioSans"',
    '400 16px "StudioMono"',
    '500 16px "StudioMono"',
    '600 16px "StudioMono"',
    '700 16px "StudioMono"'
  ];
  await Promise.all(specs.map(s => document.fonts.load(s, '工艺优化平台AgenticBO0123456789').catch(() => null)));
  await document.fonts.ready;
  return [...document.fonts]
    .filter(f => f.status === 'loaded')
    .map(f => `${f.family}:${f.weight}`);
}

/**
 * 启动宣传片渲染引擎
 * @param {object} options
 * @param {string} [options.configUrl='./project.config.json']
 * @param {string} [options.timelineUrl='./audio/timeline.json']
 * @param {Record<string, Function>} [options.customScenes={}] 按 sceneType 或 act.key 注册自定义绘制函数
 */
export async function bootStudioEngine({
  configUrl = './project.config.json',
  timelineUrl = './audio/timeline.json',
  customScenes = {}
} = {}) {
  const [cfgResp, tlResp] = await Promise.all([
    fetch(configUrl),
    fetch(timelineUrl)
  ]);
  if (!cfgResp.ok) throw new Error(`无法加载项目配置 ${configUrl}: HTTP ${cfgResp.status}`);
  if (!tlResp.ok) throw new Error(`无法加载时间轴 ${timelineUrl}: HTTP ${tlResp.status}`);

  const config = await cfgResp.json();
  const timeline = await tlResp.json();

  const layout = getLayoutPreset(config.aspect || timeline.aspect || '16:9');
  const theme = getThemePreset(config.theme || 'obsidian-gold');
  document.body.dataset.aspect = layout.aspect;

  const loadedFonts = await preloadStudioFonts();

  // 初始化双层 4K WebGL2 画布尺寸
  const bgCanvas = document.getElementById('gl-bg');
  const grainCanvas = document.getElementById('gl-grain');
  bgCanvas.width = layout.outputWidth;
  bgCanvas.height = layout.outputHeight;
  grainCanvas.width = layout.outputWidth;
  grainCanvas.height = layout.outputHeight;

  // 顶部品牌条
  const brandPrimary = document.getElementById('brand-primary');
  const brandEngine = document.getElementById('brand-engine');
  if (brandPrimary && config.brand?.primary) brandPrimary.textContent = config.brand.primary;
  if (brandEngine && config.brand?.engine) brandEngine.textContent = config.brand.engine;

  const topLabelEl = document.getElementById('top-act-label');
  const topTcEl = document.getElementById('top-timecode');
  const topProgEl = document.getElementById('top-progress-bar');
  const cotRailEl = document.getElementById('cot-rail');
  const actsRootEl = document.getElementById('acts-root');
  const subBarEl = document.getElementById('subtitle-bar');
  const subTextEl = document.getElementById('subtitle-text');

  // 合并视觉元数据与时间轴：时间字段以 timeline.json 为准，视觉元数据优先取最新 project.config.json
  const cfgById = new Map((config.acts || []).map(a => [a.id, a]));
  const mergedActs = timeline.acts.map(tAct => {
    const cAct = cfgById.get(tAct.id) || {};
    return {
      ...tAct,
      ...cAct,
      id: tAct.id,
      actStart: tAct.actStart,
      speechStart: tAct.speechStart,
      speechEnd: tAct.speechEnd,
      end: tAct.end,
      duration: tAct.duration,
      text: tAct.text,
      subtitles: tAct.subtitles,
      sceneType: cAct.sceneType || tAct.sceneType || 'hero-manifold',
      sceneProps: cAct.sceneProps || {}
    };
  });
  timeline.acts = mergedActs;

  const accentByAct = {};
  let manifoldActId = null;
  for (const a of mergedActs) {
    if (a.accent) accentByAct[a.id] = a.accent;
    if (manifoldActId === null && (a.sceneType === 'hero-manifold' || a.webglManifold)) {
      manifoldActId = a.id;
    }
  }

  const glEngine = new CinemaWebGLEngine(bgCanvas, grainCanvas, {
    enable3D: config.webgl?.enable3D !== false,
    grainAmp: config.webgl?.grainAmp ?? 0.025,
    manifoldActId: manifoldActId ?? -1,
    accentByAct
  });

  const cotDom = buildCotTrack(cotRailEl, config.cot || {});
  const sceneRegistry = { ...BUILTIN_SCENES, ...customScenes };
  const layers = {};

  for (const act of mergedActs) {
    const isSplit = act.layout === 'split';
    const paneCls = isSplit ? 'right-pane' : 'full-pane';
    const canvasW = isSplit ? layout.rightCanvasW : layout.fullCanvasW;
    const canvasH = layout.sceneCanvasH;
    const useGlass = isSplit && act.glassPlane !== false;
    const bevelClass = act.bevelClass || 'gold-bevel';
    const accentColor = act.accent || theme.gold;

    const layerEl = document.createElement('div');
    layerEl.className = 'act-layer';
    layerEl.id = `act-${act.id}`;
    const microText = escapeHtml(act.micro || `ACT ${String(act.id).padStart(2, '0')} · ${(act.key || '').toUpperCase()}`);
    const headlineText = escapeHtml(act.headline || act.label);
    const subheadText = act.subhead ? escapeHtml(act.subhead) : '';
    const safeBevel = String(bevelClass).replace(/[^a-zA-Z0-9_-]/g, '');

    layerEl.innerHTML = `
      <div class="${paneCls}">
        <div class="act-head" style="--accent:${escapeHtml(accentColor)};${isSplit ? '' : ' text-align:center;'}">
          <div class="act-micro"${isSplit ? '' : ' style="justify-content:center;"'}>
            <span class="act-micro-line"></span>${microText}${isSplit ? '' : '<span class="act-micro-line"></span>'}
          </div>
          <div class="act-title-row"${isSplit ? '' : ' style="align-items:center;"'}>
            <h1 class="act-h1">${headlineText}</h1>
            ${subheadText ? `<div class="act-sub">${subheadText}</div>` : ''}
          </div>
        </div>
        ${useGlass
          ? `<div class="glass-plane ${safeBevel}" style="flex:1; padding:0; overflow:hidden;"><canvas id="a${act.id}-canvas" class="scene-canvas"></canvas></div>`
          : `<div style="flex:1; position:relative;"><canvas id="a${act.id}-canvas" class="scene-canvas"></canvas></div>`
        }
      </div>
    `;
    actsRootEl.appendChild(layerEl);

    const canvas = layerEl.querySelector(`#a${act.id}-canvas`);
    const ctx = setupHiDPI(canvas, canvasW, canvasH, layout.dpr);
    const drawFn = sceneRegistry[act.key] || sceneRegistry[act.sceneType];
    if (typeof drawFn !== 'function') {
      throw new Error(`Act ${act.id} 未找到注册的场景绘制器: key="${act.key}", sceneType="${act.sceneType}"`);
    }

    layers[act.id] = {
      el: layerEl,
      canvas,
      ctx,
      W: canvasW,
      H: canvasH,
      act,
      drawFn
    };
  }

  // 量测 CoT 实际宽度与滚动高度（不留盲区/防裁切）
  const prevCotDisp = cotRailEl.style.display;
  const prevCotVis = cotRailEl.style.visibility;
  cotRailEl.style.display = 'flex';
  cotRailEl.style.visibility = 'hidden';
  const cotWidth = cotRailEl.getBoundingClientRect().width;
  measureCotMetrics(cotDom);
  cotRailEl.style.display = prevCotDisp;
  cotRailEl.style.visibility = prevCotVis;

  // 量测 3D 流形锚点
  let glAnchors = null;
  if (manifoldActId && layers[manifoldActId]) {
    const r = measureRectHidden(layers[manifoldActId].el, layers[manifoldActId].canvas);
    if (r) {
      const mX = r.width * 0.12;
      const colW = (r.width - mX * 2 - 56) / 3;
      glAnchors = {
        manifold: {
          src: [
            [(r.left + mX + colW * 0.5) * layout.dpr, (r.top + 150) * layout.dpr],
            [(r.left + r.width * 0.5) * layout.dpr, (r.top + 150) * layout.dpr],
            [(r.left + r.width - mX - colW * 0.5) * layout.dpr, (r.top + 150) * layout.dpr]
          ],
          tgt: [
            [(r.left + r.width * 0.34) * layout.dpr, (r.top + r.height * 0.68) * layout.dpr],
            [(r.left + r.width * 0.50) * layout.dpr, (r.top + r.height * 0.68) * layout.dpr],
            [(r.left + r.width * 0.66) * layout.dpr, (r.top + r.height * 0.68) * layout.dpr]
          ],
          cloudCenter: [(r.left + r.width * 0.50) * layout.dpr, (r.top + r.height * 0.44) * layout.dpr]
        }
      };
    }
  }

  const timelineOpts = {
    transitionDir: config.transitionDir || {},
    cotRanges: config.cotRanges || null
  };

  function renderAt(tSec, frameIdx = null) {
    const fIdx = frameIdx === null ? Math.round(tSec * timeline.fps) : frameIdx;
    const st = computeTimelineState(tSec, timeline, timelineOpts);

    if (topLabelEl) topLabelEl.textContent = st.primaryAct.shortLabel;
    if (topTcEl) topTcEl.textContent = formatTimecode(st.t);
    if (topProgEl) topProgEl.style.width = `${(st.progress * 100).toFixed(2)}%`;

    const sm = st.splitMix;
    if (sm <= 0.004) {
      cotRailEl.style.display = 'none';
    } else {
      cotRailEl.style.display = 'flex';
      cotRailEl.style.opacity = sm.toFixed(4);
      cotRailEl.style.transform = `translate3d(${lerp(-28, 0, sm).toFixed(2)}px, 0, 0)`;
      cotRailEl.style.filter = sm < 0.96 ? `blur(${((1 - sm) * 5.0).toFixed(2)}px)` : 'none';
      updateCotTrack(cotDom, st);
    }

    for (const aSt of st.actStates) {
      const layer = layers[aSt.id];
      if (!layer) continue;
      const el = layer.el;
      if (!aSt.visible) {
        el.style.display = 'none';
        el.style.opacity = '0';
        continue;
      }
      el.style.display = 'block';
      el.style.opacity = (aSt.alpha * st.masterFadeIn).toFixed(4);
      el.style.transform = `translate3d(0, ${aSt.translateY.toFixed(2)}px, 0) scale(${aSt.scale.toFixed(5)})`;
      el.style.filter = aSt.blur > 0.08 ? `blur(${aSt.blur.toFixed(2)}px)` : 'none';

      layer.drawFn(layer.ctx, {
        W: layer.W,
        H: layer.H,
        p: aSt.p,
        t: st.t,
        actState: aSt,
        state: st,
        actConfig: layer.act,
        colors: theme,
        layout
      });
    }

    glEngine.render(st, fIdx, glAnchors);

    if (st.subAlpha > 0.01 && st.subText) {
      subBarEl.style.opacity = st.subAlpha.toFixed(3);
      subTextEl.textContent = st.subText;
    } else {
      subBarEl.style.opacity = '0';
    }
  }

  window.STUDIO_CONFIG = config;
  window.TIMELINE = timeline;
  window.renderAt = renderAt;
  window.getEngineDiagnostics = () => ({
    ready: true,
    aspect: layout.aspect,
    stageWidth: document.getElementById('stage').getBoundingClientRect().width,
    stageHeight: document.getElementById('stage').getBoundingClientRect().height,
    outputWidth: layout.outputWidth,
    outputHeight: layout.outputHeight,
    cotWidth,
    actCount: mergedActs.length,
    totalDuration: timeline.totalDuration,
    totalFrames: timeline.totalFrames,
    fps: timeline.fps,
    loadedFonts,
    webglRenderer: glEngine.getRendererString()
  });

  const params = new URLSearchParams(location.search);
  const initT = Number(params.get('t') || '0');
  renderAt(initT, Math.round(initT * timeline.fps));
  window.__ENGINE_READY__ = true;
}
