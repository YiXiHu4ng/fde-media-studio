/**
 * 一键跨平台环境体检（doctor）：
 * - OS / 架构 / CPU / 总内存与推荐并发度（<20GB -> workers=1，>=32GB -> workers=2）
 * - Node.js 版本（>=20）
 * - Chrome / Chromium 探测（macOS /Applications/Google Chrome.app/...、Windows Chrome、Playwright Chromium）
 * - FFmpeg / FFprobe 版本与核心编解码器/滤镜校验
 * - 内置开源字体完整性与 WOFF2 魔数校验
 * - 真实 WebGL2 硬件加速烟雾测试（无 GPU 时优雅提示降级）
 * - Edge TTS 连通性探测（支持 --skip-tts 跳过网络）
 */
import fs from 'node:fs';
import path from 'node:path';
import { createRequire } from 'node:module';
import {
  ASSETS_FONTS_DIR,
  createTempWorkspace,
  getChromiumLaunchArgs,
  getProxyUrl,
  getSystemProfile,
  resolveChromeExecutable,
  resolveFfmpeg,
  resolveFfprobe
} from './platform.mjs';
import { getFfmpegInfo } from './ffmpeg.mjs';

const require = createRequire(import.meta.url);

function checkBundledFonts() {
  const required = [
    { file: 'NotoSansSC-VF.woff2', expectWoff2: true, minKB: 500 },
    { file: 'JetBrainsMono-VF.woff2', expectWoff2: true, minKB: 15 },
    { file: 'fonts.css', expectWoff2: false, minKB: 0.2 },
    { file: 'OFL-1.1.txt', expectWoff2: false, minKB: 1 }
  ];

  const items = [];
  let ok = true;
  for (const r of required) {
    const full = path.join(ASSETS_FONTS_DIR, r.file);
    if (!fs.existsSync(full)) {
      ok = false;
      items.push({ file: r.file, ok: false, error: 'missing' });
      continue;
    }
    const stat = fs.statSync(full);
    const sizeKB = Number((stat.size / 1024).toFixed(1));
    let headerOk = true;
    if (r.expectWoff2) {
      const fd = fs.openSync(full, 'r');
      const magic = Buffer.alloc(4);
      fs.readSync(fd, magic, 0, 4, 0);
      fs.closeSync(fd);
      headerOk = magic.toString('ascii') === 'wOF2';
    }
    const itemOk = sizeKB >= r.minKB && headerOk;
    if (!itemOk) ok = false;
    items.push({ file: r.file, ok: itemOk, sizeKB, headerOk });
  }
  return { ok, dir: ASSETS_FONTS_DIR, items };
}

async function runWebgl2Smoke(chromePath, allowSoftwareWebGL = false) {
  if (!chromePath) return { ok: false, error: '未检测到浏览器，跳过 WebGL2 测试' };
  const { chromium } = require('playwright-core');
  const ws = createTempWorkspace('doctor_webgl');

  const tryLaunch = async useSw => {
    const profileDir = path.join(ws.dir, useSw ? 'sw' : 'hw');
    fs.mkdirSync(profileDir, { recursive: true });
    let ctx = null;
    try {
      ctx = await chromium.launchPersistentContext(profileDir, {
        executablePath: chromePath,
        headless: true,
        viewport: { width: 320, height: 180 },
        args: getChromiumLaunchArgs({ allowSoftwareWebGL: useSw })
      });
      const page = ctx.pages()[0] || await ctx.newPage();
      const info = await page.evaluate(() => {
        const c = document.createElement('canvas');
        c.width = 64;
        c.height = 64;
        const gl = c.getContext('webgl2', { antialias: false });
        if (!gl) return { ok: false, renderer: null, version: null };
        const dbg = gl.getExtension('WEBGL_debug_renderer_info');
        const renderer = dbg ? gl.getParameter(dbg.UNMASKED_RENDERER_WEBGL) : gl.getParameter(gl.RENDERER);
        const version = gl.getParameter(gl.VERSION);
        return { ok: true, renderer, version };
      });
      return { ...info, softwareMode: useSw || /swiftshader|llvmpipe|software/i.test(info.renderer || '') };
    } catch (err) {
      return { ok: false, error: err.message, softwareMode: useSw };
    } finally {
      if (ctx) {
        try { await ctx.close(); } catch {}
      }
    }
  };

  try {
    const hw = await tryLaunch(allowSoftwareWebGL);
    if (hw.ok) return hw;
    // 硬件 GPU 不可用时自动验证软件降级通路并给出明确提示
    const sw = await tryLaunch(true);
    if (sw.ok) {
      return {
        ...sw,
        degradedFromHardware: true,
        hardwareError: hw.error || '硬件 WebGL2 上下文初始化失败',
        hint: '硬件 GPU WebGL2 不可用，已验证可通过 --allow-sw-webgl 优雅降级至 SwiftShader 软件渲染（速度较慢）'
      };
    }
    return hw;
  } finally {
    ws.cleanup();
  }
}

