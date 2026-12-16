/**
 * 跨平台 FFmpeg / FFprobe 确定性封装
 * - 统一使用 `-f null -`（严禁 Windows 专有 `NUL` 或 Unix 专有 `/dev/null`）
 * - 自动根据 FFmpeg 版本切换 `-vsync cfr` (<5.1) 与 `-fps_mode cfr` (>=5.1)
 */
import { execFileSync, spawnSync } from 'node:child_process';

/**
 * 解析 FFmpeg 版本与核心编码/滤镜能力
 */
export function getFfmpegInfo(ffmpegPath) {
  const verRes = spawnSync(ffmpegPath, ['-version'], { encoding: 'utf8', timeout: 8000 });
  if (verRes.status !== 0) {
    throw new Error(`FFmpeg 不可执行: ${verRes.stderr || verRes.error?.message || 'unknown error'}`);
  }
  const firstLine = (verRes.stdout || '').split(/\r?\n/)[0] || '';
  const m = firstLine.match(/ffmpeg version\s+n?(\d+)\.(\d+)/i);
  const major = m ? Number(m[1]) : 4;
  const minor = m ? Number(m[2]) : 1;

  const encRes = spawnSync(ffmpegPath, ['-hide_banner', '-encoders'], { encoding: 'utf8', timeout: 8000 });
  const encOut = encRes.stdout || '';
  const fltRes = spawnSync(ffmpegPath, ['-hide_banner', '-filters'], { encoding: 'utf8', timeout: 8000 });
  const fltOut = fltRes.stdout || '';
  const helpRes = spawnSync(ffmpegPath, ['-hide_banner', '-h', 'long'], { encoding: 'utf8', timeout: 8000 });
  const helpOut = `${helpRes.stdout || ''}\n${helpRes.stderr || ''}`;
  const hasFpsMode = /\B-fps_mode\b/.test(helpOut) || (major > 5 || (major === 5 && minor >= 1));

  return {
    raw: firstLine.trim(),
    major,
    minor,
    hasFpsMode,
    hasLibx264: /\blibx264\b/.test(encOut),
    hasAac: /\baac\b/.test(encOut),
    hasMp3: /\blibmp3lame\b/.test(encOut),
    hasSilenceDetect: /\bsilencedetect\b/.test(fltOut),
    hasSilenceRemove: /\bsilenceremove\b/.test(fltOut),
    hasLoudnorm: /\bloudnorm\b/.test(fltOut),
    hasSidechainCompress: /\bsidechaincompress\b/.test(fltOut),
    hasVolumeDetect: /\bvolumedetect\b/.test(fltOut)
  };
}

/**
 * 安全生成 FFmpeg concat demuxer 清单内容（兼容路径中的反斜杠与单引号）
 */
export function formatFfmpegConcatList(files) {
  return (files || [])
    .map(f => `file '${String(f).replace(/\\/g, '/').replace(/'/g, "'\\''")}'`)
    .join('\n');
}

/**
 * 根据 FFmpeg 真实能力或版本返回精确 CFR 参数（兼容 FFmpeg 4.x、git snapshot 与 Homebrew FFmpeg 7.x/8.x）
 */
export function getCfrArgs(ffmpegInfo, fps) {
  const useFpsMode = typeof ffmpegInfo?.hasFpsMode === 'boolean'
    ? ffmpegInfo.hasFpsMode
    : Boolean(ffmpegInfo && (ffmpegInfo.major > 5 || (ffmpegInfo.major === 5 && ffmpegInfo.minor >= 1)));
  return useFpsMode
    ? ['-fps_mode', 'cfr', '-r', String(fps)]
    : ['-vsync', 'cfr', '-r', String(fps)];
}

export function probeMedia(ffprobePath, filePath) {
  const raw = execFileSync(ffprobePath, [
    '-v', 'error', '-show_format', '-show_streams', '-of', 'json', filePath
  ], { encoding: 'utf8', maxBuffer: 10 * 1024 * 1024 });
  return JSON.parse(raw);
}

