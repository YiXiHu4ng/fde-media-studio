/**
 * 跨平台 Edge TTS 配音合成 + 声学停顿对齐字幕时间轴 + 48kHz 立体声影院混音
 * - 支持 zh-CN-YunyangNeural 等任意可配置音色
 * - 内置可扩展多音字/缩写词典，严格保证字幕与原稿 100% 逐字一致
 * - 指数退避网络重试 + 环境变量可选代理
 * - FFmpeg silencedetect 吸附真实声学停顿生成 timeline.json
 */
import crypto from 'node:crypto';
import fs from 'node:fs';
import path from 'node:path';
import { execFileSync } from 'node:child_process';
import { createRequire } from 'node:module';
import {
  getProxyUrl,
  resolveFfmpeg,
  resolveFfprobe
} from './platform.mjs';
import {
  detectAllPauses,
  detectLeadingSilenceSec,
  formatFfmpegConcatList,
  getDurationSec,
  getFfmpegInfo
} from './ffmpeg.mjs';
import {
  applyPronunciationDict,
  verifySubtitlesMatchNarration
} from './pronunciation.mjs';
import { getLayoutPreset } from '../presets/layouts.js';

const require = createRequire(import.meta.url);

export function stripPunct(str) {
  return String(str || '').replace(/[\s，。、；：！？「」『』""''（）()\-—·,.!?;:]/g, '').toLowerCase();
}

/**
 * 结合 Edge TTS 逐词时间戳 + silencedetect 真实声学停顿，精确对齐每一行字幕。
 * 若传入 alignLines（与 subtitleLines 等长的发音词典展开文本），则用 alignLines 精准匹配 TTS 词序列，
 * 同时保证返回的展示字幕 100% 逐字保留原始 subtitleLines。
 */
export function alignSubtitlesFromBoundaries(
  subtitleLines,
  words,
  leadTrimSec,
  speechStart,
  speechDur,
  segPauses = [],
  { alignLines = null } = {}
) {
  const charTimes = [];
  for (const w of words || []) {
    const clean = stripPunct(w.text);
    if (!clean.length) continue;
    const s = Math.max(0, w.offsetSec - leadTrimSec);
    const e = Math.min(speechDur, Math.max(s + 0.02, w.offsetSec + w.durationSec - leadTrimSec));
    for (let i = 0; i < clean.length; i++) {
      const f0 = i / clean.length;
      const f1 = (i + 1) / clean.length;
      charTimes.push({
        ch: clean[i],
        start: s + (e - s) * f0,
        end: s + (e - s) * f1
      });
    }
  }

  const matchLines = Array.isArray(alignLines) && alignLines.length === subtitleLines.length
    ? alignLines
    : subtitleLines;

  let cursorIdx = 0;
  const spans = [];
  for (let li = 0; li < subtitleLines.length; li++) {
    const cleanLine = stripPunct(matchLines[li]);
    const startIdx = cursorIdx;
    let endIdx = Math.min(charTimes.length - 1, startIdx + Math.max(1, cleanLine.length) - 1);

    if (startIdx < charTimes.length && cleanLine.length > 0) {
      let matched = 0;
      let scan = startIdx;
      for (const ch of cleanLine) {
        let found = -1;
        for (let k = scan; k < Math.min(charTimes.length, scan + 12); k++) {
          if (charTimes[k].ch === ch) {
            found = k;
            break;
          }
        }
        if (found !== -1) {
          scan = found + 1;
          matched++;
        }
      }
      if (matched >= Math.floor(cleanLine.length * 0.7)) {
        endIdx = Math.max(startIdx, scan - 1);
      }
    }

    const relStart = startIdx < charTimes.length
      ? charTimes[startIdx].start
      : (li / Math.max(1, subtitleLines.length)) * speechDur;
    const relEnd = endIdx >= 0 && endIdx < charTimes.length
      ? charTimes[endIdx].end
      : ((li + 1) / Math.max(1, subtitleLines.length)) * speechDur;
    spans.push({ relStart, relEnd, text: subtitleLines[li] });
    cursorIdx = Math.min(charTimes.length, endIdx + 1);
  }

  // 将相邻字幕切换点吸附到距离 <0.22s 的真实声学停顿中点
  const cutPoints = [0];
  for (let i = 0; i < spans.length - 1; i++) {
    const wbMid = (spans[i].relEnd + spans[i + 1].relStart) * 0.5;
    let chosen = wbMid;
    if (segPauses && segPauses.length > 0) {
      let best = null;
      let bestDist = Infinity;
      for (const p of segPauses) {
        if (p.mid <= 0.15 || p.mid >= speechDur - 0.15) continue;
        const d = Math.abs(p.mid - wbMid);
        if (d < bestDist) {
          bestDist = d;
          best = p;
        }
      }
      if (best && bestDist < 0.22) {
        chosen = best.mid;
      }
    }
    const minPrev = cutPoints[cutPoints.length - 1] + 0.20;
    const maxNext = Math.max(minPrev, speechDur - 0.20 * (spans.length - 1 - i));
    cutPoints.push(Math.min(maxNext, Math.max(minPrev, chosen)));
  }
  cutPoints.push(speechDur);

  return spans.map((sp, i) => {
    const sRel = cutPoints[i];
    const eRel = cutPoints[i + 1];
    return {
      start: Number((speechStart + Math.max(0, sRel)).toFixed(3)),
      end: Number((speechStart + Math.min(speechDur, Math.max(sRel + 0.20, eRel))).toFixed(3)),
      text: sp.text
    };
  });
}

