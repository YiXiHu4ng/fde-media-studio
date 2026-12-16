/**
 * 一键脚手架：初始化新的 4K 宣传片工程（支持 16:9 横屏与 9:16 竖屏）
 */
import fs from 'node:fs';
import path from 'node:path';
import { getLayoutPreset } from '../presets/layouts.js';

function escapeHtml(str) {
  return String(str ?? '')
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&#39;');
}

export function initPromoProject(targetDir, {
  title = 'AI 研发与工艺优化平台宣传片',
  aspect = '16:9',
  voice = 'zh-CN-YunyangNeural',
  brandPrimary = '智能研发平台',
  brandEngine = 'AgenticBO',
  force = false
} = {}) {
  const layout = getLayoutPreset(aspect);
  const absDir = path.resolve(targetDir);
  if (fs.existsSync(absDir) && fs.readdirSync(absDir).length > 0 && !force) {
    throw new Error(`目标目录非空: ${absDir}（如需覆盖请追加 --force）`);
  }

  fs.mkdirSync(path.join(absDir, 'audio'), { recursive: true });
  fs.mkdirSync(path.join(absDir, 'output'), { recursive: true });

  const slug = path.basename(absDir).replace(/[^\w\u4e00-\u9fa5-]/g, '-');

  const config = {
    title,
    slug,
    aspect: layout.aspect,
    fps: 24,
    theme: 'obsidian-gold',
    voice,
    leadInSec: 0.7,
    ambientBed: {
      enabled: true,
      volumeDb: -22
    },
    brand: {
      primary: brandPrimary,
      engine: brandEngine
    },
    pronunciationDict: {
      '排重': '排崇',
      'SOP': 'S-O-P',
      'AI4S': 'AI for Science'
    },
    redlines: {
      forbiddenTerms: ['过程优化']
    },
    cot: {
      kicker: 'AGENTIC REASONING',
      title: '决策思维链',
      sub: '实测驱动 · 多目标寻优',
      footerIdle: '实时决策追踪',
      footerMid: '方案派发 · 待验证',
      footerDone: '实测回填 · 闭环更新',
      stages: [
        {
          id: '01', name: '数据分布诊断', tag: '潜势/盲区', accent: '#DEC086',
          lines: ['历史实测落图构建响应分布', '精准标定高潜力区与盲区']
        },
        {
          id: '02', name: '综合把关与辅证', tag: '实测为准', accent: '#9A9CE6',
          lines: ['数据表现与工艺红线拉通评估', '按需抽取文献与企业 SOP']
        }
      ],
      predictionCard: {
        badge: '模型推荐 · 预测值',
        tag: 'R01',
        title: '候选方案 OPT-231',
        rows: [
          ['推荐工艺', '705°C × 8h', ''],
          ['预测指标', '156.4 ± 1.6', 'gold-num']
        ]
      },
      measuredCard: {
        badge: '实测回填 · 已验证',
        tag: '✓ OK',
        title: 'OPT-231 实测结果',
        rows: [
          ['实测指标', '157.1', 'cyan-num'],
          ['方差收敛', '−44%', 'cyan-num']
        ]
      }
    },
    acts: [
      {
        id: 1,
        key: 'opening',
        label: '第一幕｜痛点破题与核心登场',
        shortLabel: '01 痛点破题',
        layout: 'full',
        sceneType: 'hero-manifold',
        accent: '#DEC086',
        micro: 'ACT 01 · PROCESS SPACE & CORE ENGINE',
        headline: '以真实数据为根基，让每一次实验更准更省',
        subhead: '高维参数空间 × 智能决策引擎 — 构建可追溯的研发闭环',
        text: '复杂研发的实验空间庞大、工况多变。我们的平台以真实数据为根基，结合智能寻优引擎，让每一次试车都更准、更省。',
        subtitleLines: [
          '复杂研发的实验空间庞大、工况多变。',
          '我们的平台以真实数据为根基，结合智能寻优引擎，',
          '让每一次试车都更准、更省。'
        ],
        padAfter: 0.85
      },
      {
        id: 2,
        key: 'distribution',
        label: '第二幕｜分布诊断：哪有潜力，哪不确定',
        shortLabel: '02 分布诊断',
        layout: 'split',
        sceneType: 'gp-distribution',
        bevelClass: 'gold-bevel',
        accent: '#DEC086',
        micro: 'ACT 02 · DISTRIBUTION & UNCERTAINTY',
        headline: '历史数据分布判断：哪有潜力，哪不确定',
        subhead: '展开预测响应曲线与 95% 置信带 · 一眼锁定潜力窗口与样本盲区',
        text: '历史实测落图后，系统自动完成数据排重与分布诊断，清晰标出高潜力区间与高不确定盲区。',
        subtitleLines: [
          '历史实测落图后，系统自动完成数据排重与分布诊断，',
          '清晰标出高潜力区间与高不确定盲区。'
        ],
        padAfter: 0.85,
        sceneProps: {
          sideCards: [
            { code: 'ZONE 01 · HIGH POTENTIAL', title: '高潜力收敛窗', color: '#DEC086', lines: ['694–722°C 均值显著抬升', '历史邻域实测密集支撑'] },
            { code: 'ZONE 02 · UNCERTAIN', title: '高方差样本盲区', color: '#7BB4D4', lines: ['> 748°C 区间置信带扩张', '优先评估补盲探索价值'] }
          ]
        }
      },
      {
        id: 3,
        key: 'review_docs',
        label: '第三幕｜综合把关与文档知识抽取',
        shortLabel: '03 综合把关',
        layout: 'split',
        sceneType: 'doc-review',
        glassPlane: false,
        accent: '#9A9CE6',
        micro: 'ACT 03 · INTEGRATED REVIEW & DOC KNOWLEDGE',
        headline: '综合把关：实测为准，文档知识按需辅助',
        subhead: '拉通数据表现与红线校验 · 必要时抽取文献、企业 SOP 与内部文档参考',
        text: '方案出炉前，平台同步校验数据表现与工艺红线，按需抽取企业 SOP 与内部文档知识，但一切以实测为准。',
        subtitleLines: [
          '方案出炉前，平台同步校验数据表现与工艺红线，',
          '按需抽取企业 SOP 与内部文档知识，但一切以实测为准。'
        ],
        padAfter: 0.85
      },
      {
        id: 4,
        key: 'funnel_finale',
        label: '第四幕｜正面筛选与架构闭环收尾',
        shortLabel: '04 筛选闭环',
        layout: 'full',
        sceneType: 'finale-matrix',
        accent: '#DEC086',
        micro: 'ACT 04 · CLOSED-LOOP ARCHITECTURE',
        headline: `${brandPrimary} × ${brandEngine} 闭环架构`,
        subhead: '真实数据托底 · 核心算法驱动 · 安全可控高效落地',
        text: '以真实数据筑基，依托安全可控的智能决策平台，让每一次研发优化，少试错、更稳落地。',
        subtitleLines: [
          '以真实数据筑基，依托安全可控的智能决策平台，',
          '让每一次研发优化，少试错、更稳落地。'
        ],
        padAfter: 1.80
      }
    ]
  };

  const indexHtml = `<!DOCTYPE html>
<html lang="zh-CN">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=${layout.stageW}, initial-scale=1.0" />
  <title>${escapeHtml(title)} · cinema-promo-studio</title>
  <link rel="stylesheet" href="/studio/engine/styles.css" />
</head>
<body data-aspect="${layout.aspect}">
  <div id="stage">
    <canvas id="gl-bg" class="gl-layer"></canvas>
    <div id="ui-root">
      <div class="top-telemetry">
        <div class="top-brand">
          <span class="top-brand-dot"></span>
          <span id="brand-primary">${escapeHtml(brandPrimary)}</span>
          <span class="top-brand-sep">×</span>
          <span class="top-brand-engine" id="brand-engine">${escapeHtml(brandEngine)}</span>
        </div>
        <div class="top-act-pill">
          <span class="top-act-label" id="top-act-label">01</span>
          <span id="top-timecode">00:00.0</span>
        </div>
      </div>
      <div class="top-progress-track">
        <div class="top-progress-bar" id="top-progress-bar"></div>
      </div>
      <aside id="cot-rail"></aside>
      <main id="acts-root"></main>
    </div>
    <div id="ui-over">
      <div id="subtitle-bar">
        <div id="subtitle-text"></div>
      </div>
    </div>
    <canvas id="gl-grain" class="gl-layer"></canvas>
  </div>
  <script type="module">
    import { bootStudioEngine } from '/studio/engine/studio-runtime.js';
    import { customScenes } from './scenes.js';
    bootStudioEngine({ customScenes }).catch(err => {
      console.error('Studio engine bootstrap failed:', err);
      window.__ENGINE_ERROR__ = String(err?.stack || err);
    });
  </script>
</body>
</html>
`;

  const scenesJs = `/**
 * 项目自定义幕渲染器（可选扩展）：
 * 可在此按 act.key 或自定义 sceneType 覆盖/扩充内置视觉积木。
 * 可用内置积木见 /studio/engine/primitives/index.js
 */
export const customScenes = {
  // 示例：自定义某一幕绘制逻辑
  // my_custom_act(ctx, { W, H, p, t, actConfig, colors }) { ... }
};
`;

  fs.writeFileSync(path.join(absDir, 'project.config.json'), JSON.stringify(config, null, 2), 'utf8');
  fs.writeFileSync(path.join(absDir, 'index.html'), indexHtml, 'utf8');
  fs.writeFileSync(path.join(absDir, 'scenes.js'), scenesJs, 'utf8');

  console.log(`[INIT] 已创建 4K ${layout.aspect} 宣传片工程: ${absDir}`);
  console.log('  下一步建议:');
  console.log(`    1. 编辑口播稿与幕配置: ${path.join(absDir, 'project.config.json')}`);
  console.log(`    2. 合成配音与时间轴  : cinema-promo-studio tts "${absDir}"`);
  console.log(`    3. 执行 QA 与接触表  : cinema-promo-studio qa "${absDir}"`);
  console.log(`    4. 渲染 4K 成品视频  : cinema-promo-studio render "${absDir}"`);
  return { dir: absDir, configPath: path.join(absDir, 'project.config.json') };
}
