/**
 * 跨平台本地静态 HTTP 服务器：
 * - 将 `/studio/*` 映射到 cinema-promo-studio 仓库根目录（engine/、presets/、assets/）
 * - 将 `/*` 映射到当前宣传片项目目录（project.config.json、index.html、audio/、scenes.js）
 * 这样任意位置的外部项目都能稳定加载内置字体、WebGL2 底座与视觉积木，零相对路径脆弱性。
 */
import fs from 'node:fs';
import http from 'node:http';
import path from 'node:path';
import { STUDIO_ROOT } from './platform.mjs';

const MIME = {
  '.html': 'text/html; charset=utf-8',
  '.js': 'application/javascript; charset=utf-8',
  '.mjs': 'application/javascript; charset=utf-8',
  '.css': 'text/css; charset=utf-8',
  '.json': 'application/json; charset=utf-8',
  '.woff2': 'font/woff2',
  '.woff': 'font/woff',
  '.ttf': 'font/ttf',
  '.otf': 'font/otf',
  '.svg': 'image/svg+xml',
  '.png': 'image/png',
  '.jpg': 'image/jpeg',
  '.jpeg': 'image/jpeg',
  '.wav': 'audio/wav',
  '.mp3': 'audio/mpeg'
};

function safeResolve(rootDir, relPath) {
  const cleaned = relPath.replace(/^\/+/, '');
  const resolved = path.resolve(rootDir, cleaned);
  const rel = path.relative(rootDir, resolved);
  if (rel.startsWith('..') || path.isAbsolute(rel)) {
    return null;
  }
  return resolved;
}

export async function startStudioServer(projectDir) {
  const absProject = path.resolve(projectDir);
  const server = http.createServer((req, res) => {
    let rawUrl = '/';
    try {
      rawUrl = decodeURIComponent((req.url || '/').split('?')[0]);
    } catch {
      res.writeHead(400, { 'Content-Type': 'text/plain; charset=utf-8' });
      res.end('Bad Request');
      return;
    }
    if (rawUrl === '/favicon.ico') {
      res.writeHead(204);
      res.end();
      return;
    }

    let filePath = null;
    if (rawUrl.startsWith('/studio/')) {
      filePath = safeResolve(STUDIO_ROOT, rawUrl.slice('/studio/'.length));
    } else if (rawUrl === '/' || rawUrl === '/index.html') {
      const rootIndex = path.join(absProject, 'index.html');
      const engineIndex = path.join(absProject, 'engine', 'index.html');
      filePath = fs.existsSync(rootIndex) ? rootIndex : engineIndex;
    } else {
      filePath = safeResolve(absProject, rawUrl);
    }

    if (!filePath || !fs.existsSync(filePath) || fs.statSync(filePath).isDirectory()) {
      res.writeHead(404, { 'Content-Type': 'text/plain; charset=utf-8' });
      res.end(`Not found: ${rawUrl}`);
      return;
    }

    const ext = path.extname(filePath).toLowerCase();
    res.writeHead(200, {
      'Content-Type': MIME[ext] || 'application/octet-stream',
      'Cache-Control': 'no-cache'
    });
    const rs = fs.createReadStream(filePath);
    rs.on('error', () => {
      if (!res.headersSent) res.writeHead(500);
      res.end();
    });
    rs.pipe(res);
  });

  await new Promise(resolve => server.listen(0, '127.0.0.1', resolve));
  const { port } = server.address();
  const baseUrl = `http://127.0.0.1:${port}`;
  return {
    server,
    port,
    baseUrl,
    indexUrl: `${baseUrl}/index.html`,
    close() {
      return new Promise(resolve => server.close(() => resolve()));
    }
  };
}
