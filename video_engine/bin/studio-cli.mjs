#!/usr/bin/env node
/**
 * cinema-promo-studio 统一跨平台 CLI
 * 子命令：doctor | extract-pdf | init | tts | qa | render | install-skill
 */
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { runDoctor } from '../lib/doctor.mjs';
import { extractPdf } from '../lib/pdf-extract.mjs';
import { initPromoProject } from '../lib/init.mjs';
import { buildProjectAudio } from '../lib/tts.mjs';
import { runProjectQa } from '../lib/qa.mjs';
import { renderProject4K } from '../lib/render.mjs';
import { installSkill } from '../scripts/install-skill.mjs';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const pkg = JSON.parse(fs.readFileSync(path.resolve(__dirname, '../package.json'), 'utf8'));

const BOOLEAN_FLAGS = new Set([
  'help',
  'version',
  'skip-webgl',
  'skip-tts',
  'allow-sw-webgl',
  'json',
  'previews',
  'force',
  'no-bed',
  'keep-segs',
  'skip-audio-audit',
  'warn-text-only',
  'keep-temp',
  'copy'
]);

function parsePositiveIntOption(raw, name, { min = 1, max = Infinity } = {}) {
  if (raw === undefined || raw === null || raw === false) return null;
  const n = Number(raw);
  if (!Number.isInteger(n) || n < min || n > max) {
    throw new Error(`参数 --${name} 必须为 [${min}, ${max === Infinity ? '+∞' : max}] 范围内的整数，当前值: "${raw}"`);
  }
  return n;
}

export function parseArgs(argv) {
  const positionals = [];
  const flags = {};
  for (let i = 0; i < argv.length; i++) {
    const token = argv[i];
    if (token === '--') {
      positionals.push(...argv.slice(i + 1));
      break;
    }
    if (token.startsWith('--')) {
      const eq = token.indexOf('=');
      if (eq !== -1) {
        const key = token.slice(2, eq);
        const val = token.slice(eq + 1);
        if (BOOLEAN_FLAGS.has(key)) {
          flags[key] = !/^(false|0|no)$/i.test(val);
        } else {
          flags[key] = val;
        }
      } else {
        const key = token.slice(2);
        if (BOOLEAN_FLAGS.has(key)) {
          flags[key] = true;
        } else {
          const next = argv[i + 1];
          if (next !== undefined && !next.startsWith('--')) {
            flags[key] = next;
            i++;
          } else {
            flags[key] = true;
          }
        }
      }
    } else if (token === '-h') {
      flags.help = true;
    } else if (token === '-v') {
      flags.version = true;
    } else {
      positionals.push(token);
    }
  }
  return { positionals, flags };
}

function printHelp() {
  console.log(`
cinema-promo-studio v${pkg.version} — 跨平台确定性 4K 宣传片自动化工作流 (macOS + Windows)

用法:
  cinema-promo-studio <command> [args] [options]

核心子命令:
  doctor                          一键体检 OS/内存/推荐并发/Node/Chrome/FFmpeg/字体/WebGL2/TTS
    --skip-webgl                  跳过 WebGL2 烟雾测试
    --skip-tts                    跳过 Edge TTS 联网测试
    --proxy <url>                 指定 TTS 测试代理
    --allow-sw-webgl              允许软件 WebGL 降级
    --json                        输出结构化 JSON

  extract-pdf <pdfPath>           安全抽取大体积 PDF 每页纯文本与可选轻量预览图到临时目录
    --out <dir>                   指定输出目录（默认写入系统临时目录）
    --pages <spec>                页码范围，如 "1-10,15"（默认 all）
    --previews                    同步渲染轻量 JPEG 预览图
    --max-preview-pages <n>       预览图页数上限（默认 20）

  init <projectDir>               一键脚手架新建宣传片工程
    --title <name>                宣传片标题
    --aspect <16:9|9:16>          画幅（默认 16:9）
    --voice <voiceName>           默认音色（默认 zh-CN-YunyangNeural）
    --brand <name>                顶部品牌主标题
    --engine <name>               顶部引擎标识
    --force                       允许写入非空目录

  tts <projectDir>                合成 48kHz 立体声配音 + 可选深空铺底 + 声学对齐 timeline.json
    --voice <voiceName>           覆盖音色
    --proxy <url>                 指定代理（也可通过 HTTPS_PROXY / STUDIO_TTS_PROXY）
    --no-bed                      禁用背景深空铺底
    --force                       强制重录全部片段
    --keep-segs                   保留临时分段 WAV

  qa <projectDir>                 自动化质量门禁（红线/几何/字幕/Canvas全文本审计/停顿偏差/12帧接触表）
    --out <dir>                   指定 QA 报告与接触表输出目录（默认 <projectDir>/.qa）
    --skip-audio-audit            跳过声学停顿偏差校验
    --warn-text-only              文本包围盒告警不中断退出
    --allow-sw-webgl              无 GPU 时降级软件 WebGL

  render <projectDir>             低内存分段 4K 24fps CFR 渲染 + BT.709 色彩 + 无损直拼 + 全项硬断言
    --out <mp4Path>               指定输出 MP4 路径
    --workers <n>                 覆盖默认并发度（默认按内存自动推荐）
    --chunk-frames <n>            每段帧数（默认按内存自动推荐）
    --crf <n>                     H.264 CRF 质量（默认 19）
    --max-frames <n>              仅渲染前 N 帧（用于短时长端到端冒烟实测）
    --allow-sw-webgl              无 GPU 时降级软件 WebGL

  install-skill [target]          安装 SKILL.md 到 Agent 技能目录（all|antigravity|claude|codex|cursor）
    --copy                        使用复制模式替代软链接
`);
}

