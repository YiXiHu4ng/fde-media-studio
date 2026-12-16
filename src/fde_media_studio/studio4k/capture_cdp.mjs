/**
 * Zero-dependency cross-platform 4K Slide Capture & DOM Overflow QA over Chrome DevTools Protocol (CDP).
 * Requires NO node_modules / NO playwright-core — uses Node 22+ built-in fetch & WebSocket + any Chrome/Edge/Chromium.
 */
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { spawn } from 'node:child_process';
import { pathToFileURL } from 'node:url';

export function findChromeExecutable(preferred = null) {
  const envCandidates = [
    preferred,
    process.env.FDE_CHROME_PATH,
    process.env.STUDIO_CHROME_PATH,
    process.env.CHROME_PATH,
    process.env.PUPPETEER_EXECUTABLE_PATH,
  ].filter(Boolean);

  for (const p of envCandidates) {
    if (fs.existsSync(p) && fs.statSync(p).isFile()) return { path: p, source: 'env' };
  }

  const home = os.homedir();
  const candidates = [];
  if (process.platform === 'darwin') {
    candidates.push(
      { path: '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome', source: 'macos-chrome' },
      { path: path.join(home, 'Applications/Google Chrome.app/Contents/MacOS/Google Chrome'), source: 'macos-user-chrome' },
      { path: '/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge', source: 'macos-edge' },
      { path: '/Applications/Brave Browser.app/Contents/MacOS/Brave Browser', source: 'macos-brave' },
      { path: '/Applications/Chromium.app/Contents/MacOS/Chromium', source: 'macos-chromium' },
    );
    // Scan Playwright cache cleanly on macOS
    const pwCache = path.join(home, 'Library/Caches/ms-playwright');
    if (fs.existsSync(pwCache)) {
      for (const dir of fs.readdirSync(pwCache).filter((d) => d.startsWith('chromium-')).sort().reverse()) {
        for (const arch of ['chrome-mac-arm64', 'chrome-mac']) {
          candidates.push({
            path: path.join(pwCache, dir, arch, 'Google Chrome for Testing.app/Contents/MacOS/Google Chrome for Testing'),
            source: 'playwright-cache',
          });
          candidates.push({
            path: path.join(pwCache, dir, arch, 'Chromium.app/Contents/MacOS/Chromium'),
            source: 'playwright-cache',
          });
        }
      }
    }
  } else if (process.platform === 'win32') {
    const roots = [process.env.PROGRAMFILES, process.env['PROGRAMFILES(X86)'], process.env.LOCALAPPDATA].filter(Boolean);
    for (const r of roots) {
      candidates.push(
        { path: path.join(r, 'Google', 'Chrome', 'Application', 'chrome.exe'), source: 'win-chrome' },
        { path: path.join(r, 'Microsoft', 'Edge', 'Application', 'msedge.exe'), source: 'win-edge' },
        { path: path.join(r, 'Chromium', 'Application', 'chrome.exe'), source: 'win-chromium' },
      );
    }
    const pwCache = path.join(process.env.LOCALAPPDATA || path.join(home, 'AppData', 'Local'), 'ms-playwright');
    if (fs.existsSync(pwCache)) {
      for (const dir of fs.readdirSync(pwCache).filter((d) => d.startsWith('chromium-')).sort().reverse()) {
        candidates.push({ path: path.join(pwCache, dir, 'chrome-win', 'chrome.exe'), source: 'playwright-cache' });
        candidates.push({ path: path.join(pwCache, dir, 'chrome-win64', 'chrome.exe'), source: 'playwright-cache' });
      }
    }
  } else {
    for (const bin of ['/usr/bin/google-chrome', '/usr/bin/chromium', '/usr/bin/chromium-browser', '/usr/bin/microsoft-edge']) {
      candidates.push({ path: bin, source: 'linux-bin' });
    }
    const pwCache = path.join(home, '.cache', 'ms-playwright');
    if (fs.existsSync(pwCache)) {
      for (const dir of fs.readdirSync(pwCache).filter((d) => d.startsWith('chromium-')).sort().reverse()) {
        candidates.push({ path: path.join(pwCache, dir, 'chrome-linux', 'chrome'), source: 'playwright-cache' });
      }
    }
  }

  for (const c of candidates) {
    try {
      if (c.path && fs.existsSync(c.path) && fs.statSync(c.path).isFile()) return c;
    } catch {}
  }
  return { path: null, source: 'not-found' };
}