/**
 * 带重试的 Edge TTS 合成（返回逐词 wordBoundary）
 */
export async function synthesizeWithBoundaries(text, outMp3, outMeta, {
  voice = 'zh-CN-YunyangNeural',
  proxyUrl = null,
  retries = 8,
  timeoutMs = 35000
} = {}) {
  const { MsEdgeTTS, OUTPUT_FORMAT } = require('msedge-tts');
  const { HttpsProxyAgent } = require('https-proxy-agent');

  let lastErr = null;
  for (let attempt = 1; attempt <= retries; attempt++) {
    let tts = null;
    let timer = null;
    try {
      const opts = {};
      if (proxyUrl) {
        opts.agent = new HttpsProxyAgent(proxyUrl);
      }
      tts = new MsEdgeTTS(opts);
      const timeoutP = new Promise((_, rej) => {
        timer = setTimeout(() => {
          try { tts?.close(); } catch {}
          rej(new Error(`Edge TTS 合成超时 (${Math.round(timeoutMs / 1000)}s)`));
        }, timeoutMs);
        timer.unref?.();
      });

      const workP = (async () => {
        await tts.setMetadata(voice, OUTPUT_FORMAT.AUDIO_24KHZ_96KBITRATE_MONO_MP3, {
          wordBoundaryEnabled: true
        });
        const { audioStream, metadataStream } = tts.toStream(text);
        const bufs = [];
        const words = [];

        if (metadataStream) {
          metadataStream.on('data', d => {
            try {
              const parsed = JSON.parse(d.toString());
              for (const item of parsed.Metadata || []) {
                if (item.Type === 'WordBoundary' && item.Data?.text?.Text) {
                  words.push({
                    text: item.Data.text.Text,
                    offsetSec: item.Data.Offset / 1e7,
                    durationSec: item.Data.Duration / 1e7
                  });
                }
              }
            } catch {}
          });
        }

        for await (const chunk of audioStream) bufs.push(chunk);
        return { bufs, words };
      })();

      const { bufs, words } = await Promise.race([workP, timeoutP]);
      if (timer) clearTimeout(timer);
      tts.close();

      const buf = Buffer.concat(bufs);
      if (buf.length < 1000) throw new Error('Edge TTS 返回空音频流');
      if (words.length < 1) throw new Error(`WordBoundary 时间戳缺失 (${words.length})`);

      fs.writeFileSync(outMp3, buf);
      fs.writeFileSync(outMeta, JSON.stringify(words, null, 2), 'utf8');
      return words;
    } catch (err) {
      if (timer) clearTimeout(timer);
      lastErr = err;
      try { tts?.close(); } catch {}
      console.log(`  [TTS] retry ${attempt}/${retries} due to: ${err.message}`);
      if (attempt < retries) {
        await new Promise(r => setTimeout(r, 900 * attempt));
      }
    }
  }
  throw lastErr;
}