async function runTtsSmoke({ proxy = null, voice = 'zh-CN-YunyangNeural', retries = 3 } = {}) {
  const { MsEdgeTTS, OUTPUT_FORMAT } = require('msedge-tts');
  const { HttpsProxyAgent } = require('https-proxy-agent');
  const proxyUrl = getProxyUrl(proxy);
  let lastErr = null;
  for (let attempt = 1; attempt <= retries; attempt++) {
    let tts = null;
    try {
      const opts = proxyUrl ? { agent: new HttpsProxyAgent(proxyUrl) } : {};
      tts = new MsEdgeTTS(opts);
      await tts.setMetadata(voice, OUTPUT_FORMAT.AUDIO_24KHZ_96KBITRATE_MONO_MP3, {
        wordBoundaryEnabled: true
      });
      const { audioStream } = tts.toStream('测试');
      let bytes = 0;
      let timer = null;
      const timeoutP = new Promise((_, rej) => {
        timer = setTimeout(() => rej(new Error('TTS 连通性检测超时 (10s)')), 10000);
        timer.unref?.();
      });
      const readP = (async () => {
        for await (const chunk of audioStream) bytes += chunk.length;
      })();
      try {
        await Promise.race([readP, timeoutP]);
      } finally {
        if (timer) clearTimeout(timer);
      }
      tts.close();
      return { ok: bytes > 500, bytes, voice, proxy: proxyUrl || 'direct', attempts: attempt };
    } catch (err) {
      lastErr = err;
      try { tts?.close(); } catch {}
      if (attempt < retries) {
        await new Promise(r => setTimeout(r, 600 * attempt));
      }
    }
  }
  return {
    ok: false,
    voice,
    proxy: proxyUrl || 'direct',
    error: lastErr?.message || 'unknown error',
    hint: '若当前网络访问微软 Edge TTS 受限，请通过 HTTPS_PROXY 或 --proxy http://127.0.0.1:<port> 指定代理'
  };
}

