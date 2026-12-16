/**
 * 跨平台渲染管线内存遥测（macOS / Linux 使用 POSIX ps，Windows 使用原生 tasklist，零 PowerShell 依赖）
 */
import os from 'node:os';
import { spawnSync } from 'node:child_process';

function sampleUnixProcessTreeMB(pidSet, runId) {
  let kb = 0;
  try {
    const res = spawnSync('ps', ['-axo', 'pid=,rss=,command='], {
      encoding: 'utf8',
      timeout: 3000,
      maxBuffer: 8 * 1024 * 1024
    });
    if (res.status !== 0) return 0;
    const lines = (res.stdout || '').split(/\r?\n/);
    for (const line of lines) {
      const m = line.trim().match(/^(\d+)\s+(\d+)\s+(.*)$/);
      if (!m) continue;
      const pid = Number(m[1]);
      const rssKb = Number(m[2]);
      const cmd = m[3] || '';
      if (pidSet.has(pid) || (runId && cmd.includes(runId))) {
        kb += rssKb;
      }
    }
  } catch {}
  return Math.round(kb / 1024);
}

function sampleWindowsPidsMB(pids) {
  let totalKb = 0;
  const validPids = pids.filter(p => Number.isInteger(p) && p > 0);
  if (!validPids.length) return 0;
  for (const pid of validPids) {
    try {
      const res = spawnSync('tasklist', ['/FI', `PID eq ${pid}`, '/FO', 'CSV', '/NH'], {
        encoding: 'utf8',
        timeout: 3000
      });
      if (res.status !== 0) continue;
      const out = (res.stdout || '').trim();
      if (!out || !out.startsWith('"')) continue;
      const cols = out.split('","').map(s => s.replace(/^"|"$/g, ''));
      const memStr = cols[4] || '';
      const digits = memStr.replace(/[^\d]/g, '');
      if (digits) totalKb += Number(digits);
    } catch {}
  }
  return Math.round(totalKb / 1024);
}

export function createMemoryMonitor(runId) {
  const totalSystemGB = Number((os.totalmem() / 1024 ** 3).toFixed(2));
  const startFreeGB = Number((os.freemem() / 1024 ** 3).toFixed(2));

  const stats = {
    totalSystemGB,
    startFreeGB,
    minFreeSystemGB: startFreeGB,
    peakNodeRssMB: 0,
    peakRenderPipelineMB: 0,
    samples: []
  };

  return {
    sample({ frame = 0, ffmpegPid = null, ffmpegPids = null, browserPid = null } = {}) {
      const freeGB = Number((os.freemem() / 1024 ** 3).toFixed(2));
      const nodeRssMB = Math.round(process.memoryUsage().rss / 1024 / 1024);
      if (freeGB < stats.minFreeSystemGB) stats.minFreeSystemGB = freeGB;
      if (nodeRssMB > stats.peakNodeRssMB) stats.peakNodeRssMB = nodeRssMB;

      const allPids = new Set();
      if (Number.isInteger(ffmpegPid) && ffmpegPid > 0) allPids.add(ffmpegPid);
      if (Number.isInteger(browserPid) && browserPid > 0) allPids.add(browserPid);
      if (ffmpegPids) {
        for (const p of ffmpegPids) {
          if (Number.isInteger(p) && p > 0) allPids.add(p);
        }
      }

      let childMB = 0;
      if (process.platform === 'win32') {
        childMB = sampleWindowsPidsMB([...allPids]);
      } else {
        childMB = sampleUnixProcessTreeMB(allPids, runId);
      }

      const pipelineMB = nodeRssMB + childMB;
      if (pipelineMB > stats.peakRenderPipelineMB) {
        stats.peakRenderPipelineMB = pipelineMB;
      }
      const point = { frame, freeGB, nodeRssMB, pipelineMB };
      stats.samples.push(point);
      return point;
    },

    getSummary(extra = {}) {
      return {
        ...extra,
        totalSystemGB: stats.totalSystemGB,
        minFreeSystemGB: stats.minFreeSystemGB,
        peakRenderPipelineMB: stats.peakRenderPipelineMB,
        peakNodeRssMB: stats.peakNodeRssMB,
        sampleCount: stats.samples.length
      };
    }
  };
}
