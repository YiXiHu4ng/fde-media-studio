/**
 * 可扩展 TTS 发音词典（多音字 / 英文缩写读音修正）
 * 核心铁律：仅作用于送往 TTS 语音引擎的文本，展示字幕与口播审核稿 100% 保留原字不变。
 */

export const DEFAULT_PRONUNCIATION_DICT = Object.freeze({
  '排重': '排崇',
  '重采样': '崇采样',
  'SOP': 'S-O-P',
  'AI4S': 'AI for Science',
  'MCP': 'M-C-P',
  'MES': 'M-E-S',
  'LIMS': 'L-I-M-S',
  'DOE': 'D-O-E',
  'BOM': 'B-O-M',
  'KPI': 'K-P-I',
  'ROI': 'R-O-I'
});

function escapeRegExp(str) {
  return str.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
}

function isAsciiWord(str) {
  return /^[A-Za-z0-9_]+$/.test(str);
}

/**
 * 根据默认词典 + 项目自定义词典生成送入 TTS 的修正文本。
 * 若自定义词典中某键值为 null 或 false，则禁用对应默认规则。
 */
export function applyPronunciationDict(displayText, customDict = {}, { useDefaults = true } = {}) {
  const merged = {};
  if (useDefaults) {
    Object.assign(merged, DEFAULT_PRONUNCIATION_DICT);
  }
  if (customDict && typeof customDict === 'object') {
    for (const [k, v] of Object.entries(customDict)) {
      if (v === null || v === false) {
        delete merged[k];
      } else if (typeof v === 'string') {
        merged[k] = v;
      }
    }
  }

  // 按键长降序匹配，避免短词抢占长词
  const keys = Object.keys(merged).sort((a, b) => b.length - a.length);
  let ttsText = String(displayText || '');
  const appliedRules = [];

  for (const key of keys) {
    if (!key) continue;
    const replacement = merged[key];
    const pattern = isAsciiWord(key)
      ? new RegExp(`(?<![A-Za-z0-9_])${escapeRegExp(key)}(?![A-Za-z0-9_])`, 'g')
      : new RegExp(escapeRegExp(key), 'g');

    if (pattern.test(ttsText)) {
      ttsText = ttsText.replace(pattern, replacement);
      appliedRules.push({ from: key, to: replacement });
    }
  }

  return { ttsText, appliedRules };
}

/**
 * 严格校验某幕的字幕分句拼接后与原稿口播文本 100% 逐字一致（忽略空白）。
 */
export function verifySubtitlesMatchNarration(text, subtitleLines) {
  const norm = s => String(s || '').replace(/\s+/g, '');
  const expected = norm(text);
  const actual = norm((subtitleLines || []).join(''));
  return {
    ok: expected === actual,
    expected,
    actual
  };
}
