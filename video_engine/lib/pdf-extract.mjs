/**
 * 跨平台 PDF 安全抽取工具（纯 Node pdfjs-dist 每页文本抽取 + 可选 Playwright 轻量预览图）
 * 目的：将几十 MB 的原始资料 PDF 拆解为按页纯文本 + 轻量索引，避免直接灌入 Agent 上下文。
 */
import fs from 'node:fs';
import http from 'node:http';
import path from 'node:path';
import { createRequire } from 'node:module';
import { pathToFileURL } from 'node:url';
import {
  createTempWorkspace,
  getChromiumLaunchArgs,
  resolveChromeExecutable
} from './platform.mjs';

const require = createRequire(import.meta.url);

/**
 * 解析页码范围字符串（1-based），如 "1-5,8,12-14"
 */
export function parsePageRange(rangeSpec, totalPages) {
  if (!rangeSpec || rangeSpec === 'all') {
    return Array.from({ length: totalPages }, (_, i) => i + 1);
  }
  const set = new Set();
  for (const rawPart of String(rangeSpec).split(',')) {
    const part = rawPart.trim();
    if (!part) continue;
    if (part.includes('-')) {
      const [aStr, bStr] = part.split('-');
      const a = Math.max(1, Number(aStr));
      const b = Math.min(totalPages, Number(bStr || totalPages));
      if (!Number.isFinite(a) || !Number.isFinite(b) || a > b) continue;
      for (let p = a; p <= b; p++) set.add(p);
    } else {
      const p = Number(part);
      if (Number.isFinite(p) && p >= 1 && p <= totalPages) set.add(p);
    }
  }
  return [...set].sort((a, b) => a - b);
}

/**
 * 将 PDF.js TextContent items 重建为可读的按行文本
 */
function textContentToLines(items) {
  const lines = [];
  let current = '';
  let lastY = null;

  for (const item of items || []) {
    const str = typeof item.str === 'string' ? item.str : '';
    const y = Array.isArray(item.transform) ? item.transform[5] : null;
    if (lastY !== null && y !== null && Math.abs(y - lastY) > 4 && current.trim()) {
      lines.push(current.trimEnd());
      current = '';
    }
    current += str;
    if (item.hasEOL) {
      lines.push(current.trimEnd());
      current = '';
      lastY = null;
    } else if (y !== null) {
      lastY = y;
    }
  }
  if (current.trim()) lines.push(current.trimEnd());
  return lines.join('\n').replace(/\n{3,}/g, '\n\n').trim();
}

/**
 * 可选：使用本地 Playwright + pdfjs-dist 在浏览器 Canvas 渲染轻量预览图（零 native canvas 依赖）
 */
