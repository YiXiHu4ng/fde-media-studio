/**
 * 瑞士光学精度 + Apple Keynote + Nature Journal 主题色板预设
 * 严禁高饱和赛博朋克霓虹色。
 */

export const THEME_PRESETS = Object.freeze({
  'obsidian-gold': Object.freeze({
    name: 'obsidian-gold',
    bgDeep: '#07090D',
    bgMid: '#10141D',
    ivory: '#EEF2F7',
    titanium: '#D2D8E2',
    platinum: '#8A93A2',
    muted: '#636E82',
    gold: '#DEC086',
    goldBright: '#F3DFB4',
    data: '#7BB4D4',
    algo: '#D19266',
    know: '#9A9CE6',
    uncertain: '#636E82',
    reject: '#A85555',
    ok: '#78B79E',
    accentRgb: Object.freeze({
      gold: [0.87, 0.75, 0.53],
      data: [0.48, 0.71, 0.83],
      algo: [0.82, 0.57, 0.40],
      know: [0.60, 0.61, 0.90],
      titanium: [0.76, 0.81, 0.88],
      ok: [0.47, 0.72, 0.62]
    })
  }),
  'ai4s-cobalt': Object.freeze({
    name: 'ai4s-cobalt',
    bgDeep: '#070A10',
    bgMid: '#0F1522',
    ivory: '#EEF2F7',
    titanium: '#D0D9E6',
    platinum: '#8B97AA',
    muted: '#606D82',
    gold: '#DFC38C',
    goldBright: '#F5E4BE',
    data: '#72B0D9',
    algo: '#CF936B',
    know: '#9B9EE8',
    uncertain: '#606D82',
    reject: '#AA5858',
    ok: '#74B8A0',
    accentRgb: Object.freeze({
      gold: [0.87, 0.76, 0.55],
      data: [0.45, 0.69, 0.85],
      algo: [0.81, 0.58, 0.42],
      know: [0.61, 0.62, 0.91],
      titanium: [0.78, 0.83, 0.90],
      ok: [0.45, 0.72, 0.63]
    })
  }),
  'cobalt-tech-light': Object.freeze({
    name: 'cobalt-tech-light',
    bgDeep: '#F5F8FF',
    bgMid: '#FFFFFF',
    ivory: '#0A2472',
    titanium: '#263248',
    platinum: '#5A667E',
    muted: '#7B879E',
    gold: '#1543E0',
    goldBright: '#0D3BC7',
    data: '#3764D5',
    algo: '#E56600',
    know: '#7146EC',
    uncertain: '#94A3B8',
    reject: '#E03A32',
    ok: '#0D7A6F',
    accentRgb: Object.freeze({
      gold: [0.08, 0.26, 0.88],
      data: [0.22, 0.39, 0.84],
      algo: [0.90, 0.40, 0.00],
      know: [0.44, 0.27, 0.93],
      titanium: [0.15, 0.20, 0.28],
      ok: [0.05, 0.48, 0.43]
    })
  }),
  'engineering-slate-light': Object.freeze({
    name: 'engineering-slate-light',
    bgDeep: '#F8FAFC',
    bgMid: '#FFFFFF',
    ivory: '#090D16',
    titanium: '#334155',
    platinum: '#64748B',
    muted: '#94A3B8',
    gold: '#2563EB',
    goldBright: '#1D4ED8',
    data: '#0284C7',
    algo: '#EA580C',
    know: '#4F46E5',
    uncertain: '#94A3B8',
    reject: '#DC2626',
    ok: '#059669',
    accentRgb: Object.freeze({
      gold: [0.15, 0.39, 0.92],
      data: [0.01, 0.52, 0.78],
      algo: [0.92, 0.35, 0.05],
      know: [0.31, 0.27, 0.90],
      titanium: [0.20, 0.25, 0.33],
      ok: [0.02, 0.59, 0.41]
    })
  })
});

export function getThemePreset(themeName = 'obsidian-gold') {
  return THEME_PRESETS[themeName] || THEME_PRESETS['obsidian-gold'];
}

export function hexToRgbNorm(hex) {
  const clean = String(hex || '').replace('#', '').trim();
  if (clean.length !== 6) return [0.87, 0.75, 0.53];
  const n = parseInt(clean, 16);
  return [((n >> 16) & 255) / 255, ((n >> 8) & 255) / 255, (n & 255) / 255];
}
