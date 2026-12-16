/**
 * 自动化质量门禁（QA Gate）：
 * 1. 静态红线词审查
 * 2. 零 console.error / pageerror + WebGL2 就绪校验
 * 3. 画幅与分屏几何（16:9 25%/75% 或 9:16 28%/72%）、CoT 卡片防裁切
 * 4. 全幕玻璃框精确贴合与底边防溢出、全量字幕安全区校验
 * 5. Canvas fillText 全文本包围盒审计（防越界 / 防重叠 / 防单字孤行）
 * 6. 声学停顿偏差校验（FFmpeg silencedetect vs timeline.json）
 * 7. 采集 12 帧 4K 静帧并合成两张 3x2 接触表拼图（视觉审片）
 */
import fs from 'node:fs';
import path from 'node:path';
import { execFileSync } from 'node:child_process';
import { createRequire } from 'node:module';
import {
  createTempWorkspace,
  getChromiumLaunchArgs,
  resolveChromeExecutable,
  resolveFfmpeg,
  resolveFfprobe
} from './platform.mjs';
import { detectAllPauses } from './ffmpeg.mjs';
import { startStudioServer } from './server.mjs';
import { auditTextDraws, getCanvasAuditInitScript } from './qa-text-audit.mjs';
import { getLayoutPreset } from '../presets/layouts.js';

const require = createRequire(import.meta.url);

function pick12ShotTimestamps(timeline) {
  const acts = timeline.acts || [];
  if (acts.length === 0) return [];
  const shots = [];
  if (acts.length >= 12) {
    for (let i = 0; i < 12; i++) {
      const a = acts[i];
      shots.push({
        name: `${String(a.id).padStart(2, '0')}_${a.key || 'act'}`,
        t: Number((a.actStart + a.duration * 0.78).toFixed(3))
      });
    }
    return shots;
  }

  // 当幕数少于 12 幕时，均匀分配每幕多相位（如进场/高潮/收束），始终凑足精确 12 帧接触表
  const perAct = Math.floor(12 / acts.length);
  let extra = 12 - perAct * acts.length;
  for (const a of acts) {
    const count = perAct + (extra > 0 ? 1 : 0);
    if (extra > 0) extra--;
    for (let k = 0; k < count; k++) {
      const frac = count === 1 ? 0.78 : (0.24 + (k / (count - 1)) * 0.62);
      const suffix = count === 1 ? '' : String.fromCharCode(97 + k);
      shots.push({
        name: `${String(a.id).padStart(2, '0')}${suffix}_${a.key || 'act'}`,
        t: Number((a.actStart + a.duration * frac).toFixed(3))
      });
    }
  }
  return shots.slice(0, 12);
}