async function renderPdfPreviews(pdfPath, pageNumbers, previewsDir, {
  previewScale = 1.0,
  jpegQuality = 76,
  chromePath = null,
  allowSoftwareWebGL = true
} = {}) {
  const pdfjsPkgDir = path.dirname(require.resolve('pdfjs-dist/package.json'));
  const chrome = resolveChromeExecutable(chromePath);
  if (!chrome.path) {
    throw new Error('无法渲染 PDF 预览图：未检测到 Chrome / Chromium。可先去掉 --previews 仅抽取纯文本，或运行 studio doctor 排查浏览器。');
  }

  const { chromium } = require('playwright-core');
  fs.mkdirSync(previewsDir, { recursive: true });

  const MIME = {
    '.html': 'text/html; charset=utf-8',
    '.mjs': 'application/javascript; charset=utf-8',
    '.js': 'application/javascript; charset=utf-8',
    '.pdf': 'application/pdf',
    '.bcmap': 'application/octet-stream',
    '.pfb': 'application/octet-stream'
  };

  const viewerHtml = `<!DOCTYPE html>
<html><head><meta charset="utf-8"><style>
body { margin: 0; background: #fff; }
canvas { display: block; }
</style></head><body>
<canvas id="c"></canvas>
<script type="module">
import * as pdfjsLib from '/pdfjs/build/pdf.mjs';
pdfjsLib.GlobalWorkerOptions.workerSrc = '/pdfjs/build/pdf.worker.mjs';
let pdfDoc = null;
window.__initPdf = async () => {
  const task = pdfjsLib.getDocument({
    url: '/doc.pdf',
    cMapUrl: '/pdfjs/cmaps/',
    cMapPacked: true,
    standardFontDataUrl: '/pdfjs/standard_fonts/'
  });
  pdfDoc = await task.promise;
  return pdfDoc.numPages;
};
window.__renderPage = async (pageNum, scale) => {
  const page = await pdfDoc.getPage(pageNum);
  const vp = page.getViewport({ scale });
  const canvas = document.getElementById('c');
  canvas.width = Math.max(1, Math.round(vp.width));
  canvas.height = Math.max(1, Math.round(vp.height));
  const ctx = canvas.getContext('2d');
  ctx.fillStyle = '#ffffff';
  ctx.fillRect(0, 0, canvas.width, canvas.height);
  await page.render({ canvasContext: ctx, viewport: vp }).promise;
  return { width: canvas.width, height: canvas.height, dataUrl: canvas.toDataURL('image/jpeg', ${jpegQuality / 100}) };
};
</script></body></html>`;

  const server = http.createServer((req, res) => {
    let u = '/';
    try {
      u = decodeURIComponent((req.url || '/').split('?')[0]);
    } catch {
      res.writeHead(400);
      res.end('Bad Request');
      return;
    }
    if (u === '/' || u === '/viewer.html') {
      res.writeHead(200, { 'Content-Type': 'text/html; charset=utf-8' });
      res.end(viewerHtml);
      return;
    }
    if (u === '/doc.pdf') {
      res.writeHead(200, { 'Content-Type': 'application/pdf' });
      fs.createReadStream(pdfPath).pipe(res);
      return;
    }
    if (u.startsWith('/pdfjs/')) {
      const cleaned = u.slice('/pdfjs/'.length).replace(/^\/+/, '');
      const full = path.resolve(pdfjsPkgDir, cleaned);
      const rel = path.relative(pdfjsPkgDir, full);
      if (!rel.startsWith('..') && !path.isAbsolute(rel) && fs.existsSync(full) && fs.statSync(full).isFile()) {
        const ext = path.extname(full).toLowerCase();
        res.writeHead(200, { 'Content-Type': MIME[ext] || 'application/octet-stream' });
        fs.createReadStream(full).pipe(res);
        return;
      }
    }
    res.writeHead(404);
    res.end('Not found');
  });

  await new Promise(r => server.listen(0, '127.0.0.1', r));
  const port = server.address().port;
  const profileWs = createTempWorkspace('pdf_preview_profile');

  let context = null;
  const previewMap = new Map();
  try {
    context = await chromium.launchPersistentContext(profileWs.dir, {
      executablePath: chrome.path,
      headless: true,
      viewport: { width: 1280, height: 960 },
      args: getChromiumLaunchArgs({ allowSoftwareWebGL })
    });
    const page = context.pages()[0] || await context.newPage();
    await page.goto(`http://127.0.0.1:${port}/viewer.html`, { waitUntil: 'networkidle' });
    await page.evaluate(() => window.__initPdf());

    for (const pNum of pageNumbers) {
      const rendered = await page.evaluate(
        ({ n, s }) => window.__renderPage(n, s),
        { n: pNum, s: previewScale }
      );
      const b64 = rendered.dataUrl.replace(/^data:image\/jpeg;base64,/, '');
      const outPath = path.join(previewsDir, `page_${String(pNum).padStart(3, '0')}.jpg`);
      fs.writeFileSync(outPath, Buffer.from(b64, 'base64'));
      previewMap.set(pNum, {
        file: outPath,
        width: rendered.width,
        height: rendered.height
      });
    }
  } finally {
    if (context) {
      try { await context.close(); } catch {}
    }
    server.close();
    profileWs.cleanup();
  }
  return previewMap;
}

/**
 * 抽取 PDF 每页纯文本与可选轻量预览图到输出目录
 */
