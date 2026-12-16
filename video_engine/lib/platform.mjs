/**
 * 跨平台运行时探测与路径解析（Windows x64 / macOS arm64 & x64 / Linux）
 * 严禁硬编码盘符路径、NUL、PowerShell 或固定浏览器路径。
 */
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { spawnSync } from 'node:child_process';
import { createRequire } from 'node:module';
import { fileURLToPath } from 'node:url';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
export const STUDIO_ROOT = path.resolve(__dirname, '..');
export const ASSETS_FONTS_DIR = path.join(STUDIO_ROOT, 'assets', 'fonts');
export const ENGINE_DIR = path.join(STUDIO_ROOT, 'engine');
export const PRESETS_DIR = path.join(STUDIO_ROOT, 'presets');

/**
 * 纯 Node 搜索 PATH 中的可执行文件，不依赖 where / which 外壳命令。
 */
export function findOnPath(cmdName) {
  const pathEnv = process.env.PATH || '';
  const dirs = pathEnv.split(path.delimiter).filter(Boolean);
  const exts = process.platform === 'win32'
    ? (process.env.PATHEXT || '.EXE;.CMD;.BAT').split(';').filter(Boolean)
    : [''];

  for (const dir of dirs) {
    for (const ext of exts) {
      const hasExt = ext && cmdName.toLowerCase().endsWith(ext.toLowerCase());
      const candidate = path.join(dir, hasExt ? cmdName : `${cmdName}${ext}`);
      try {
        if (!fs.existsSync(candidate) || !fs.statSync(candidate).isFile()) continue;
        if (process.platform !== 'win32') {
          fs.accessSync(candidate, fs.constants.X_OK);
        }
        return candidate;
      } catch {}
    }
  }
  return null;
}

/**
 * 获取操作系统、CPU 架构、内存容量与推荐低内存并发配置。
 * 规则：<20GB 默认 workers=1，>=32GB 默认 workers=2。
 */
export function getSystemProfile() {
  const totalBytes = os.totalmem();
  const freeBytes = os.freemem();
  const totalRamGB = Number((totalBytes / 1024 ** 3).toFixed(2));
  const freeRamGB = Number((freeBytes / 1024 ** 3).toFixed(2));
  const cpuCount = Math.max(1, os.cpus()?.length || 1);

  let recommendedWorkers = 1;
  let recommendedChunkFrames = 600;
  if (totalRamGB >= 32 && cpuCount >= 6) {
    recommendedWorkers = 2;
    recommendedChunkFrames = 840;
  } else if (totalRamGB >= 20) {
    recommendedWorkers = 1;
    recommendedChunkFrames = 720;
  }

  const tmpBase = process.env.STUDIO_TMP_DIR
    || process.env.TMPDIR
    || process.env.TEMP
    || process.env.TMP
    || os.tmpdir();

  return {
    platform: process.platform,
    arch: process.arch,
    release: os.release(),
    nodeVersion: process.version,
    cpuCount,
    totalRamGB,
    freeRamGB,
    recommendedWorkers,
    recommendedChunkFrames,
    tmpBase
  };
}

/**
 * 创建跨平台隔离临时目录，返回 { dir, cleanup }。
 */
export function createTempWorkspace(prefix = 'cps') {
  const { tmpBase } = getSystemProfile();
  const root = path.join(tmpBase, 'cinema-promo-studio');
  fs.mkdirSync(root, { recursive: true });
  const dir = path.join(root, `${prefix}_${process.pid}_${Date.now()}_${Math.random().toString(36).slice(2, 7)}`);
  fs.mkdirSync(dir, { recursive: true });
  return {
    dir,
    cleanup() {
      try {
        fs.rmSync(dir, { recursive: true, force: true });
      } catch {}
    }
  };
}

/**
 * 探测 Chrome / Chromium 可执行文件路径：
 * 1. 显式参数 / 环境变量（STUDIO_CHROME_PATH / CHROME_PATH / PUPPETEER_EXECUTABLE_PATH）
 * 2. 当前 OS 标准安装路径（macOS /Applications/...、Windows %PROGRAMFILES% / %LOCALAPPDATA%、Linux PATH）
 * 3. Playwright 管理的 Chromium（若已安装）
 */