export async function runProjectQa(projectDir, {
  outDir = null,
  chromePath = null,
  allowSoftwareWebGL = false,
  skipAudioAudit = false,
  warnTextOnly = false,
  pauseToleranceSec = 0.18
} = {}) {
  const absProject = path.resolve(projectDir);
  const configPath = path.join(absProject, 'project.config.json');
  const timelinePath = path.join(absProject, 'audio', 'timeline.json');
  if (!fs.existsSync(configPath)) throw new Error(`缺少项目配置: ${configPath}`);
  if (!fs.existsSync(timelinePath)) throw new Error(`缺少时间轴文件: ${timelinePath}（请先执行 tts 命令）`);

  const config = JSON.parse(fs.readFileSync(configPath, 'utf8'));
  const timeline = JSON.parse(fs.readFileSync(timelinePath, 'utf8'));
  const layout = getLayoutPreset(config.aspect || timeline.aspect || '16:9');

  const ffmpeg = resolveFfmpeg();
  const ffprobe = resolveFfprobe();
  const chrome = resolveChromeExecutable(chromePath);
  if (!ffmpeg.path || !ffprobe.path) throw new Error('未找到 FFmpeg / FFprobe，请先运行 studio doctor');
  if (!chrome.path) throw new Error('未找到 Chrome / Chromium，请先运行 studio doctor');

  const qaDir = outDir ? path.resolve(outDir) : path.join(absProject, '.qa');
  fs.mkdirSync(qaDir, { recursive: true });

  // 1. 静态红线词审查
  const forbidden = config.redlines?.forbiddenTerms || [];
  if (forbidden.length > 0) {
    const checkTargets = ['project.config.json', 'index.html', 'scenes.js']
      .map(f => path.join(absProject, f))
      .filter(p => fs.existsSync(p));
    for (const file of checkTargets) {
      const txt = fs.readFileSync(file, 'utf8');
      // 在 project.config.json 中跳过 redlines 自身声明
      const body = file.endsWith('project.config.json')
        ? JSON.stringify({ ...config, redlines: undefined })
        : txt;
      for (const bad of forbidden) {
        if (bad && body.includes(bad)) {
          throw new Error(`静态红线违例：在 ${path.basename(file)} 中检测到禁用词 "${bad}"`);
        }
      }
    }
    console.log(`[QA] 静态红线检查通过 (${forbidden.length} 项禁用词)`);
  }

  // 2. 声学停顿偏差校验（若存在 narration-voice.wav）
  let audioPauseAudit = { skipped: true, maxDriftSec: null, checkedSwitches: 0 };
  const voiceWav = path.join(absProject, timeline.voiceOnlyWav || 'audio/narration-voice.wav');
  if (!skipAudioAudit && fs.existsSync(voiceWav)) {
    const pauses = detectAllPauses(ffmpeg.path, voiceWav, { noiseDb: -38, minDurSec: 0.045 });
    let maxDrift = 0;
    let checked = 0;
    const drifts = [];
    for (const act of timeline.acts) {
      const subs = act.subtitles || [];
      for (let i = 0; i < subs.length - 1; i++) {
        checked++;
        const sw = subs[i].end;
        if (pauses.length > 0) {
          const nearest = pauses.reduce((best, p) => (Math.abs(p.mid - sw) < Math.abs(best.mid - sw) ? p : best), pauses[0]);
          const err = Math.abs(nearest.mid - sw);
          if (err > maxDrift) maxDrift = err;
          drifts.push({ actId: act.id, switchIdx: i, switchSec: sw, nearestPauseMid: nearest.mid, driftSec: Number(err.toFixed(3)) });
          if (err > pauseToleranceSec) {
            throw new Error(`声学停顿偏差超限：Act ${act.id} 字幕切换 ${i}->${i + 1} (${sw}s) 偏离最近停顿 ${err.toFixed(3)}s > ${pauseToleranceSec}s`);
          }
        }
      }
    }
    audioPauseAudit = {
      skipped: false,
      detectedPauses: pauses.length,
      checkedSwitches: checked,
      maxDriftSec: Number(maxDrift.toFixed(3)),
      drifts
    };
    console.log(`[QA] 声学停顿对齐校验通过 (checked=${checked}, maxDrift=${maxDrift.toFixed(3)}s <= ${pauseToleranceSec}s)`);
  }

  // 3. 启动本地静态服务 + Playwright 无头 GPU 浏览器
  const srv = await startStudioServer(absProject);
  const profileWs = createTempWorkspace('qa_profile');
  const { chromium } = require('playwright-core');

  const launchOnce = async useSw => chromium.launchPersistentContext(profileWs.dir, {
    executablePath: chrome.path,
    headless: true,
    viewport: { width: layout.stageW, height: layout.stageH },
    deviceScaleFactor: layout.dpr,
    args: getChromiumLaunchArgs({ allowSoftwareWebGL: useSw })
  });

  let context = await launchOnce(allowSoftwareWebGL);
  const errors = [];

  try {
    const page = context.pages()[0] || await context.newPage();
    await page.addInitScript(getCanvasAuditInitScript());
    page.on('pageerror', e => errors.push(`PAGEERROR: ${e.message}`));
    page.on('console', msg => {
      if (msg.type() === 'error') errors.push(`CONSOLE_ERROR: ${msg.text()}`);
    });

    await page.goto(srv.indexUrl, { waitUntil: 'networkidle' });
    await page.waitForFunction(() => window.__ENGINE_READY__ === true || window.__ENGINE_ERROR__, { timeout: 25000 });

    const bootErr = await page.evaluate(() => window.__ENGINE_ERROR__ || null);
    if (bootErr) {
      const swHint = (!allowSoftwareWebGL && /webgl2/i.test(bootErr))
        ? '\n  提示：若当前环境无硬件 GPU，可追加 --allow-sw-webgl 降级至软件 WebGL 运行 QA。'
        : '';
      throw new Error(`引擎启动报错: ${bootErr}${swHint}`);
    }
    if (errors.length) throw new Error(`浏览器运行报错:\n${errors.join('\n')}`);

    const diag = await page.evaluate(() => window.getEngineDiagnostics());
    console.log(`[QA] 引擎诊断: ${diag.outputWidth}x${diag.outputHeight} (${diag.aspect}) | CoT=${diag.cotWidth}px | WebGL=${diag.webglRenderer}`);

    if (Math.abs(diag.stageWidth - layout.stageW) > 1 || Math.abs(diag.stageHeight - layout.stageH) > 1) {
      throw new Error(`舞台逻辑尺寸异常: ${diag.stageWidth}x${diag.stageHeight} (预期 ${layout.stageW}x${layout.stageH})`);
    }
    if (Math.abs(diag.cotWidth - layout.cotWidth) > 1.5) {
      throw new Error(`分屏 CoT 宽度异常: ${diag.cotWidth}px (预期 ${layout.cotWidth}px)`);
    }

    const cdp = await page.context().newCDPSession(page);
    await cdp.send('Emulation.setDeviceMetricsOverride', {
      width: layout.stageW,
      height: layout.stageH,
      deviceScaleFactor: layout.dpr,
      mobile: false
    });

    // 4. 分屏 CoT 防裁切几何审查（定位最后一幕分屏 90% 时刻）
    const splitActs = timeline.acts.filter(a => a.layout === 'split');
    let cotAudit = null;
    if (splitActs.length > 0) {
      const lastSplit = splitActs[splitActs.length - 1];
      const peakT = lastSplit.actStart + lastSplit.duration * 0.90;
      cotAudit = await page.evaluate(tSec => {
        window.renderAt(tSec, Math.round(tSec * window.TIMELINE.fps));
        const body = document.getElementById('cot-body')?.getBoundingClientRect();
        const rec = document.getElementById('cot-card-rec')?.getBoundingClientRect();
        const meas = document.getElementById('cot-card-meas')?.getBoundingClientRect();
        const rail = document.getElementById('cot-rail')?.getBoundingClientRect();
        const sub = document.getElementById('subtitle-bar')?.getBoundingClientRect();
        return {
          bodyTop: body?.top ?? 0, bodyBottom: body?.bottom ?? 0,
          recTop: rec?.top ?? null, recBottom: rec?.bottom ?? null,
          measTop: meas?.top ?? null, measBottom: meas?.bottom ?? null,
          railBottom: rail?.bottom ?? 0, subTop: sub?.top ?? 9999
        };
      }, peakT);
      if (cotAudit.measBottom !== null && cotAudit.measBottom > cotAudit.bodyBottom + 2) {
        throw new Error(`CoT 实测卡底边被裁切: measBottom=${cotAudit.measBottom} > bodyBottom=${cotAudit.bodyBottom}`);
      }
      if (cotAudit.recTop !== null && cotAudit.recTop < cotAudit.bodyTop - 2) {
        throw new Error(`CoT 推荐卡顶边滚出视野: recTop=${cotAudit.recTop} < bodyTop=${cotAudit.bodyTop}`);
      }
      if (cotAudit.railBottom > cotAudit.subTop + 2) {
        throw new Error(`CoT 侧轨侵入字幕区: railBottom=${cotAudit.railBottom} > subTop=${cotAudit.subTop}`);
      }
    }

    // 5. 全幕玻璃框与画布边界几何审查
    for (const act of timeline.acts) {
      const mid = (act.actStart + act.end) / 2;
      const g = await page.evaluate(({ id, tSec }) => {
        window.renderAt(tSec, Math.round(tSec * window.TIMELINE.fps));
        const layer = document.getElementById(`act-${id}`);
        const pane = layer.querySelector('.full-pane, .right-pane').getBoundingClientRect();
        const canvas = layer.querySelector('canvas');
        const cr = canvas.getBoundingClientRect();
        const wr = canvas.parentElement.getBoundingClientRect();
        const isGlass = canvas.parentElement.classList.contains('glass-plane');
        return {
          id, paneBottom: pane.bottom, canvasTop: cr.top, canvasBottom: cr.bottom,
          canvasW: cr.width, canvasH: cr.height, wrapW: wr.width, wrapH: wr.height, isGlass
        };
      }, { id: act.id, tSec: mid });

      if (g.canvasBottom > g.paneBottom + 1.5) {
        throw new Error(`Act ${g.id} 画布超出舞台底边: ${g.canvasBottom} > ${g.paneBottom}`);
      }
      if (g.isGlass) {
        const deadH = g.wrapH - 2 - g.canvasH;
        const clipW = g.canvasW - (g.wrapW - 2);
        if (Math.abs(deadH) > 2.5 || clipW > 1) {
          throw new Error(`Act ${g.id} 玻璃框未精确贴合画布: deadH=${deadH.toFixed(1)}, clipW=${clipW.toFixed(1)}`);
        }
      }
    }

    // 6. 全量字幕安全区校验
    let totalSubs = 0;
    for (const act of timeline.acts) {
      for (const s of act.subtitles || []) {
        totalSubs++;
        const mid = (s.start + s.end) / 2;
        const stTop = await page.evaluate(tSec => {
          window.renderAt(tSec, Math.round(tSec * window.TIMELINE.fps));
          return document.getElementById('subtitle-text').getBoundingClientRect().top;
        }, mid);
        if (stTop < layout.subtitleSafeTop) {
          throw new Error(`字幕侵入舞台安全区 (Act ${act.id}): top=${stTop} < ${layout.subtitleSafeTop} ("${s.text}")`);
        }
      }
    }
    console.log(`[QA] 全幕玻璃框几何与 ${totalSubs} 条字幕安全区校验通过`);

    // 7. 采集 12 帧 4K PNG + 逐帧执行 Canvas fillText 全文本包围盒审计
    const shots = pick12ShotTimestamps(timeline);
    const shotFiles = [];
    const textAuditViolations = [];
    let totalTextDrawsAudited = 0;

    for (let i = 0; i < shots.length; i++) {
      const s = shots[i];
      const draws = await page.evaluate(({ tSec, fIdx }) => {
        window.__QA_TEXT_DRAWS__ = [];
        window.__QA_TEXT_AUDIT_ACTIVE__ = true;
        window.renderAt(tSec, fIdx);
        window.__QA_TEXT_AUDIT_ACTIVE__ = false;
        return window.__QA_TEXT_DRAWS__;
      }, { tSec: s.t, fIdx: Math.round(s.t * timeline.fps) });

      const audit = auditTextDraws(draws);
      totalTextDrawsAudited += audit.totalDraws;
      if (!audit.ok) {
        textAuditViolations.push({
          shot: s.name,
          t: s.t,
          overflows: audit.overflows,
          overlaps: audit.overlaps,
          orphans: audit.orphans
        });
      }

      const cap = await cdp.send('Page.captureScreenshot', {
        format: 'png',
        fromSurface: true,
        captureBeyondViewport: false,
        optimizeForSpeed: true
      });
      const buf = Buffer.from(cap.data, 'base64');
      const outPath = path.join(qaDir, `still_${String(i + 1).padStart(2, '0')}_${s.name}.png`);
      fs.writeFileSync(outPath, buf);
      shotFiles.push(outPath);
    }

    // 校验 4K 静帧真实分辨率
    const probeRes = execFileSync(ffprobe.path, [
      '-v', 'error', '-select_streams', 'v:0',
      '-show_entries', 'stream=width,height', '-of', 'csv=p=0', shotFiles[0]
    ], { encoding: 'utf8' }).trim();
    const expectedRes = `${layout.outputWidth},${layout.outputHeight}`;
    if (probeRes !== expectedRes) {
      throw new Error(`4K 静帧分辨率不符: 实测 ${probeRes} vs 预期 ${expectedRes}`);
    }

    // 合成两张 3x2 接触表拼图供视觉审片
    const sheets = [];
    const buildSheet = (files, outName) => {
      if (files.length !== 6) return;
      const outSheet = path.join(qaDir, outName);
      const args = ['-hide_banner', '-loglevel', 'error', '-y'];
      for (const f of files) args.push('-i', f);
      const tw = layout.contactTileW;
      const th = layout.contactTileH;
      args.push(
        '-filter_complex',
        `[0:v]scale=${tw}:${th}[v0];[1:v]scale=${tw}:${th}[v1];[2:v]scale=${tw}:${th}[v2];[3:v]scale=${tw}:${th}[v3];[4:v]scale=${tw}:${th}[v4];[5:v]scale=${tw}:${th}[v5];[v0][v1][v2]hstack=inputs=3[top];[v3][v4][v5]hstack=inputs=3[bot];[top][bot]vstack=inputs=2[out]`,
        '-map', '[out]', '-q:v', '2', outSheet
      );
      execFileSync(ffmpeg.path, args);
      sheets.push(outSheet);
    };
    if (shotFiles.length >= 6) buildSheet(shotFiles.slice(0, 6), 'qa-sheet-part1.jpg');
    if (shotFiles.length >= 12) buildSheet(shotFiles.slice(6, 12), 'qa-sheet-part2.jpg');

    if (errors.length) {
      throw new Error(`截图期间发生运行时错误:\n${errors.join('\n')}`);
    }

    const report = {
      passed: textAuditViolations.length === 0 || warnTextOnly,
      projectDir: absProject,
      aspect: layout.aspect,
      resolution: expectedRes,
      diagnostics: diag,
      cotAudit,
      totalSubtitlesChecked: totalSubs,
      audioPauseAudit,
      canvasTextAudit: {
        shotsAudited: shots.length,
        totalTextDrawsAudited,
        violationFrames: textAuditViolations.length,
        violations: textAuditViolations
      },
      stills: shotFiles,
      contactSheets: sheets
    };
    const reportPath = path.join(qaDir, 'qa-report.json');
    fs.writeFileSync(reportPath, JSON.stringify(report, null, 2), 'utf8');

    if (textAuditViolations.length > 0) {
      const msg = `Canvas fillText 文本包围盒审计发现 ${textAuditViolations.length} 帧存在越界/重叠/单字孤行问题，详见: ${reportPath}`;
      if (!warnTextOnly) {
        throw new Error(msg);
      }
      console.warn(`[QA][WARN] ${msg}`);
    } else {
      console.log(`[QA] Canvas fillText 全文本包围盒审计通过 (${totalTextDrawsAudited} 次文本绘制，零越界/零重叠/零单字孤行)`);
    }

    console.log(`[QA] 12 帧 4K 接触表已输出: ${sheets.join(' | ')}`);
    return report;
  } finally {
    try { await context.close(); } catch {}
    try { await srv.close(); } catch {}
    profileWs.cleanup();
  }
}