export async function extractPdf(pdfPath, {
  outDir = null,
  pages = 'all',
  renderPreviews = false,
  maxPreviewPages = 20,
  previewScale = 0.9,
  maxCharsPerPage = 24000,
  chromePath = null
} = {}) {
  const absPdf = path.resolve(pdfPath);
  if (!fs.existsSync(absPdf)) {
    throw new Error(`PDF 文件不存在: ${absPdf}`);
  }

  const targetDir = outDir
    ? path.resolve(outDir)
    : createTempWorkspace(`pdf_${path.basename(absPdf, path.extname(absPdf)).replace(/[^\w\u4e00-\u9fa5-]/g, '_')}`).dir;
  const pagesDir = path.join(targetDir, 'pages');
  fs.mkdirSync(pagesDir, { recursive: true });

  const pdfjsPkgDir = path.dirname(require.resolve('pdfjs-dist/package.json'));
  const pdfjs = await import('pdfjs-dist/legacy/build/pdf.mjs');

  const data = new Uint8Array(fs.readFileSync(absPdf));
  const cMapUrl = `${pathToFileURL(path.join(pdfjsPkgDir, 'cmaps')).href}/`;
  const standardFontDataUrl = `${pathToFileURL(path.join(pdfjsPkgDir, 'standard_fonts')).href}/`;

  const loadingTask = pdfjs.getDocument({
    data,
    cMapUrl,
    cMapPacked: true,
    standardFontDataUrl,
    useSystemFonts: false,
    disableFontFace: true,
    verbosity: 0
  });

  const pdfDoc = await loadingTask.promise;
  const totalPages = pdfDoc.numPages;
  const selectedPages = parsePageRange(pages, totalPages);

  const pageRecords = [];
  const summaryLines = [
    `# PDF 抽取索引: ${path.basename(absPdf)}`,
    `- 总页数: ${totalPages} | 本次抽取页数: ${selectedPages.length}`,
    `- 输出目录: ${targetDir}`,
    ''
  ];

  for (const pNum of selectedPages) {
    const page = await pdfDoc.getPage(pNum);
    const tc = await page.getTextContent();
    let text = textContentToLines(tc.items);
    let truncated = false;
    if (text.length > maxCharsPerPage) {
      text = `${text.slice(0, maxCharsPerPage)}\n... [truncated at ${maxCharsPerPage} chars]`;
      truncated = true;
    }
    const textFile = path.join(pagesDir, `page_${String(pNum).padStart(3, '0')}.txt`);
    fs.writeFileSync(textFile, text, 'utf8');

    const snippet = text.replace(/\s+/g, ' ').slice(0, 160);
    pageRecords.push({
      page: pNum,
      chars: text.length,
      truncated,
      textFile,
      previewFile: null,
      snippet
    });
    summaryLines.push(`## Page ${String(pNum).padStart(3, '0')} (${text.length} chars)`);
    summaryLines.push(snippet || '(无纯文本层，可能是纯图片页)');
    summaryLines.push('');
  }

  await pdfDoc.destroy();

  if (renderPreviews && selectedPages.length > 0) {
    const previewPages = selectedPages.slice(0, maxPreviewPages);
    const previewsDir = path.join(targetDir, 'previews');
    const previewMap = await renderPdfPreviews(absPdf, previewPages, previewsDir, {
      previewScale,
      chromePath
    });
    for (const rec of pageRecords) {
      const pInfo = previewMap.get(rec.page);
      if (pInfo) {
        rec.previewFile = pInfo.file;
        rec.previewSize = { width: pInfo.width, height: pInfo.height };
      }
    }
  }

  const summaryFile = path.join(targetDir, 'summary.txt');
  fs.writeFileSync(summaryFile, summaryLines.join('\n'), 'utf8');

  const manifest = {
    sourcePdf: absPdf,
    sizeMB: Number((fs.statSync(absPdf).size / 1024 / 1024).toFixed(2)),
    totalPages,
    extractedPages: selectedPages.length,
    outDir: targetDir,
    summaryFile,
    pages: pageRecords
  };
  const manifestFile = path.join(targetDir, 'manifest.json');
  fs.writeFileSync(manifestFile, JSON.stringify(manifest, null, 2), 'utf8');

  return manifest;
}