function makeSilenceWav(ffmpegPath, sec, outFile) {
  execFileSync(ffmpegPath, [
    '-hide_banner', '-loglevel', 'error', '-y',
    '-f', 'lavfi', '-i', 'anullsrc=r=48000:cl=mono',
    '-t', Math.max(0.02, sec).toFixed(3),
    '-c:a', 'pcm_s16le', outFile
  ]);
}

/**
 * 合成整部宣传片配音 + 可选深空铺底 + 精确声学对齐 timeline.json
 */
export async function buildProjectAudio(projectDir, {
  configPath = null,
  force = false,
  keepSegs = false,
  proxy = null,
  voiceOverride = null,
  noBed = false
} = {}) {
  const absProject = path.resolve(projectDir);
  const cfgPath = configPath ? path.resolve(configPath) : path.join(absProject, 'project.config.json');
  if (!fs.existsSync(cfgPath)) {
    throw new Error(`项目配置不存在: ${cfgPath}`);
  }
  const config = JSON.parse(fs.readFileSync(cfgPath, 'utf8'));
  const acts = config.acts || [];
  if (!acts.length) {
    throw new Error('project.config.json 中缺少 acts 数组');
  }

  // 先严格校验字幕与原稿 100% 逐字一致，避免浪费 TTS 请求
  for (const act of acts) {
    const subLines = act.subtitleLines || [act.text];
    const check = verifySubtitlesMatchNarration(act.text, subLines);
    if (!check.ok) {
      throw new Error(`Act ${act.id} 字幕与口播原文不一致！\n  原文: ${check.expected}\n  字幕: ${check.actual}`);
    }
  }

  const ffmpeg = resolveFfmpeg();
  const ffprobe = resolveFfprobe();
  if (!ffmpeg.path || !ffprobe.path) {
    throw new Error('未检测到可用的 FFmpeg / FFprobe，请先运行 studio doctor 检查环境。');
  }

  const layout = getLayoutPreset(config.aspect || '16:9');
  const ffmpegInfo = getFfmpegInfo(ffmpeg.path);
  const fps = Number(config.fps || 24);
  const voice = voiceOverride || config.voice || 'zh-CN-YunyangNeural';
  const leadInSec = Math.max(0, Number(config.leadInSec ?? 0.70));
  const proxyUrl = getProxyUrl(proxy || config.ttsProxy || null);
  const audioDir = path.join(absProject, 'audio');
  fs.mkdirSync(audioDir, { recursive: true });

  const segDir = path.join(audioDir, '.tts-cache');
  fs.mkdirSync(segDir, { recursive: true });
  let succeeded = false;

  try {
    console.log(`[TTS] Project=${config.title || path.basename(absProject)} | Voice=${voice} | Acts=${acts.length} | Proxy=${proxyUrl || 'direct'}`);
    const concatFiles = [];
    if (leadInSec > 0) {
      const leadWav = path.join(segDir, '00_lead.wav');
      makeSilenceWav(ffmpeg.path, leadInSec, leadWav);
      concatFiles.push(leadWav);
    }

    let cursor = leadInSec;
    const timelineActs = [];
    const pronunciationLog = [];

    for (const act of acts) {
      const subLines = act.subtitleLines || [act.text];
      const padAfter = Number(act.padAfter ?? (act.id === acts[acts.length - 1].id ? 2.0 : 0.85));
      const useDefaults = config.useDefaultPronunciationDict !== false;
      const customDict = config.pronunciationDict || {};
      const { ttsText: autoTtsText, appliedRules } = applyPronunciationDict(
        act.text,
        customDict,
        { useDefaults }
      );
      const effectiveTtsText = act.ttsText || autoTtsText;
      const alignLines = act.ttsText
        ? null
        : subLines.map(ln => applyPronunciationDict(ln, customDict, { useDefaults }).ttsText);
      if (appliedRules.length || act.ttsText) {
        pronunciationLog.push({
          actId: act.id,
          rules: act.ttsText ? [{ customTtsText: true }] : appliedRules
        });
      }

      const idStr = String(act.id).padStart(2, '0');
      const sig = crypto.createHash('sha1').update(`${voice}\0${effectiveTtsText}`).digest('hex').slice(0, 10);
      const segMp3 = path.join(segDir, `act_${idStr}_${sig}.mp3`);
      const segMeta = path.join(segDir, `act_${idStr}_${sig}.meta.json`);
      const segWav = path.join(segDir, `act_${idStr}_${sig}.wav`);
      const padWav = path.join(segDir, `pad_${idStr}_${sig}.wav`);

      let words;
      if (!fs.existsSync(segMp3) || !fs.existsSync(segMeta) || force) {
        words = await synthesizeWithBoundaries(effectiveTtsText, segMp3, segMeta, {
          voice,
          proxyUrl
        });
      } else {
        words = JSON.parse(fs.readFileSync(segMeta, 'utf8'));
      }

      const leadSil = detectLeadingSilenceSec(ffmpeg.path, segMp3);
      execFileSync(ffmpeg.path, [
        '-hide_banner', '-loglevel', 'error', '-y',
        '-i', segMp3,
        '-af', 'silenceremove=start_periods=1:start_silence=0.04:start_threshold=-45dB,areverse,silenceremove=start_periods=1:start_silence=0.04:start_threshold=-45dB,areverse',
        '-ar', '48000', '-ac', '1', '-c:a', 'pcm_s16le', segWav
      ]);

      const speechDur = getDurationSec(ffprobe.path, segWav);
      const segPauses = detectAllPauses(ffmpeg.path, segWav);
      const start = Number(cursor.toFixed(3));
      const speechEnd = Number((cursor + speechDur).toFixed(3));
      const end = Number((cursor + speechDur + padAfter).toFixed(3));
      const leadTrimSec = Math.max(0, leadSil - 0.04);

      const timedSubs = alignSubtitlesFromBoundaries(subLines, words, leadTrimSec, start, speechDur, segPauses, { alignLines });
      const actStart = act.id === acts[0].id ? 0 : start;

      timelineActs.push({
        id: act.id,
        key: act.key || `act_${act.id}`,
        label: act.label || `第 ${act.id} 幕`,
        shortLabel: act.shortLabel || `${idStr} ${act.key || ''}`.trim(),
        layout: act.layout || 'full',
        accent: act.accent || null,
        actStart,
        speechStart: start,
        speechEnd,
        end,
        duration: Number((end - actStart).toFixed(3)),
        text: act.text,
        subtitles: timedSubs
      });

      makeSilenceWav(ffmpeg.path, padAfter, padWav);
      concatFiles.push(segWav, padWav);
      cursor += speechDur + padAfter;
      console.log(`  [Act ${idStr}] ${start.toFixed(2)}s -> ${end.toFixed(2)}s (speech ${speechDur.toFixed(2)}s, pauses=${segPauses.length}) | ${act.label || act.key}`);
    }

    // 拼接 48kHz 人声轨并做影院响度标准 -16 LUFS 润色
    const listPath = path.join(segDir, 'concat.txt');
    fs.writeFileSync(listPath, formatFfmpegConcatList(concatFiles), 'utf8');

    const voiceRawWav = path.join(segDir, 'voice_raw.wav');
    const voiceNormWav = path.join(audioDir, 'narration-voice.wav');
    const finalMasterWav = path.join(audioDir, 'master-audio.wav');
    const finalMasterMp3 = path.join(audioDir, 'master-audio.mp3');
    const finalMasterM4a = path.join(audioDir, 'master-audio.m4a');

    execFileSync(ffmpeg.path, [
      '-hide_banner', '-loglevel', 'error', '-y',
      '-f', 'concat', '-safe', '0', '-i', listPath,
      '-c:a', 'pcm_s16le', voiceRawWav
    ]);

    execFileSync(ffmpeg.path, [
      '-hide_banner', '-loglevel', 'error', '-y',
      '-i', voiceRawWav,
      '-af', 'highpass=f=75,equalizer=f=3200:t=q:w=1.4:g=1.2,loudnorm=I=-16:TP=-1.5:LRA=9',
      '-ar', '48000', '-ac', '2', '-c:a', 'pcm_s16le', voiceNormWav
    ]);

    const totalDuration = Number(getDurationSec(ffprobe.path, voiceNormWav).toFixed(3));
    const bedEnabled = !noBed && (config.ambientBed === undefined ? true : Boolean(config.ambientBed?.enabled ?? config.ambientBed));
    const bedVolDb = Number(config.ambientBed?.volumeDb ?? -22);

    if (bedEnabled) {
      const bedWav = path.join(segDir, 'ambient_bed.wav');
      const fadeOutDur = Math.min(3.0, Math.max(0.6, totalDuration * 0.15));
      const fadeOutStart = Math.max(0, totalDuration - fadeOutDur - 0.15).toFixed(3);
      const bedExpr = [
        '0.22*sin(2*PI*73.416*t)*(0.75+0.25*sin(2*PI*0.045*t))',
        '0.16*sin(2*PI*110.00*t)*(0.72+0.28*sin(2*PI*0.062*t+1.1))',
        '0.11*sin(2*PI*146.83*t)*(0.68+0.32*sin(2*PI*0.038*t+2.2))',
        '0.07*sin(2*PI*220.00*t)*(0.65+0.35*sin(2*PI*0.053*t+0.7))',
        '0.045*sin(2*PI*293.66*t)*(0.55+0.45*sin(2*PI*0.029*t+3.1))',
        '0.025*sin(2*PI*329.63*t)*(0.50+0.50*sin(2*PI*0.041*t+1.9))'
      ].join('+');

      execFileSync(ffmpeg.path, [
        '-hide_banner', '-loglevel', 'error', '-y',
        '-f', 'lavfi',
        '-i', `aevalsrc=exprs='${bedExpr}|${bedExpr.replace(/0\.062/g, '0.067').replace(/0\.038/g, '0.042')}':s=48000:d=${totalDuration.toFixed(3)}`,
        '-af', `lowpass=f=680,highpass=f=45,afade=t=in:st=0:d=${Math.min(1.6, totalDuration * 0.2).toFixed(2)},afade=t=out:st=${fadeOutStart}:d=${fadeOutDur.toFixed(2)},volume=${bedVolDb}dB`,
        '-ar', '48000', '-ac', '2', '-c:a', 'pcm_s16le', bedWav
      ]);

      execFileSync(ffmpeg.path, [
        '-hide_banner', '-loglevel', 'error', '-y',
        '-i', voiceNormWav,
        '-i', bedWav,
        '-filter_complex',
        '[1:a][0:a]sidechaincompress=threshold=0.03:ratio=3:attack=40:release=450[bed_ducked];[0:a][bed_ducked]amix=inputs=2:duration=first,volume=2.0,alimiter=limit=0.92[out]',
        '-map', '[out]',
        '-ar', '48000', '-ac', '2', '-c:a', 'pcm_s16le', finalMasterWav
      ]);
    } else {
      fs.copyFileSync(voiceNormWav, finalMasterWav);
    }

    let audioPreviewRel = 'audio/master-audio.mp3';
    if (ffmpegInfo.hasMp3) {
      execFileSync(ffmpeg.path, [
        '-hide_banner', '-loglevel', 'error', '-y',
        '-i', finalMasterWav,
        '-c:a', 'libmp3lame', '-b:a', '256k',
        finalMasterMp3
      ]);
    } else {
      console.warn('[TTS][WARN] 当前 FFmpeg 未内置 libmp3lame，自动导出 256kbps AAC 样音: audio/master-audio.m4a');
      execFileSync(ffmpeg.path, [
        '-hide_banner', '-loglevel', 'error', '-y',
        '-i', finalMasterWav,
        '-c:a', 'aac', '-b:a', '256k', '-ar', '48000', '-ac', '2',
        finalMasterM4a
      ]);
      audioPreviewRel = 'audio/master-audio.m4a';
    }

    const timeline = {
      title: config.title || path.basename(absProject),
      aspect: layout.aspect,
      voice,
      fps,
      width: layout.outputWidth,
      height: layout.outputHeight,
      totalDuration,
      totalFrames: Math.ceil(totalDuration * fps),
      ambientBed: bedEnabled,
      audioWav: 'audio/master-audio.wav',
      audioMp3: audioPreviewRel,
      voiceOnlyWav: 'audio/narration-voice.wav',
      pronunciationApplied: pronunciationLog,
      acts: timelineActs
    };

    const timelinePath = path.join(audioDir, 'timeline.json');
    fs.writeFileSync(timelinePath, JSON.stringify(timeline, null, 2), 'utf8');
    succeeded = true;
    console.log(`[TTS] DONE! totalDuration=${totalDuration}s | totalFrames@${fps}fps=${timeline.totalFrames} | ${timelinePath}`);
    return timeline;
  } finally {
    if (succeeded && !keepSegs) {
      try { fs.rmSync(segDir, { recursive: true, force: true }); } catch {}
    }
  }
}