export function resolveChromeExecutable(preferredPath = null, playwrightChromium = null) {
  const envCandidates = [
    preferredPath,
    process.env.STUDIO_CHROME_PATH,
    process.env.CHROME_PATH,
    process.env.PUPPETEER_EXECUTABLE_PATH
  ].filter(Boolean);

  for (const p of envCandidates) {
    try {
      if (fs.existsSync(p) && fs.statSync(p).isFile()) {
        return { path: p, source: 'env' };
      }
    } catch {}
  }

  const osCandidates = [];
  if (process.platform === 'darwin') {
    const home = os.homedir();
    osCandidates.push(
      { path: '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome', source: 'macos-chrome' },
      { path: path.join(home, 'Applications', 'Google Chrome.app', 'Contents', 'MacOS', 'Google Chrome'), source: 'macos-user-chrome' },
      { path: '/Applications/Google Chrome Canary.app/Contents/MacOS/Google Chrome Canary', source: 'macos-chrome-canary' },
      { path: '/Applications/Chromium.app/Contents/MacOS/Chromium', source: 'macos-chromium' },
      { path: '/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge', source: 'macos-edge' },
      { path: '/Applications/Brave Browser.app/Contents/MacOS/Brave Browser', source: 'macos-brave' }
    );
  } else if (process.platform === 'win32') {
    const roots = [
      process.env.PROGRAMFILES,
      process.env['PROGRAMFILES(X86)'],
      process.env.LOCALAPPDATA
    ].filter(Boolean);
    for (const r of roots) {
      osCandidates.push(
        { path: path.join(r, 'Google', 'Chrome', 'Application', 'chrome.exe'), source: 'win-chrome' },
        { path: path.join(r, 'Chromium', 'Application', 'chrome.exe'), source: 'win-chromium' },
        { path: path.join(r, 'Microsoft', 'Edge', 'Application', 'msedge.exe'), source: 'win-edge' }
      );
    }
  } else {
    for (const bin of ['google-chrome', 'google-chrome-stable', 'chromium', 'chromium-browser', 'microsoft-edge']) {
      const found = findOnPath(bin);
      if (found) osCandidates.push({ path: found, source: `linux-${bin}` });
    }
  }

  for (const item of osCandidates) {
    try {
      if (item.path && fs.existsSync(item.path) && fs.statSync(item.path).isFile()) {
        return item;
      }
    } catch {}
  }

  // 回退至 Playwright 自带 Chromium
  try {
    let chromiumApi = playwrightChromium;
    if (!chromiumApi) {
      const req = createRequire(import.meta.url);
      chromiumApi = req('playwright-core').chromium;
    }
    const pwPath = chromiumApi?.executablePath?.();
    if (pwPath && fs.existsSync(pwPath)) {
      return { path: pwPath, source: 'playwright-chromium' };
    }
  } catch {}

  return { path: null, source: 'not-found' };
}

/**
 * 按操作系统返回确定性 WebGL2 ANGLE 启动参数。
 * Windows -> d3d11, macOS -> metal, Linux -> gl / default；支持软件光栅降级模式。
 */
export function getChromiumLaunchArgs({
  allowSoftwareWebGL = false,
  maxOldSpaceMB = 512,
  platform = process.platform
} = {}) {
  const args = [
    '--no-sandbox',
    '--enable-webgl',
    '--ignore-gpu-blocklist',
    '--disable-dev-shm-usage',
    '--disable-background-timer-throttling',
    '--disable-renderer-backgrounding',
    '--disable-extensions',
    '--disable-sync',
    '--mute-audio',
    '--no-first-run',
    `--js-flags=--max-old-space-size=${maxOldSpaceMB}`
  ];

  if (allowSoftwareWebGL) {
    args.push('--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader');
  } else if (platform === 'darwin') {
    args.push('--use-gl=angle', '--use-angle=metal');
  } else if (platform === 'win32') {
    args.push('--use-gl=angle', '--use-angle=d3d11');
  } else {
    args.push('--use-gl=angle');
  }

  return args;
}

const binaryProbeCache = new Map();

/**
 * 探测二进制文件是否真正可执行（避免 macOS Gatekeeper / 架构不兼容导致仅靠 existsSync 误选坏二进制）
 */
