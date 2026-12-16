/**
 * 跨平台低内存分段 4K 影院渲染器（支持 16:9 3840x2160 & 9:16 2160x3840 @ 24fps CFR）
 * - 自动按主机内存决定默认并发度（<20GB -> workers=1，>=32GB -> workers=2）
 * - 段间完整销毁 Chrome + FFmpeg 进程，压低内存峰值
 * - 严格执行 BT.601 full -> BT.709 tv 矩阵转换 + BT.709 色彩标签
 * - MP4 无损直拼保留 B-frame ctts + 48kHz 立体声 AAC + faststart
 * - 全流 ffmpeg -v warning 零告警 + ffprobe / packet CTTS / volumedetect 硬断言 + 内存遥测
 */
import crypto from 'node:crypto';
import fs from 'node:fs';
import path from 'node:path';
import { execFileSync, spawn } from 'node:child_process';
import { once } from 'node:events';
import { createRequire } from 'node:module';
import {
  createTempWorkspace,
  getChromiumLaunchArgs,
  getSystemProfile,
  resolveChromeExecutable,
  resolveFfmpeg,
  resolveFfprobe
} from './platform.mjs';
import {
  auditBitstreamDecode,
  auditVideoPackets,
  detectVolume,
  formatFfmpegConcatList,
  getCfrArgs,
  getFfmpegInfo,
  parseFrameRate,
  probeMedia
} from './ffmpeg.mjs';
import { createMemoryMonitor } from './memory.mjs';
import { startStudioServer } from './server.mjs';
import { getLayoutPreset } from '../presets/layouts.js';

const require = createRequire(import.meta.url);

function computeFileSha256(filePath) {
  return new Promise((resolve, reject) => {
    const hash = crypto.createHash('sha256');
    const stream = fs.createReadStream(filePath);
    stream.on('data', chunk => hash.update(chunk));
    stream.on('end', () => resolve(hash.digest('hex')));
    stream.on('error', reject);
  });
}

function validateIntOption(value, fallback, name, { min = 1, max = Infinity } = {}) {
  if (value === null || value === undefined || value === '') return fallback;
  const n = Number(value);
  if (!Number.isInteger(n) || n < min || n > max) {
    throw new Error(`渲染参数 ${name} 必须为 [${min}, ${max === Infinity ? '+∞' : max}] 范围内的整数，当前值: ${value}`);
  }
  return n;
}