class CDPClient {
  constructor(wsUrl) {
    this.wsUrl = wsUrl;
    this.id = 0;
    this.pending = new Map();
    this.events = new Map();
  }
  async connect() {
    this.ws = new WebSocket(this.wsUrl);
    await new Promise((resolve, reject) => {
      this.ws.addEventListener('open', resolve, { once: true });
      this.ws.addEventListener('error', reject, { once: true });
    });
    this.ws.addEventListener('message', (ev) => {
      const msg = JSON.parse(String(ev.data));
      if (msg.id && this.pending.has(msg.id)) {
        const { resolve, reject } = this.pending.get(msg.id);
        this.pending.delete(msg.id);
        if (msg.error) reject(new Error(msg.error.message || JSON.stringify(msg.error)));
        else resolve(msg.result);
      } else if (msg.method && this.events.has(msg.method)) {
        for (const fn of this.events.get(msg.method)) fn(msg.params);
      }
    });
  }
  send(method, params = {}) {
    const id = ++this.id;
    return new Promise((resolve, reject) => {
      this.pending.set(id, { resolve, reject });
      this.ws.send(JSON.stringify({ id, method, params }));
    });
  }
  waitForEvent(method, timeoutMs = 15000) {
    return new Promise((resolve, reject) => {
      const timer = setTimeout(() => reject(new Error(`Timeout waiting for ${method}`)), timeoutMs);
      const list = this.events.get(method) || [];
      const handler = (params) => {
        clearTimeout(timer);
        this.events.set(method, (this.events.get(method) || []).filter((f) => f !== handler));
        resolve(params);
      };
      list.push(handler);
      this.events.set(method, list);
    });
  }
  close() {
    try { this.ws?.close(); } catch {}
  }
}

async function launchChromiumCdp(chromePath) {
  const userDataDir = fs.mkdtempSync(path.join(os.tmpdir(), 'fde-ppt-cdp-'));
  const args = [
    '--headless=new',
    '--remote-debugging-port=0',
    `--user-data-dir=${userDataDir}`,
    '--no-sandbox',
    '--disable-dev-shm-usage',
    '--disable-extensions',
    '--disable-sync',
    '--mute-audio',
    '--no-first-run',
    '--allow-file-access-from-files',
    '--window-size=1920,1080',
    'about:blank',
  ];
  const proc = spawn(chromePath, args, { stdio: ['ignore', 'ignore', 'pipe'] });

  const wsBrowserUrl = await new Promise((resolve, reject) => {
    let stderrBuf = '';
    const timer = setTimeout(() => reject(new Error(`Chromium CDP startup timeout:\n${stderrBuf}`)), 15000);
    proc.stderr.on('data', (chunk) => {
      stderrBuf += chunk.toString();
      const m = stderrBuf.match(/DevTools listening on (ws:\/\/[^\s]+)/);
      if (m) {
        clearTimeout(timer);
        resolve(m[1]);
      }
    });
    proc.once('exit', (code) => {
      clearTimeout(timer);
      reject(new Error(`Chromium exited early (${code}):\n${stderrBuf}`));
    });
  });

  const port = new URL(wsBrowserUrl).port;
  const targets = await (await fetch(`http://127.0.0.1:${port}/json/list`)).json();
  let pageTarget = targets.find((t) => t.type === 'page' && t.webSocketDebuggerUrl);
  if (!pageTarget) {
    pageTarget = await (await fetch(`http://127.0.0.1:${port}/json/new?about:blank`, { method: 'PUT' })).json();
  }

  return {
    proc,
    wsUrl: pageTarget.webSocketDebuggerUrl,
    cleanup() {
      try { proc.kill('SIGTERM'); } catch {}
      try { fs.rmSync(userDataDir, { recursive: true, force: true }); } catch {}
    },
  };
}