export function isBinaryRunnable(binPath, probeArgs = ['-version']) {
  if (!binPath) return false;
  const cacheKey = `${binPath}\0${probeArgs.join('\0')}`;
  if (binaryProbeCache.has(cacheKey)) return binaryProbeCache.get(cacheKey);
  let ok = false;
  try {
    if (fs.existsSync(binPath) && fs.statSync(binPath).isFile()) {
      const res = spawnSync(binPath, probeArgs, {
        encoding: 'utf8',
        timeout: 6000,
        stdio: ['ignore', 'pipe', 'pipe']
      });
      ok = res.status === 0 && !res.error;
    }
  } catch {
    ok = false;
  }
  binaryProbeCache.set(cacheKey, ok);
  return ok;
}

function pickFirstRunnableBinary(candidates, probeArgs = ['-version']) {
  const skipped = [];
  for (const cand of candidates) {
    if (!cand?.path) continue;
    try {
      if (!fs.existsSync(cand.path) || !fs.statSync(cand.path).isFile()) continue;
    } catch {
      continue;
    }
    if (isBinaryRunnable(cand.path, probeArgs)) {
      return skipped.length > 0 ? { ...cand, skippedUnrunnable: skipped } : cand;
    }
    skipped.push(cand);
  }
  if (skipped.length > 0) {
    return { ...skipped[0], runnable: false, skippedUnrunnable: skipped };
  }
  return { path: null, source: 'not-found' };
}

/**
 * 解析 FFmpeg 可执行路径（带真实可执行性探测，支持 macOS Gatekeeper 异常自动回退 Homebrew / PATH）：
 * 1. FFMPEG_PATH 环境变量
 * 2. @ffmpeg-installer/ffmpeg（支持 win32-x64 / darwin-arm64 / darwin-x64 / linux-x64 / linux-arm64）
 * 3. macOS Homebrew 标准路径 & 系统 PATH
 */
export function resolveFfmpeg() {
  const candidates = [];
  if (process.env.FFMPEG_PATH) {
    candidates.push({ path: process.env.FFMPEG_PATH, source: 'env' });
  }

  try {
    const req = createRequire(import.meta.url);
    const mod = req('@ffmpeg-installer/ffmpeg');
    if (mod?.path) {
      candidates.push({ path: mod.path, source: '@ffmpeg-installer/ffmpeg' });
    }
  } catch {}

  if (process.platform === 'darwin') {
    for (const p of ['/opt/homebrew/bin/ffmpeg', '/usr/local/bin/ffmpeg']) {
      candidates.push({ path: p, source: 'homebrew' });
    }
  }

  const onPath = findOnPath('ffmpeg');
  if (onPath) candidates.push({ path: onPath, source: 'system-path' });

  return pickFirstRunnableBinary(candidates, ['-version']);
}

/**
 * 解析 FFprobe 可执行路径（带真实可执行性探测与 macOS Homebrew 自动回退）：
 * 1. FFPROBE_PATH 环境变量
 * 2. @ffprobe-installer/ffprobe
 * 3. macOS Homebrew 标准路径 & 系统 PATH
 */
export function resolveFfprobe() {
  const candidates = [];
  if (process.env.FFPROBE_PATH) {
    candidates.push({ path: process.env.FFPROBE_PATH, source: 'env' });
  }

  try {
    const req = createRequire(import.meta.url);
    const mod = req('@ffprobe-installer/ffprobe');
    if (mod?.path) {
      candidates.push({ path: mod.path, source: '@ffprobe-installer/ffprobe' });
    }
  } catch {}

  if (process.platform === 'darwin') {
    for (const p of ['/opt/homebrew/bin/ffprobe', '/usr/local/bin/ffprobe']) {
      candidates.push({ path: p, source: 'homebrew' });
    }
  }

  const onPath = findOnPath('ffprobe');
  if (onPath) candidates.push({ path: onPath, source: 'system-path' });

  return pickFirstRunnableBinary(candidates, ['-version']);
}

/**
 * 读取可选 HTTP/HTTPS 代理配置（仅来自参数或环境变量，严禁硬编码本地端口）。
 */
export function getProxyUrl(explicitProxy = null) {
  const candidates = [
    explicitProxy,
    process.env.STUDIO_TTS_PROXY,
    process.env.HTTPS_PROXY,
    process.env.https_proxy,
    process.env.HTTP_PROXY,
    process.env.http_proxy
  ].filter(Boolean);

  for (const raw of candidates) {
    const trimmed = String(raw).trim();
    if (/^https?:\/\//i.test(trimmed)) {
      return trimmed;
    }
  }
  return null;
}