export async function renderProject4K(projectDir, {
  outFile = null,
  workers = null,
  chunkFrames = null,
  quality = 97,
  crf = 19,
  maxFrames = null,
  chromePath = null,
  allowSoftwareWebGL = false,
  keepTemp = false
} = {}) {
  const absProject = path.resolve(projectDir);
  const configPath = path.join(absProject, 'project.config.json');
  const timelinePath = path.join(absProject, 'audio', 'timeline.json');
  if (!fs.existsSync(configPath)) throw new Error(`缺少项目配置: ${configPath}`);
  if (!fs.existsSync(timelinePath)) throw new Error(`缺少时间轴文件: ${timelinePath}`);

  const config = JSON.parse(fs.readFileSync(configPath, 'utf8'));
  const timeline = JSON.parse(fs.readFileSync(timelinePath, 'utf8'));
  const layout = getLayoutPreset(config.aspect || timeline.aspect || '16:9');
  const sys = getSystemProfile();

  const ffmpeg = resolveFfmpeg();
  const ffprobe = resolveFfprobe();
  const chrome = resolveChromeExecutable(chromePath);
  if (!ffmpeg.path || !ffprobe.path) throw new Error('未检测到可用 FFmpeg / FFprobe，请先运行 studio doctor');
  if (!chrome.path) throw new Error('未检测到可用 Chrome / Chromium，请先运行 studio doctor');

  const ffmpegInfo = getFfmpegInfo(ffmpeg.path);
  const FPS = Number(timeline.fps || 24);
  const fullFrames = Number(timeline.totalFrames);
  const parsedMaxFrames = validateIntOption(maxFrames, null, 'maxFrames', { min: 12 });
  const parsedCrf = validateIntOption(crf, 19, 'crf', { min: 0, max: 51 });
  const TOTAL_FRAMES = parsedMaxFrames ? Math.min(fullFrames, parsedMaxFrames) : fullFrames;
  const isTrimmedSmoke = TOTAL_FRAMES < fullFrames;
  const expectedDuration = Number((TOTAL_FRAMES / FPS).toFixed(3));

  const WORKERS = validateIntOption(workers ?? process.env.RENDER_WORKERS, sys.recommendedWorkers, 'workers', { min: 1, max: 16 });
  const CHUNK_FRAMES = validateIntOption(chunkFrames ?? process.env.RENDER_CHUNK_FRAMES, sys.recommendedChunkFrames, 'chunkFrames', { min: 24, max: 6000 });
  const RUN_ID = `cps_${process.pid}_${Date.now()}`;

  const audioWav = path.join(absProject, timeline.audioWav || 'audio/master-audio.wav');
  if (!fs.existsSync(audioWav)) {
    throw new Error(`缺少母带音轨: ${audioWav}（请先执行 tts 命令）`);
  }

  const outDir = path.join(absProject, 'output');
  fs.mkdirSync(outDir, { recursive: true });
  const defaultOutName = `${(config.slug || path.basename(absProject))}-4K-${layout.aspect.replace(':', 'x')}.mp4`;
  const finalMp4 = outFile ? path.resolve(outFile) : path.join(outDir, defaultOutName);
  fs.mkdirSync(path.dirname(finalMp4), { recursive: true });

  const tmpWs = createTempWorkspace(`render_${layout.aspect.replace(':', 'x')}`);
  const TMP_DIR = tmpWs.dir;
  const srv = await startStudioServer(absProject);
  const memMon = createMemoryMonitor(RUN_ID);
  const { chromium } = require('playwright-core');

  console.log(`=== cinema-promo-studio 4K ${layout.aspect} (${layout.outputWidth}x${layout.outputHeight} @ ${FPS}fps CFR) ===`);
  console.log(`OS: ${sys.platform}/${sys.arch} | RAM: ${sys.totalRamGB}GB (${sys.freeRamGB}GB free) | Workers=${WORKERS} | Chunk=${CHUNK_FRAMES}f | Frames=${TOTAL_FRAMES}${isTrimmedSmoke ? ' (SMOKE)' : ''}`);
  console.log(`Browser: ${chrome.path} (${chrome.source}) | FFmpeg: ${ffmpegInfo.raw}`);

  const wallStart = Date.now();
  let globalDone = 0;
  const activeFfmpegPids = new Set();

  async function renderChunk(chunk) {
    const count = chunk.end - chunk.start;
    const profileDir = path.join(TMP_DIR, `profile_${RUN_ID}_c${chunk.id}`);
    fs.mkdirSync(profileDir, { recursive: true });

    const context = await chromium.launchPersistentContext(profileDir, {
      executablePath: chrome.path,
      headless: true,
      viewport: { width: layout.stageW, height: layout.stageH },
      deviceScaleFactor: layout.dpr,
      args: getChromiumLaunchArgs({ allowSoftwareWebGL })
    });

    const cfrArgs = getCfrArgs(ffmpegInfo, FPS);
    const ff = spawn(ffmpeg.path, [
      '-hide_banner', '-nostdin', '-loglevel', 'error', '-y',
      '-thread_queue_size', '4',
      '-f', 'image2pipe', '-vcodec', 'mjpeg', '-framerate', String(FPS), '-i', 'pipe:0',
      '-an',
      '-vf', 'scale=in_color_matrix=bt601:in_range=full:out_color_matrix=bt709:out_range=tv:flags=accurate_rnd+full_chroma_int',
      '-c:v', 'libx264',
      '-preset', 'medium',
      '-tune', 'film',
      '-crf', String(parsedCrf),
      '-maxrate', '32M',
      '-bufsize', '64M',
      '-pix_fmt', 'yuv420p',
      '-profile:v', 'high',
      '-level:v', '5.1',
      '-colorspace', 'bt709',
      '-color_primaries', 'bt709',
      '-color_trc', 'bt709',
      '-color_range', 'tv',
      '-x264-params', 'aq-mode=3:aq-strength=0.80:deblock=-1,-1:rc-lookahead=18:ref=3:bframes=3:threads=4:lookahead-threads=1',
      ...cfrArgs,
      '-video_track_timescale', String(FPS * 1000),
      '-g', String(FPS * 2),
      '-movflags', '+faststart',
      chunk.file
    ], { stdio: ['pipe', 'ignore', 'pipe'] });

    if (ff.pid) activeFfmpegPids.add(ff.pid);
    let ffErr = '';
    let stdinErr = null;
    ff.stderr.on('data', d => { ffErr += d.toString(); });
    ff.stdin.on('error', err => { stdinErr = err; });
    const ffClosed = once(ff, 'close');

    try {
      const page = context.pages()[0] || await context.newPage();
      const pageErrors = [];
      page.on('pageerror', e => pageErrors.push(e.message));

      await page.goto(srv.indexUrl, { waitUntil: 'networkidle' });
      await page.waitForFunction(() => window.__ENGINE_READY__ === true || window.__ENGINE_ERROR__, { timeout: 25000 });
      const bootErr = await page.evaluate(() => window.__ENGINE_ERROR__ || null);
      if (bootErr) {
        const swHint = (!allowSoftwareWebGL && /webgl2/i.test(bootErr))
          ? '\n  提示：若当前环境无硬件 GPU（如无头服务器或虚拟化环境），可追加 --allow-sw-webgl 降级至软件渲染。'
          : '';
        throw new Error(`Chunk ${chunk.id} boot error: ${bootErr}${swHint}`);
      }

      const cdp = await page.context().newCDPSession(page);
      await cdp.send('Emulation.setDeviceMetricsOverride', {
        width: layout.stageW,
        height: layout.stageH,
        deviceScaleFactor: layout.dpr,
        mobile: false
      });

      const sampleStep = Math.max(24, Math.min(150, Math.floor(count / 2)));
      for (let f = chunk.start; f < chunk.end; f++) {
        if (stdinErr || ff.exitCode !== null) {
          throw new Error(`Chunk ${chunk.id} FFmpeg 提前退出 (code=${ff.exitCode}): ${ffErr || stdinErr?.message || 'pipe closed'}`);
        }
        const tSec = f / FPS;
        await page.evaluate(({ t, idx }) => window.renderAt(t, idx), { t: tSec, idx: f });
        const shot = await cdp.send('Page.captureScreenshot', {
          format: 'jpeg',
          quality,
          fromSurface: true,
          captureBeyondViewport: false
        });
        const buf = Buffer.from(shot.data, 'base64');
        if (!ff.stdin.write(buf)) {
          await once(ff.stdin, 'drain');
        }
        globalDone++;
        const localDone = f - chunk.start + 1;
        if (localDone % sampleStep === 0 || f === chunk.end - 1) {
          const elapsed = (Date.now() - wallStart) / 1000;
          const rate = globalDone / Math.max(0.1, elapsed);
          const eta = (TOTAL_FRAMES - globalDone) / Math.max(0.1, rate);
          const m = memMon.sample({ frame: f, ffmpegPids: activeFfmpegPids });
          console.log(
            `  [C${chunk.id}] ${localDone}/${count} | Global ${globalDone}/${TOTAL_FRAMES} (${(globalDone / TOTAL_FRAMES * 100).toFixed(1)}%) | ` +
            `${rate.toFixed(1)} fps | ETA ${eta.toFixed(0)}s | PipelineRAM=${m.pipelineMB}MB FreeRAM=${m.freeGB}GB`
          );
        }
      }

      if (pageErrors.length) throw new Error(`Chunk ${chunk.id} page errors: ${pageErrors.join('; ')}`);

      ff.stdin.end();
      const [code] = await ffClosed;
      if (code !== 0) throw new Error(`Chunk ${chunk.id} FFmpeg failed (${code}): ${ffErr}`);
    } finally {
      if (ff.pid) activeFfmpegPids.delete(ff.pid);
      if (ff.exitCode === null) {
        try { ff.kill(); } catch {}
      }
      try { await context.close(); } catch {}
      try { fs.rmSync(profileDir, { recursive: true, force: true }); } catch {}
    }
  }

  const chunks = [];
  for (let s = 0, id = 0; s < TOTAL_FRAMES; s += CHUNK_FRAMES, id++) {
    const e = Math.min(TOTAL_FRAMES, s + CHUNK_FRAMES);
    chunks.push({ id, start: s, end: e, file: path.join(TMP_DIR, `seg_${id}.mp4`) });
  }

  try {
    let nextIdx = 0;
    const workerLoop = async () => {
      while (nextIdx < chunks.length) {
        const c = chunks[nextIdx++];
        await renderChunk(c);
      }
    };
    await Promise.all(Array.from({ length: Math.min(WORKERS, chunks.length) }, () => workerLoop()));

    // 若为短时长冒烟渲染，将音频精确裁剪至目标视频时长以严格校验音画同步
    let muxAudio = audioWav;
    if (isTrimmedSmoke) {
      muxAudio = path.join(TMP_DIR, 'smoke_audio.wav');
      execFileSync(ffmpeg.path, [
        '-hide_banner', '-loglevel', 'error', '-y',
        '-i', audioWav, '-t', expectedDuration.toFixed(3),
        '-ar', '48000', '-ac', '2', '-c:a', 'pcm_s16le', muxAudio
      ]);
    }

    const concatFile = path.join(TMP_DIR, 'segments.txt');
    fs.writeFileSync(concatFile, formatFfmpegConcatList(chunks.map(c => c.file)), 'utf8');

    console.log('\n[MUX] 无损直拼 MP4 分段（保留 B-frame CTTS）+ 封装 48kHz 立体声 AAC + faststart...');
    execFileSync(ffmpeg.path, [
      '-hide_banner', '-loglevel', 'error', '-y',
      '-f', 'concat', '-safe', '0', '-i', concatFile,
      '-i', muxAudio,
      '-map', '0:v:0', '-map', '1:a:0',
      '-c:v', 'copy',
      '-c:a', 'aac', '-b:a', '256k', '-ar', '48000', '-ac', '2',
      '-movflags', '+faststart',
      finalMp4
    ]);

    // 全项硬断言校验（流式计算 SHA-256，避免大体积 4K 成片整文件读入内存）
    const probe = probeMedia(ffprobe.path, finalMp4);
    const vStream = probe.streams.find(s => s.codec_type === 'video');
    const aStream = probe.streams.find(s => s.codec_type === 'audio');
    const pktStats = auditVideoPackets(ffprobe.path, finalMp4);
    const decAudit = auditBitstreamDecode(ffmpeg.path, finalMp4);
    const vol = detectVolume(ffmpeg.path, finalMp4);
    const smokeWindowInsideLeadIn = isTrimmedSmoke && expectedDuration <= (Number(config.leadInSec ?? 0.7) + 0.6);
    const masterVol = smokeWindowInsideLeadIn ? detectVolume(ffmpeg.path, audioWav) : null;
    const sha256 = await computeFileSha256(finalMp4);

    const summary = {
      file: finalMp4,
      sha256,
      smokeMode: isTrimmedSmoke,
      aspect: layout.aspect,
      sizeMB: Number((Number(probe.format.size) / 1024 / 1024).toFixed(2)),
      durationSec: Number(Number(probe.format.duration).toFixed(3)),
      video: {
        codec: vStream.codec_name,
        profile: vStream.profile,
        level: vStream.level,
        width: vStream.width,
        height: vStream.height,
        r_frame_rate: vStream.r_frame_rate,
        avg_frame_rate: vStream.avg_frame_rate,
        avg_fps_float: Number(parseFrameRate(vStream.avg_frame_rate).toFixed(4)),
        pix_fmt: vStream.pix_fmt,
        color_space: vStream.color_space || null,
        color_primaries: vStream.color_primaries || null,
        color_transfer: vStream.color_transfer || null,
        color_range: vStream.color_range || null,
        has_b_frames: vStream.has_b_frames,
        nb_frames: Number(vStream.nb_frames),
        durationSec: Number(Number(vStream.duration).toFixed(3)),
        discardPackets: pktStats.discardPackets,
        nonMonoDts: pktStats.nonMonoDts,
        cttsActivePackets: pktStats.cttsActivePackets,
        decodeWarnings: decAudit.warnings || null,
        bitrateMbps: Number((Number(vStream.bit_rate) / 1e6).toFixed(2))
      },
      audio: {
        codec: aStream.codec_name,
        sample_rate: Number(aStream.sample_rate),
        channels: aStream.channels,
        durationSec: Number(Number(aStream.duration).toFixed(3)),
        bitrateKbps: Number((Number(aStream.bit_rate) / 1e3).toFixed(0)),
        mean_volume_dB: vol.mean_volume_dB,
        max_volume_dB: vol.max_volume_dB,
        ...(masterVol ? { master_mean_volume_dB: masterVol.mean_volume_dB, master_max_volume_dB: masterVol.max_volume_dB } : {})
      },
      memoryTelemetry: memMon.getSummary({
        workers: WORKERS,
        chunkFrames: CHUNK_FRAMES,
        platform: sys.platform,
        arch: sys.arch
      }),
      wallTimeSec: Number(((Date.now() - wallStart) / 1000).toFixed(1))
    };

    // 严格交付硬断言
    if (summary.video.width !== layout.outputWidth || summary.video.height !== layout.outputHeight) {
      throw new Error(`分辨率不符: ${summary.video.width}x${summary.video.height} != ${layout.outputWidth}x${layout.outputHeight}`);
    }
    if (summary.video.r_frame_rate !== `${FPS}/1` || Math.abs(summary.video.avg_fps_float - FPS) > 0.02) {
      throw new Error(`CFR 帧率不符: r=${summary.video.r_frame_rate}, avg=${summary.video.avg_frame_rate}`);
    }
    if (summary.video.pix_fmt !== 'yuv420p' || summary.video.codec !== 'h264') {
      throw new Error(`编码格式异常: ${summary.video.codec} ${summary.video.pix_fmt}`);
    }
    if (summary.video.color_space !== 'bt709' || summary.video.color_primaries !== 'bt709' ||
        summary.video.color_transfer !== 'bt709' || summary.video.color_range !== 'tv') {
      throw new Error(`BT.709 色彩标签异常: ${JSON.stringify(summary.video)}`);
    }
    if (summary.video.nb_frames !== TOTAL_FRAMES) {
      throw new Error(`精确帧数不符: ${summary.video.nb_frames} != ${TOTAL_FRAMES}`);
    }
    if (summary.video.discardPackets !== 0 || summary.video.nonMonoDts !== 0) {
      throw new Error(`视频包时间戳异常: discard=${summary.video.discardPackets}, nonMonoDts=${summary.video.nonMonoDts}`);
    }
    if (summary.video.has_b_frames > 0 && TOTAL_FRAMES >= 24 && summary.video.cttsActivePackets < TOTAL_FRAMES * 0.4) {
      throw new Error(`B-frame CTTS 偏移丢失: cttsActivePackets=${summary.video.cttsActivePackets}`);
    }
    if (decAudit.status !== 0 || decAudit.warnings) {
      throw new Error(`全流解码校验出现警告/错误:\n${decAudit.warnings}`);
    }
    if (Math.abs(summary.video.durationSec - expectedDuration) > 0.05) {
      throw new Error(`视频流时长偏差: ${summary.video.durationSec}s vs ${expectedDuration}s`);
    }
    if (!isTrimmedSmoke && Math.abs(summary.durationSec - timeline.totalDuration) > 0.25) {
      throw new Error(`成品总时长偏差: ${summary.durationSec}s vs ${timeline.totalDuration}s`);
    }
    if (Math.abs(summary.durationSec - summary.audio.durationSec) > 0.25) {
      throw new Error(`音画不同步: video=${summary.durationSec}s vs audio=${summary.audio.durationSec}s`);
    }
    if (!aStream || summary.audio.codec !== 'aac' || summary.audio.sample_rate !== 48000 || summary.audio.channels !== 2) {
      throw new Error(`音频流规格异常: ${JSON.stringify(summary.audio)}`);
    }
    const effectiveMeanDb = smokeWindowInsideLeadIn
      ? (masterVol?.mean_volume_dB ?? vol.mean_volume_dB)
      : summary.audio.mean_volume_dB;
    if (effectiveMeanDb === null || effectiveMeanDb < -40) {
      throw new Error(`音轨电平异常（疑似静音）: ${effectiveMeanDb} dB`);
    }

    const probeOutPath = path.join(path.dirname(finalMp4), 'master-probe.json');
    fs.writeFileSync(probeOutPath, JSON.stringify(summary, null, 2), 'utf8');
    console.log('\n[PASS] 全项 4K 影院级硬断言校验通过！');
    console.log(`  文件: ${finalMp4} (${summary.sizeMB} MB, ${summary.durationSec}s, ${summary.video.bitrateMbps} Mbps)`);
    console.log(`  内存遥测: PeakPipeline=${summary.memoryTelemetry.peakRenderPipelineMB}MB | MinFree=${summary.memoryTelemetry.minFreeSystemGB}GB`);
    return summary;
  } finally {
    await srv.close();
    if (!keepTemp) tmpWs.cleanup();
  }
}