export function getDurationSec(ffprobePath, filePath) {
  const out = execFileSync(ffprobePath, [
    '-v', 'error', '-show_entries', 'format=duration',
    '-of', 'default=noprint_wrappers=1:nokey=1', filePath
  ], { encoding: 'utf8' }).trim();
  const val = Number(out);
  if (!Number.isFinite(val)) {
    throw new Error(`无法读取媒体时长 (${filePath}): "${out}"`);
  }
  return val;
}

export function detectLeadingSilenceSec(ffmpegPath, filePath, noiseDb = -45, minDurSec = 0.02) {
  const res = spawnSync(ffmpegPath, [
    '-hide_banner', '-i', filePath,
    '-af', `silencedetect=noise=${noiseDb}dB:d=${minDurSec}`,
    '-f', 'null', '-'
  ], { encoding: 'utf8' });
  const stderr = res.stderr || '';
  const mStart = stderr.match(/silence_start:\s*([\d.]+)/);
  const mEnd = stderr.match(/silence_end:\s*([\d.]+)/);
  if (mStart && mEnd && Number(mStart[1]) <= 0.03) {
    return Number(mEnd[1]);
  }
  return 0;
}

export function detectAllPauses(ffmpegPath, filePath, { noiseDb = -38, minDurSec = 0.045 } = {}) {
  const res = spawnSync(ffmpegPath, [
    '-hide_banner', '-i', filePath,
    '-af', `silencedetect=noise=${noiseDb}dB:d=${minDurSec}`,
    '-f', 'null', '-'
  ], { encoding: 'utf8' });
  const pauses = [];
  const re = /silence_start:\s*([\d.]+)[\s\S]*?silence_end:\s*([\d.]+)/g;
  let m;
  while ((m = re.exec(res.stderr || '')) !== null) {
    const s = Number(m[1]);
    const e = Number(m[2]);
    pauses.push({ s, e, mid: (s + e) / 2, dur: e - s });
  }
  return pauses;
}

export function detectVolume(ffmpegPath, filePath) {
  const res = spawnSync(ffmpegPath, [
    '-hide_banner', '-i', filePath,
    '-vn', '-af', 'volumedetect',
    '-f', 'null', '-'
  ], { encoding: 'utf8' });
  const stderr = res.stderr || '';
  const meanMatch = stderr.match(/mean_volume:\s*([-\d.]+)\s*dB/);
  const maxMatch = stderr.match(/max_volume:\s*([-\d.]+)\s*dB/);
  return {
    mean_volume_dB: meanMatch ? Number(meanMatch[1]) : null,
    max_volume_dB: maxMatch ? Number(maxMatch[1]) : null
  };
}

export function auditBitstreamDecode(ffmpegPath, filePath) {
  const res = spawnSync(ffmpegPath, [
    '-hide_banner', '-v', 'warning', '-i', filePath, '-f', 'null', '-'
  ], { encoding: 'utf8', maxBuffer: 10 * 1024 * 1024 });
  return {
    status: res.status ?? 1,
    warnings: (res.stderr || '').trim()
  };
}

export function auditVideoPackets(ffprobePath, filePath) {
  const pktRaw = execFileSync(ffprobePath, [
    '-v', 'error', '-select_streams', 'v:0', '-show_packets',
    '-show_entries', 'packet=pts,dts,duration,flags', '-of', 'csv=p=0', filePath
  ], { encoding: 'utf8', maxBuffer: 50 * 1024 * 1024 });
  const pktLines = pktRaw.trim().split(/\r?\n/).filter(Boolean);
  let discardPackets = 0;
  let nonMonoDts = 0;
  let cttsActivePackets = 0;
  let prevDts = -Infinity;

  for (const line of pktLines) {
    const [ptsS, dtsS, , flags = ''] = line.split(',');
    const pts = Number(ptsS);
    const dts = Number(dtsS);
    if (flags.includes('D')) discardPackets++;
    if (dts <= prevDts) nonMonoDts++;
    if (pts !== dts) cttsActivePackets++;
    prevDts = dts;
  }

  return {
    totalPackets: pktLines.length,
    discardPackets,
    nonMonoDts,
    cttsActivePackets
  };
}

export function parseFrameRate(rateStr) {
  const [n, d] = String(rateStr || '0').split('/').map(Number);
  if (!Number.isFinite(n)) return 0;
  return d ? n / d : n;
}
