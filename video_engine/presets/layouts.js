/**
 * 4K 跨画幅精确几何预设：
 * - 16:9 横屏（3840×2160 @ DPR=2，逻辑视口 1920×1080，25%/75% 思维链分屏）
 * - 9:16 竖屏（2160×3840 @ DPR=2，逻辑视口 1080×1920，28%/72% 思维链分屏）
 */

export const LAYOUT_PRESETS = Object.freeze({
  '16:9': Object.freeze({
    aspect: '16:9',
    dpr: 2,
    stageW: 1920,
    stageH: 1080,
    outputWidth: 3840,
    outputHeight: 2160,
    cotWidth: 480,       // Exact 25.0% (960px @ 4K)
    rightWidth: 1440,    // Exact 75.0% (2880px @ 4K)
    paneTop: 68,
    paneHeight: 920,
    paneBottom: 988,
    fullCanvasW: 1808,
    rightCanvasW: 1368,
    sceneCanvasH: 790,
    subtitleSafeTop: 992,
    contactTileW: 960,
    contactTileH: 540
  }),
  '9:16': Object.freeze({
    aspect: '9:16',
    dpr: 2,
    stageW: 1080,
    stageH: 1920,
    outputWidth: 2160,
    outputHeight: 3840,
    cotWidth: 302,       // ~28.0% (604px @ 4K)
    rightWidth: 778,     // ~72.0% (1556px @ 4K)
    paneTop: 98,
    paneHeight: 1625,
    paneBottom: 1723,
    fullCanvasW: 984,
    rightCanvasW: 706,
    sceneCanvasH: 1440,
    subtitleSafeTop: 1728,
    contactTileW: 360,
    contactTileH: 640
  })
});

export function getLayoutPreset(aspect = '16:9') {
  const key = String(aspect || '16:9').trim();
  const preset = LAYOUT_PRESETS[key];
  if (!preset) {
    throw new Error(`不支持的画幅预设 "${aspect}"，仅支持: ${Object.keys(LAYOUT_PRESETS).join(', ')}`);
  }
  return preset;
}