export async function runDoctor({
  skipWebgl = false,
  skipTts = false,
  chromePath = null,
  proxy = null,
  allowSoftwareWebGL = false,
  json = false
} = {}) {
  const sys = getSystemProfile();
  const nodeMajor = Number(sys.nodeVersion.replace(/^v/, '').split('.')[0]);
  const nodeOk = nodeMajor >= 20;

  const chrome = resolveChromeExecutable(chromePath);
  const ffmpeg = resolveFfmpeg();
  const ffprobe = resolveFfprobe();

  let ffmpegInfo = null;
  let ffmpegOk = false;
  if (ffmpeg.path) {
    try {
      ffmpegInfo = getFfmpegInfo(ffmpeg.path);
      ffmpegOk = ffmpegInfo.hasLibx264 && ffmpegInfo.hasAac && ffmpegInfo.hasSilenceDetect && ffmpegInfo.hasLoudnorm;
    } catch (err) {
      ffmpegInfo = { error: err.message };
    }
  }

  const fonts = checkBundledFonts();
  const webgl = skipWebgl
    ? { skipped: true, ok: true }
    : await runWebgl2Smoke(chrome.path, allowSoftwareWebGL);
  const tts = skipTts
    ? { skipped: true, ok: true }
    : await runTtsSmoke({ proxy });

  const checks = {
    node: { ok: nodeOk, version: sys.nodeVersion, required: '>=20.0.0' },
    system: sys,
    browser: {
      ok: Boolean(chrome.path),
      path: chrome.path,
      source: chrome.source,
      hint: chrome.path ? null : '请安装 Google Chrome，或运行: npx playwright-core install chromium'
    },
    ffmpeg: {
      ok: ffmpegOk,
      path: ffmpeg.path,
      source: ffmpeg.source,
      info: ffmpegInfo
    },
    ffprobe: {
      ok: Boolean(ffprobe.path),
      path: ffprobe.path,
      source: ffprobe.source
    },
    fonts,
    webgl2: webgl,
    tts
  };

  const corePassed = checks.node.ok && checks.browser.ok && checks.ffmpeg.ok && checks.ffprobe.ok && checks.fonts.ok && checks.webgl2.ok;
  const result = { passed: corePassed, ttsOk: checks.tts.ok, checks };

  if (json) {
    console.log(JSON.stringify(result, null, 2));
    return result;
  }

  const mark = ok => (ok ? '[OK]  ' : '[FAIL]');
  const warn = ok => (ok ? '[OK]  ' : '[WARN]');
  console.log('=== cinema-promo-studio 跨平台环境体检 (doctor) ===');
  console.log(`${mark(true)} OS / 架构   : ${sys.platform} / ${sys.arch} (${sys.cpuCount} CPUs)`);
  console.log(`${mark(true)} 内存与并发  : ${sys.totalRamGB} GB 总内存 (${sys.freeRamGB} GB 空闲) -> 推荐 workers=${sys.recommendedWorkers}, chunkFrames=${sys.recommendedChunkFrames}`);
  console.log(`${mark(nodeOk)} Node.js     : ${sys.nodeVersion} (要求 >=20.0.0)`);
  console.log(`${mark(checks.browser.ok)} Chrome 引擎 : ${chrome.path || '未检测到'} (${chrome.source})`);
  if (checks.browser.hint) console.log(`         建议: ${checks.browser.hint}`);
  console.log(`${mark(checks.ffmpeg.ok)} FFmpeg      : ${ffmpeg.path || '未检测到'} (${ffmpeg.source})`);
  if (ffmpegInfo?.raw) {
    console.log(`         版本: ${ffmpegInfo.raw} | x264=${ffmpegInfo.hasLibx264} aac=${ffmpegInfo.hasAac} mp3=${ffmpegInfo.hasMp3} silencedetect=${ffmpegInfo.hasSilenceDetect} fps_mode=${ffmpegInfo.hasFpsMode}`);
  }
  if (ffmpeg.skippedUnrunnable?.length) {
    console.log(`         注: 已跳过不可执行二进制并自动回退: ${ffmpeg.skippedUnrunnable.map(s => `${s.source}(${s.path})`).join(', ')}`);
  }
  console.log(`${mark(checks.ffprobe.ok)} FFprobe     : ${ffprobe.path || '未检测到'} (${ffprobe.source})`);
  console.log(`${mark(fonts.ok)} 内置字体    : ${fonts.items.map(i => `${i.file}(${i.ok ? `${i.sizeKB}KB` : 'ERR'})`).join(', ')}`);
  if (webgl.skipped) {
    console.log('[SKIP] WebGL2      : 已跳过 (--skip-webgl)');
  } else {
    console.log(`${mark(webgl.ok)} WebGL2 渲染 : ${webgl.ok ? webgl.renderer : (webgl.error || '不可用')}${webgl.softwareMode ? ' [软件降级]' : ''}`);
    if (webgl.hint) console.log(`         提示: ${webgl.hint}`);
  }
  if (tts.skipped) {
    console.log('[SKIP] Edge TTS    : 已跳过 (--skip-tts)');
  } else {
    console.log(`${warn(tts.ok)} Edge TTS    : ${tts.ok ? `连通正常 (${tts.voice}, ${tts.bytes}B, proxy=${tts.proxy})` : `连接失败: ${tts.error}`}`);
    if (tts.hint) console.log(`         提示: ${tts.hint}`);
  }
  console.log(`\n总体结论: ${corePassed ? '核心渲染与质检链路就绪 ✓' : '存在缺失项，请按上方提示修复后重试 ✗'}`);
  return result;
}