// CLI mode: `node capture_cdp.mjs --doctor` OR `node capture_cdp.mjs <manifest.json>`
const arg1 = process.argv[2];
if (arg1 === '--doctor') {
  const chrome = findChromeExecutable();
  console.log(JSON.stringify({
    nodeVersion: process.version,
    hasWebSocket: typeof WebSocket === 'function',
    chromePath: chrome.path,
    chromeSource: chrome.source,
    ok: Boolean(chrome.path && typeof WebSocket === 'function'),
  }, null, 2));
  process.exit(chrome.path ? 0 : 1);
}

if (arg1) {
  const manifestPath = path.resolve(arg1);
  const manifest = JSON.parse(fs.readFileSync(manifestPath, 'utf8'));
  const chrome = findChromeExecutable();
  if (!chrome.path) {
    console.error('No Chrome/Edge/Chromium executable found. Set FDE_CHROME_PATH or install Chrome/Edge.');
    process.exit(1);
  }

  const launched = await launchChromiumCdp(chrome.path);
  const cdp = new CDPClient(launched.wsUrl);
  try {
    await cdp.connect();
    await cdp.send('Page.enable');
    await cdp.send('Runtime.enable');
    await cdp.send('Emulation.setDeviceMetricsOverride', {
      width: 1920,
      height: 1080,
      deviceScaleFactor: 2,
      mobile: false,
    });

    const qaSummary = [];
    for (const item of manifest) {
      const htmlAbs = path.isAbsolute(item.html) ? item.html : path.resolve(path.dirname(manifestPath), path.basename(item.html));
      const pngAbs = path.isAbsolute(item.png) ? item.png : path.resolve(path.dirname(manifestPath), path.basename(item.png));

      const loadP = cdp.waitForEvent('Page.loadEventFired');
      await cdp.send('Page.navigate', { url: pathToFileURL(htmlAbs).href });
      await loadP;

      const evalRes = await cdp.send('Runtime.evaluate', {
        awaitPromise: true,
        returnByValue: true,
        expression: `(async () => {
          await document.fonts.ready;
          const imgs = Array.from(document.querySelectorAll('img'));
          await Promise.all(imgs.map((img) => img.decode().catch(() => {})));
          await new Promise((r) => requestAnimationFrame(() => requestAnimationFrame(r)));
          const overflows = [];
          const selectors = ['.ribbon', '.subcard', '.callout', '.pill', '.value-row', '.slide-title'];
          for (const sel of selectors) {
            for (const el of document.querySelectorAll(sel)) {
              const rect = el.getBoundingClientRect();
              if (rect.right > 1921 || rect.bottom > 1081 || rect.left < -1 || rect.top < -1) {
                overflows.push({ kind: 'out-of-bounds', sel, text: (el.innerText || '').slice(0, 30) });
              }
              if (el.scrollHeight > el.clientHeight + 4) {
                overflows.push({ kind: 'vertical-overflow', sel, diff: el.scrollHeight - el.clientHeight, text: (el.innerText || '').slice(0, 30) });
              }
            }
          }
          const fontLoaded = Array.from(document.fonts).some((f) => f.family.includes('StudioSans') && f.status === 'loaded');
          return { fontLoaded, overflows };
        })()`,
      });

      const audit = evalRes?.result?.value || { fontLoaded: false, overflows: [] };
      const shot = await cdp.send('Page.captureScreenshot', { format: 'png', fromSurface: true });
      fs.writeFileSync(pngAbs, Buffer.from(shot.data, 'base64'));
      const stat = fs.statSync(pngAbs);

      qaSummary.push({
        id: item.id,
        png: pngAbs,
        sizeKB: Math.round(stat.size / 1024),
        fontLoaded: audit.fontLoaded,
        overflows: audit.overflows,
      });
      console.log(`[STUDIO-4K] ${item.id} -> 3840x2160 (${Math.round(stat.size / 1024)} KB) | StudioSans=${audit.fontLoaded} | overflows=${audit.overflows.length}`);
    }

    const qaOut = path.join(path.dirname(manifestPath), 'qa_report.json');
    fs.writeFileSync(qaOut, JSON.stringify(qaSummary, null, 2), 'utf8');
  } finally {
    cdp.close();
    launched.cleanup();
  }
}