async function main() {
  const { positionals, flags } = parseArgs(process.argv.slice(2));
  const cmd = positionals[0];

  if (flags.version) {
    console.log(pkg.version);
    return;
  }
  if (!cmd || cmd === 'help' || flags.help) {
    printHelp();
    return;
  }

  switch (cmd) {
    case 'doctor': {
      const res = await runDoctor({
        skipWebgl: Boolean(flags['skip-webgl']),
        skipTts: Boolean(flags['skip-tts']),
        chromePath: typeof flags.chrome === 'string' ? flags.chrome : null,
        proxy: typeof flags.proxy === 'string' ? flags.proxy : null,
        allowSoftwareWebGL: Boolean(flags['allow-sw-webgl']),
        json: Boolean(flags.json)
      });
      if (!res.passed) process.exitCode = 1;
      break;
    }

    case 'extract-pdf': {
      const pdfPath = positionals[1];
      if (!pdfPath) throw new Error('请指定 PDF 文件路径：cinema-promo-studio extract-pdf <pdfPath>');
      const manifest = await extractPdf(pdfPath, {
        outDir: typeof flags.out === 'string' ? flags.out : null,
        pages: typeof flags.pages === 'string' ? flags.pages : 'all',
        renderPreviews: Boolean(flags.previews),
        maxPreviewPages: parsePositiveIntOption(flags['max-preview-pages'], 'max-preview-pages', { min: 1, max: 500 }) ?? 20,
        chromePath: typeof flags.chrome === 'string' ? flags.chrome : null
      });
      console.log(JSON.stringify({
        outDir: manifest.outDir,
        totalPages: manifest.totalPages,
        extractedPages: manifest.extractedPages,
        summaryFile: manifest.summaryFile,
        manifestFile: path.join(manifest.outDir, 'manifest.json')
      }, null, 2));
      break;
    }

    case 'init': {
      const targetDir = positionals[1];
      if (!targetDir) throw new Error('请指定工程目录：cinema-promo-studio init <projectDir>');
      initPromoProject(targetDir, {
        title: typeof flags.title === 'string' ? flags.title : undefined,
        aspect: typeof flags.aspect === 'string' ? flags.aspect : '16:9',
        voice: typeof flags.voice === 'string' ? flags.voice : undefined,
        brandPrimary: typeof flags.brand === 'string' ? flags.brand : undefined,
        brandEngine: typeof flags.engine === 'string' ? flags.engine : undefined,
        force: Boolean(flags.force)
      });
      break;
    }

    case 'tts': {
      const projectDir = positionals[1] || '.';
      await buildProjectAudio(projectDir, {
        voiceOverride: typeof flags.voice === 'string' ? flags.voice : null,
        proxy: typeof flags.proxy === 'string' ? flags.proxy : null,
        noBed: Boolean(flags['no-bed']),
        force: Boolean(flags.force),
        keepSegs: Boolean(flags['keep-segs'])
      });
      break;
    }

    case 'qa': {
      const projectDir = positionals[1] || '.';
      await runProjectQa(projectDir, {
        outDir: typeof flags.out === 'string' ? flags.out : null,
        chromePath: typeof flags.chrome === 'string' ? flags.chrome : null,
        allowSoftwareWebGL: Boolean(flags['allow-sw-webgl']),
        skipAudioAudit: Boolean(flags['skip-audio-audit']),
        warnTextOnly: Boolean(flags['warn-text-only'])
      });
      break;
    }

    case 'render': {
      const projectDir = positionals[1] || '.';
      await renderProject4K(projectDir, {
        outFile: typeof flags.out === 'string' ? flags.out : null,
        workers: parsePositiveIntOption(flags.workers, 'workers', { min: 1, max: 16 }),
        chunkFrames: parsePositiveIntOption(flags['chunk-frames'], 'chunk-frames', { min: 24, max: 6000 }),
        crf: parsePositiveIntOption(flags.crf, 'crf', { min: 0, max: 51 }) ?? 19,
        maxFrames: parsePositiveIntOption(flags['max-frames'], 'max-frames', { min: 12 }),
        chromePath: typeof flags.chrome === 'string' ? flags.chrome : null,
        allowSoftwareWebGL: Boolean(flags['allow-sw-webgl']),
        keepTemp: Boolean(flags['keep-temp'])
      });
      break;
    }

    case 'install-skill': {
      const target = positionals[1] || 'antigravity';
      installSkill({ target, copy: Boolean(flags.copy) });
      break;
    }

    default:
      throw new Error(`未知子命令 "${cmd}"，请运行 cinema-promo-studio --help 查看用法。`);
  }
}

function isMainEntry() {
  if (!process.argv[1]) return false;
  try {
    return fs.realpathSync(process.argv[1]) === fs.realpathSync(fileURLToPath(import.meta.url));
  } catch {
    return path.resolve(process.argv[1]) === fileURLToPath(import.meta.url);
  }
}

if (isMainEntry()) {
  main().catch(err => {
    console.error(`\n[ERROR] ${err?.message || err}`);
    process.exit(1);
  });
}
