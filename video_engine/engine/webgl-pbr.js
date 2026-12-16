/**
 * 硬件加速 WebGL2 4K 影院渲染底座（支持 16:9 与 9:16 跨画幅）
 * - Layer 1 (gl-bg): 曜石黑 (#07090D -> #10141D) 影棚漫反射基底 + 瑞士方格标尺
 *   + 可选 3D GGX PBR 点云收敛流形（高维参数空间 -> 贝塞尔光流汇聚）
 *   + 跨幕过渡光桥（消除一切生硬切屏）
 * - Layer 4 (gl-grain): 顶层 2.5% 预乘动态 35mm 胶片微噪点 + 极克制光学扫光
 * - 低显存优化：antialias:false（片元着色器解析抗锯齿，降低约 75% 帧缓冲显存）
 */
import { clamp, lerp, invLerp, smoothstep, easeCinema, mulberry32 } from './math-motion.js';
import { hexToRgbNorm } from '../presets/themes.js';

function compileShader(gl, type, src) {
  const s = gl.createShader(type);
  gl.shaderSource(s, src);
  gl.compileShader(s);
  if (!gl.getShaderParameter(s, gl.COMPILE_STATUS)) {
    const log = gl.getShaderInfoLog(s);
    gl.deleteShader(s);
    throw new Error(`GLSL compile error: ${log}\n${src.slice(0, 300)}`);
  }
  return s;
}

function createProgram(gl, vsSrc, fsSrc) {
  const vs = compileShader(gl, gl.VERTEX_SHADER, vsSrc);
  const fs = compileShader(gl, gl.FRAGMENT_SHADER, fsSrc);
  const prog = gl.createProgram();
  gl.attachShader(prog, vs);
  gl.attachShader(prog, fs);
  gl.linkProgram(prog);
  if (!gl.getProgramParameter(prog, gl.LINK_STATUS)) {
    const log = gl.getProgramInfoLog(prog);
    throw new Error(`GLSL link error: ${log}`);
  }
  gl.deleteShader(vs);
  gl.deleteShader(fs);
  return prog;
}

const FULLSCREEN_VS = `#version 300 es
precision highp float;
const vec2 POS[3] = vec2[3](vec2(-1.0, -1.0), vec2(3.0, -1.0), vec2(-1.0, 3.0));
out vec2 vUv;
void main() {
  vec2 p = POS[gl_VertexID];
  vUv = p * 0.5 + 0.5;
  gl_Position = vec4(p, 0.0, 1.0);
}
`;

const BACKDROP_FS = `#version 300 es
precision highp float;
in vec2 vUv;
out vec4 outColor;

uniform vec2 uRes;
uniform float uTime;
uniform float uTransPulse;
uniform float uSplitMix;
uniform vec3 uAccentColor;

void main() {
  vec2 uv = vUv;
  vec2 aspect = vec2(uRes.x / max(uRes.y, 1.0), 1.0);

  vec2 center = vec2(mix(0.50, 0.625, uSplitMix), 0.44);
  float d = length((uv - center) * aspect);
  vec3 cDeep = vec3(0.0275, 0.0353, 0.0510);  // #07090D
  vec3 cMid  = vec3(0.0627, 0.0784, 0.1137);  // #10141D
  vec3 col = mix(cMid, cDeep, smoothstep(0.0, 1.15, d));

  // Apple Keynote 顶部漫反射柔光箱
  vec2 boxUv = (uv - vec2(mix(0.50, 0.625, uSplitMix), 0.97)) * vec2(1.05, 3.1);
  float softbox = exp(-dot(boxUv, boxUv) * 2.2);
  col += vec3(0.82, 0.85, 0.89) * softbox * 0.055;

  // 克制语义色氛围（严禁赛博霓虹）
  vec2 accentCenter = vec2(mix(0.50, 0.625, uSplitMix), 0.48);
  float aDist = length((uv - accentCenter) * aspect);
  col += uAccentColor * exp(-aDist * aDist * 3.4) * (0.042 + 0.020 * uTransPulse);

  // 瑞士光学极细方格标尺
  vec2 gUv = (uv - vec2(0.5, 0.5)) * aspect;
  float gridScale = 12.0;
  vec2 cell = abs(fract(gUv * gridScale - 0.5) - 0.5) / fwidth(gUv * gridScale);
  float line = 1.0 - min(min(cell.x, cell.y), 1.0);
  float gridMask = exp(-d * d * 1.4) * (1.0 - 0.35 * uSplitMix);
  col += vec3(0.82, 0.85, 0.89) * line * 0.018 * gridMask;

  vec2 majCell = abs(fract(gUv * (gridScale * 0.25) - 0.5) - 0.5) / fwidth(gUv * (gridScale * 0.25));
  float majLine = 1.0 - min(min(majCell.x, majCell.y), 1.0);
  col += vec3(0.82, 0.85, 0.89) * majLine * 0.014 * gridMask;

  // 柔和影棚暗角
  float vig = smoothstep(1.30, 0.38, length((uv - 0.5) * vec2(1.08, 1.0)));
  col *= mix(0.75, 1.0, vig);

  outColor = vec4(col, 1.0);
}
`;

const SPHERE_VS = `#version 300 es
precision highp float;
const vec2 QUAD[6] = vec2[6](
  vec2(-1.0, -1.0), vec2( 1.0, -1.0), vec2( 1.0,  1.0),
  vec2(-1.0, -1.0), vec2( 1.0,  1.0), vec2(-1.0,  1.0)
);
layout(location = 0) in vec4 aPosRadius;
layout(location = 1) in vec4 aColorMetal;
layout(location = 2) in vec4 aProps;
uniform vec2 uViewport;
out vec2 vLocal;
out vec3 vColor;
out float vMetal;
out float vRough;
out float vBlurRatio;
out float vEmissive;
out float vAlpha;
out float vRadiusPx;
void main() {
  vec2 corner = QUAD[gl_VertexID];
  float rPx = aPosRadius.w;
  float blurPx = aProps.y;
  float padPx = rPx + blurPx * 2.2 + 2.5;
  vec2 px = aPosRadius.xy + corner * padPx;
  vec2 ndc = vec2((px.x / uViewport.x) * 2.0 - 1.0, 1.0 - (px.y / uViewport.y) * 2.0);
  vLocal = corner * (padPx / max(rPx, 0.5));
  vColor = aColorMetal.rgb;
  vMetal = aColorMetal.a;
  vRough = clamp(aProps.x, 0.08, 0.92);
  vBlurRatio = blurPx / max(rPx, 1.0);
  vEmissive = aProps.z;
  vAlpha = aProps.w;
  vRadiusPx = rPx;
  gl_Position = vec4(ndc, clamp(aPosRadius.z, -0.99, 0.99), 1.0);
}
`;

const SPHERE_FS = `#version 300 es
precision highp float;
in vec2 vLocal;
in vec3 vColor;
in float vMetal;
in float vRough;
in float vBlurRatio;
in float vEmissive;
in float vAlpha;
in float vRadiusPx;
out vec4 outColor;
const float PI = 3.14159265359;
float D_GGX(float NdotH, float rough) {
  float a = rough * rough;
  float a2 = a * a;
  float d = (NdotH * NdotH) * (a2 - 1.0) + 1.0;
  return a2 / max(PI * d * d, 1e-5);
}
float G_SchlickGGX(float NdotV, float rough) {
  float r = rough + 1.0;
  float k = (r * r) / 8.0;
  return NdotV / max(NdotV * (1.0 - k) + k, 1e-5);
}
vec3 F_Schlick(float cosTheta, vec3 F0) {
  return F0 + (1.0 - F0) * pow(clamp(1.0 - cosTheta, 0.0, 1.0), 5.0);
}
void main() {
  float dist = length(vLocal);
  float aa = max(1.3 / max(vRadiusPx, 1.0), 0.015);
  float edgeWidth = aa + vBlurRatio * 0.85;
  float mask = 1.0 - smoothstep(1.0 - edgeWidth * 0.45, 1.0 + edgeWidth * 0.85, dist);
  if (mask <= 0.002 || vAlpha <= 0.002) discard;

  vec2 sUv = dist > 0.985 ? vLocal / max(dist, 1e-4) * 0.985 : vLocal;
  float z = sqrt(max(0.0, 1.0 - dot(sUv, sUv)));
  vec3 N = normalize(vec3(sUv.x, -sUv.y, z));
  vec3 V = vec3(0.0, 0.0, 1.0);
  float NdotV = max(dot(N, V), 0.001);

  float brush = sin(sUv.y * 55.0 + sUv.x * 8.0) * 0.025 * vMetal;
  float rough = clamp(vRough + brush + vBlurRatio * 0.12, 0.08, 0.95);
  vec3 F0 = mix(vec3(0.045), vColor, vMetal);

  vec3 L1 = normalize(vec3(-0.34, 0.78, 0.52));
  vec3 C1 = vec3(1.00, 0.99, 0.98) * 2.55;
  vec3 L2 = normalize(vec3(0.78, 0.25, 0.56));
  vec3 C2 = vec3(0.95, 0.86, 0.68) * 1.15;
  vec3 L3 = normalize(vec3(-0.62, -0.58, 0.52));
  vec3 C3 = vec3(0.48, 0.62, 0.78) * 0.62;

  vec3 Lo = vec3(0.0);
  for (int li = 0; li < 3; li++) {
    vec3 L = li == 0 ? L1 : (li == 1 ? L2 : L3);
    vec3 C = li == 0 ? C1 : (li == 1 ? C2 : C3);
    vec3 H = normalize(V + L);
    float NdotL = max(dot(N, L), 0.0);
    float NdotH = max(dot(N, H), 0.0);
    float HdotV = max(dot(H, V), 0.0);
    float D = D_GGX(NdotH, rough);
    float G = G_SchlickGGX(NdotV, rough) * G_SchlickGGX(NdotL, rough);
    vec3 F = F_Schlick(HdotV, F0);
    vec3 spec = (D * G * F) / max(4.0 * NdotV * NdotL, 0.001);
    vec3 kD = (1.0 - F) * (1.0 - vMetal);
    Lo += (kD * vColor / PI + spec) * C * NdotL;
  }

  vec3 R = reflect(-V, N);
  float envStrip = smoothstep(0.45, 0.92, R.y) * smoothstep(0.75, 0.0, abs(R.x + 0.15));
  vec3 envCol = mix(vec3(0.04, 0.055, 0.08), vec3(0.68, 0.73, 0.80), envStrip * (1.0 - rough * 0.65));
  vec3 F_env = F_Schlick(NdotV, F0);
  vec3 ambient = mix(vColor * 0.16, envCol * vColor * 1.15, vMetal) + F_env * envCol * 0.55;
  float rim = pow(1.0 - NdotV, 3.2);
  vec3 rimLight = mix(vec3(0.78, 0.83, 0.90), vColor, 0.55) * rim * 0.36;

  vec3 col = ambient + Lo + rimLight + vColor * vEmissive;
  col = (col * (2.51 * col + 0.03)) / (col * (2.43 * col + 0.59) + 0.14);
  col = pow(clamp(col, 0.0, 1.0), vec3(1.0 / 2.2));
  float bokehFade = 1.0 / (1.0 + vBlurRatio * 0.55);
  outColor = vec4(col, mask * vAlpha * bokehFade);
}
`;

const BOND_VS = `#version 300 es
precision highp float;
const vec2 QUAD[6] = vec2[6](
  vec2(0.0, -1.0), vec2(1.0, -1.0), vec2(1.0,  1.0),
  vec2(0.0, -1.0), vec2(1.0,  1.0), vec2(0.0,  1.0)
);
layout(location = 0) in vec4 aEndpoints;
layout(location = 1) in vec4 aStyle;
layout(location = 2) in vec4 aColorMode;
uniform vec2 uViewport;
out vec2 vTubeUv;
out vec3 vTint;
out float vBlurRatio;
out float vAlpha;
out float vRadPx;
void main() {
  vec2 c = QUAD[gl_VertexID];
  vec2 p1 = aEndpoints.xy;
  vec2 p2 = aEndpoints.zw;
  vec2 d = p2 - p1;
  float len = max(length(d), 0.001);
  vec2 dir = d / len;
  vec2 perp = vec2(-dir.y, dir.x);
  float r = aStyle.x;
  float blurPx = aStyle.z;
  float pad = r + blurPx * 1.6 + 1.5;
  vec2 px = mix(p1, p2, c.x) + perp * (c.y * pad);
  vec2 ndc = vec2((px.x / uViewport.x) * 2.0 - 1.0, 1.0 - (px.y / uViewport.y) * 2.0);
  vTubeUv = vec2(c.x, c.y * (pad / max(r, 0.5)));
  vTint = aColorMode.rgb;
  vBlurRatio = blurPx / max(r, 1.0);
  vAlpha = aStyle.w;
  vRadPx = r;
  gl_Position = vec4(ndc, clamp(aStyle.y, -0.99, 0.99), 1.0);
}
`;

const BOND_FS = `#version 300 es
precision highp float;
in vec2 vTubeUv;
in vec3 vTint;
in float vBlurRatio;
in float vAlpha;
in float vRadPx;
out vec4 outColor;
void main() {
  float aa = max(1.4 / max(vRadPx, 1.0), 0.04);
  float edge = aa + vBlurRatio * 0.7;
  float ay = abs(vTubeUv.y);
  float ny = clamp(vTubeUv.y, -0.98, 0.98);
  float mask = 1.0 - smoothstep(1.0 - edge * 0.4, 1.0 + edge * 0.8, ay);
  if (mask <= 0.002 || vAlpha <= 0.002) discard;

  float nz = sqrt(max(0.0, 1.0 - ny * ny));
  float specSpine = pow(max(0.0, 1.0 - abs(ny + 0.28) * 1.8), 6.0);
  float fresnel = pow(1.0 - nz, 2.2);
  float endAO = mix(0.52, 1.0, smoothstep(0.0, 0.16, vTubeUv.x) * smoothstep(1.0, 0.84, vTubeUv.x));
  vec3 core = vTint * (0.28 + 0.42 * nz) * endAO;
  vec3 glassRim = mix(vTint, vec3(0.92, 0.95, 1.0), 0.55) * fresnel * 0.85;
  vec3 highlight = vec3(0.95, 0.97, 1.0) * specSpine * 0.58;
  vec3 col = core + glassRim + highlight;
  float alphaOut = mask * vAlpha * (0.48 + 0.42 * fresnel + 0.22 * specSpine);
  outColor = vec4(clamp(col, 0.0, 1.0), clamp(alphaOut, 0.0, 1.0));
}
`;

// 顶层 2.5% 预乘动态 35mm 胶片微噪点（premultipliedAlpha: true）
const GRAIN_FS = `#version 300 es
precision highp float;
in vec2 vUv;
out vec4 outColor;
uniform vec2 uRes;
uniform float uFrame;
uniform float uTransPulse;
uniform float uGrainAmp;
float hash13(vec3 p3) {
  p3 = fract(p3 * 0.1031);
  p3 += dot(p3, p3.zyx + 31.32);
  return fract((p3.x + p3.y) * p3.z);
}
void main() {
  vec2 px = floor(vUv * uRes * 0.65);
  float n1 = hash13(vec3(px, mod(uFrame, 997.0) * 1.37));
  float n2 = hash13(vec3(px + 17.3, mod(uFrame, 997.0) * 2.13 + 7.1));
  float grain = (n1 + n2 - 1.0);

  vec3 col = grain > 0.0 ? vec3(0.94, 0.93, 0.90) : vec3(0.02, 0.03, 0.05);
  float alpha = abs(grain) * uGrainAmp * 1.45;
  float sheenBand = exp(-pow((vUv.y - 0.82) * 3.8, 2.0)) * uTransPulse * 0.022;
  col = mix(col, vec3(0.86, 0.88, 0.92), clamp(sheenBand * 12.0, 0.0, 0.45));
  alpha += sheenBand;

  float outA = clamp(alpha, 0.0, 0.07);
  outColor = vec4(col * outA, outA);
}
`;

function rotateXYZ(x, y, z, rx, ry, rz = 0) {
  const cy = Math.cos(ry), sy = Math.sin(ry);
  const x1 = x * cy + z * sy;
  const z1 = -x * sy + z * cy;
  const y1 = y;
  const cx = Math.cos(rx), sx = Math.sin(rx);
  let y2 = y1 * cx - z1 * sx;
  const z2 = y1 * sx + z1 * cx;
  let x2 = x1;
  if (rz !== 0) {
    const cz = Math.cos(rz), sz = Math.sin(rz);
    const tx = x2 * cz - y2 * sz;
    const ty = x2 * sz + y2 * cz;
    x2 = tx; y2 = ty;
  }
  return [x2, y2, z2];
}

function buildManifoldData(count = 320, seed = 20261214) {
  const rnd = mulberry32(seed);
  const pts = [];
  for (let i = 0; i < count; i++) {
    const x = (rnd() * 2 - 1) * 1.05;
    const y = (rnd() * 2 - 1) * 1.05;
    const z = (rnd() * 2 - 1) * 1.05;
    const dOpt = Math.hypot(x - 0.26, y - 0.20, z - 0.16);
    const rCh = rnd();
    const channel = rCh < 0.45 ? 0 : (rCh < 0.90 ? 1 : 2);
    pts.push({
      x, y, z,
      r: 3.2 + rnd() * 3.4 + (dOpt < 0.42 ? 2.4 : 0),
      dOpt,
      channel,
      phase: rnd() * Math.PI * 2,
      driftFreq: 0.7 + rnd() * 1.2,
      isRandomTrial: i < 10
    });
  }
  return pts;
}

export class CinemaWebGLEngine {
  constructor(bgCanvas, grainCanvas, options = {}) {
    this.bgCanvas = bgCanvas;
    this.grainCanvas = grainCanvas;
    this.enable3D = options.enable3D !== false;
    this.grainAmp = Number(options.grainAmp ?? 0.025);
    this.manifoldActId = options.manifoldActId ?? 1;
    this.accentByAct = options.accentByAct || {};
    this.manifold = buildManifoldData(options.manifoldCount || 320, options.seed || 20261214);

    this._initBackdrop();
    this._initGrain();
  }

  _initBackdrop() {
    const gl = this.bgCanvas.getContext('webgl2', {
      alpha: false, antialias: false, preserveDrawingBuffer: true, powerPreference: 'high-performance'
    });
    if (!gl) throw new Error('WebGL2 unavailable for backdrop');
    this.bgGl = gl;
    this.bgProg = createProgram(gl, FULLSCREEN_VS, BACKDROP_FS);
    this.bgVao = gl.createVertexArray();
    if (this.enable3D) {
      this.bgSphere = this._createInstancedPipeline(gl, SPHERE_VS, SPHERE_FS, 600);
      this.bgBond = this._createInstancedPipeline(gl, BOND_VS, BOND_FS, 128);
    }
  }

  _initGrain() {
    const gl = this.grainCanvas.getContext('webgl2', {
      alpha: true, antialias: false, premultipliedAlpha: true, preserveDrawingBuffer: true, powerPreference: 'high-performance'
    });
    if (!gl) throw new Error('WebGL2 unavailable for film grain');
    this.grainGl = gl;
    this.grainProg = createProgram(gl, FULLSCREEN_VS, GRAIN_FS);
    this.grainVao = gl.createVertexArray();
  }

  _createInstancedPipeline(gl, vsSrc, fsSrc, maxCount) {
    const prog = createProgram(gl, vsSrc, fsSrc);
    const vao = gl.createVertexArray();
    gl.bindVertexArray(vao);
    const bufs = [];
    const arrs = [];
    for (let loc = 0; loc < 3; loc++) {
      const buf = gl.createBuffer();
      const arr = new Float32Array(maxCount * 4);
      gl.bindBuffer(gl.ARRAY_BUFFER, buf);
      gl.bufferData(gl.ARRAY_BUFFER, arr.byteLength, gl.DYNAMIC_DRAW);
      gl.enableVertexAttribArray(loc);
      gl.vertexAttribPointer(loc, 4, gl.FLOAT, false, 0, 0);
      gl.vertexAttribDivisor(loc, 1);
      bufs.push(buf);
      arrs.push(arr);
    }
    gl.bindVertexArray(null);
    return { prog, vao, bufs, arrs, maxCount };
  }

  _drawSpheres(gl, pipe, list, vpW, vpH) {
    const count = Math.min(list.length, pipe.maxCount);
    if (!pipe || count === 0) return;
    list.sort((a, b) => b.z - a.z);
    for (let i = 0; i < count; i++) {
      const s = list[i];
      const o = i * 4;
      pipe.arrs[0][o] = s.x; pipe.arrs[0][o + 1] = s.y; pipe.arrs[0][o + 2] = 0.0; pipe.arrs[0][o + 3] = s.r;
      pipe.arrs[1][o] = s.col[0]; pipe.arrs[1][o + 1] = s.col[1]; pipe.arrs[1][o + 2] = s.col[2]; pipe.arrs[1][o + 3] = s.metal;
      pipe.arrs[2][o] = s.rough; pipe.arrs[2][o + 1] = s.blur; pipe.arrs[2][o + 2] = s.emissive || 0; pipe.arrs[2][o + 3] = s.alpha;
    }
    gl.useProgram(pipe.prog);
    gl.uniform2f(gl.getUniformLocation(pipe.prog, 'uViewport'), vpW, vpH);
    gl.bindVertexArray(pipe.vao);
    for (let loc = 0; loc < 3; loc++) {
      gl.bindBuffer(gl.ARRAY_BUFFER, pipe.bufs[loc]);
      gl.bufferSubData(gl.ARRAY_BUFFER, 0, pipe.arrs[loc].subarray(0, count * 4));
    }
    gl.drawArraysInstanced(gl.TRIANGLES, 0, 6, count);
    gl.bindVertexArray(null);
  }

  _drawBonds(gl, pipe, list, vpW, vpH) {
    const count = Math.min(list.length, pipe.maxCount);
    if (!pipe || count === 0) return;
    list.sort((a, b) => b.z - a.z);
    for (let i = 0; i < count; i++) {
      const b = list[i];
      const o = i * 4;
      pipe.arrs[0][o] = b.x1; pipe.arrs[0][o + 1] = b.y1; pipe.arrs[0][o + 2] = b.x2; pipe.arrs[0][o + 3] = b.y2;
      pipe.arrs[1][o] = b.r; pipe.arrs[1][o + 1] = 0.0; pipe.arrs[1][o + 2] = b.blur; pipe.arrs[1][o + 3] = b.alpha;
      pipe.arrs[2][o] = b.col[0]; pipe.arrs[2][o + 1] = b.col[1]; pipe.arrs[2][o + 2] = b.col[2]; pipe.arrs[2][o + 3] = b.mode || 0;
    }
    gl.useProgram(pipe.prog);
    gl.uniform2f(gl.getUniformLocation(pipe.prog, 'uViewport'), vpW, vpH);
    gl.bindVertexArray(pipe.vao);
    for (let loc = 0; loc < 3; loc++) {
      gl.bindBuffer(gl.ARRAY_BUFFER, pipe.bufs[loc]);
      gl.bufferSubData(gl.ARRAY_BUFFER, 0, pipe.arrs[loc].subarray(0, count * 4));
    }
    gl.drawArraysInstanced(gl.TRIANGLES, 0, 6, count);
    gl.bindVertexArray(null);
  }

  getRendererString() {
    const gl = this.bgGl;
    const dbg = gl.getExtension('WEBGL_debug_renderer_info');
    return dbg ? gl.getParameter(dbg.UNMASKED_RENDERER_WEBGL) : gl.getParameter(gl.RENDERER);
  }

  render(st, frameIdx, anchors = null) {
    const W = this.bgCanvas.width;
    const H = this.bgCanvas.height;

    const rawAccent = this.accentByAct[st.primaryAct.id] || st.primaryAct.accent || [0.87, 0.75, 0.53];
    const accent = Array.isArray(rawAccent) ? rawAccent : hexToRgbNorm(rawAccent);

    // Layer 1: Backdrop + optional 3D PBR Manifold + Transition Light Bridges
    {
      const gl = this.bgGl;
      gl.viewport(0, 0, W, H);
      gl.disable(gl.DEPTH_TEST);
      gl.disable(gl.BLEND);
      gl.useProgram(this.bgProg);
      gl.uniform2f(gl.getUniformLocation(this.bgProg, 'uRes'), W, H);
      gl.uniform1f(gl.getUniformLocation(this.bgProg, 'uTime'), st.t);
      gl.uniform1f(gl.getUniformLocation(this.bgProg, 'uTransPulse'), st.transitionPulse);
      gl.uniform1f(gl.getUniformLocation(this.bgProg, 'uSplitMix'), st.splitMix);
      gl.uniform3f(gl.getUniformLocation(this.bgProg, 'uAccentColor'), accent[0], accent[1], accent[2]);
      gl.bindVertexArray(this.bgVao);
      gl.drawArrays(gl.TRIANGLES, 0, 3);
      gl.bindVertexArray(null);

      if (this.enable3D) {
        const mAct = st.actStates.find(a => a.id === this.manifoldActId);
        if (mAct && mAct.visible) {
          gl.enable(gl.BLEND);
          gl.blendFunc(gl.SRC_ALPHA, gl.ONE_MINUS_SRC_ALPHA);
          this._renderManifold(gl, mAct, st.t, W, H, anchors?.manifold);
        }

        if (st.activeTransition && st.activeTransition.pulse > 0.02) {
          gl.enable(gl.BLEND);
          gl.blendFunc(gl.SRC_ALPHA, gl.ONE_MINUS_SRC_ALPHA);
          this._renderTransitionBridge(gl, st.activeTransition, accent, W, H);
        }
      }
    }

    // Layer 4: 2.5% Dynamic 35mm Cinema Film Grain + Optical Sheen
    {
      const gl = this.grainGl;
      const GW = this.grainCanvas.width;
      const GH = this.grainCanvas.height;
      gl.viewport(0, 0, GW, GH);
      gl.clearColor(0, 0, 0, 0);
      gl.clear(gl.COLOR_BUFFER_BIT);
      gl.disable(gl.DEPTH_TEST);
      gl.disable(gl.BLEND);
      gl.useProgram(this.grainProg);
      gl.uniform2f(gl.getUniformLocation(this.grainProg, 'uRes'), GW, GH);
      gl.uniform1f(gl.getUniformLocation(this.grainProg, 'uFrame'), frameIdx);
      gl.uniform1f(gl.getUniformLocation(this.grainProg, 'uTransPulse'), st.transitionPulse);
      gl.uniform1f(gl.getUniformLocation(this.grainProg, 'uGrainAmp'), this.grainAmp);
      gl.bindVertexArray(this.grainVao);
      gl.drawArrays(gl.TRIANGLES, 0, 3);
      gl.bindVertexArray(null);
    }
  }

  _renderManifold(gl, actSt, t, W, H, anchor) {
    const p = actSt.p;
    const expand = easeCinema(invLerp(0.02, 0.28, p));
    const converge = easeCinema(invLerp(0.50, 0.84, p));
    const baseAlpha = actSt.alpha;

    const ox = W * 0.50;
    const oy = H * 0.48;
    const mapPt = (x0, y0) => [
      ox + (x0 - ox) * actSt.scale,
      oy + (y0 - oy) * actSt.scale + actSt.translateY * 2
    ];
    const [cx, cyBase] = mapPt(
      anchor?.cloudCenter?.[0] ?? W * 0.50,
      anchor?.cloudCenter?.[1] ?? H * 0.45
    );
    const cy = lerp(cyBase, oy + actSt.translateY * 2, converge);
    const scale = Math.min(W, H) * 0.27 * lerp(0.68, 1.06, expand) * actSt.scale;
    const fov = 3.5;
    const rotY = t * 0.24 + converge * 0.85;
    const rotX = 0.34 - converge * 0.16;

    const bonds = [];
    const spheres = [];
    const boxAlpha = baseAlpha * expand * (1 - converge * 0.90) * 0.45;
    if (boxAlpha > 0.01) {
      const cVerts = [];
      for (const sx of [-1, 1]) for (const sy of [-1, 1]) for (const sz of [-1, 1]) {
        const [rx, ry, rz] = rotateXYZ(sx * 1.06, sy * 1.06, sz * 1.06, rotX, rotY);
        const persp = fov / (fov + rz + 1.8);
        cVerts.push({ x: cx + rx * scale * persp, y: cy - ry * scale * persp, z: rz });
      }
      const edges = [
        [0, 1], [2, 3], [4, 5], [6, 7],
        [0, 2], [1, 3], [4, 6], [5, 7],
        [0, 4], [1, 5], [2, 6], [3, 7]
      ];
      for (const [i, j] of edges) {
        const a = cVerts[i], b = cVerts[j];
        const avgZ = (a.z + b.z) * 0.5;
        bonds.push({
          x1: a.x, y1: a.y, x2: b.x, y2: b.y,
          r: 2.2, z: avgZ, blur: Math.abs(avgZ) * 1.6,
          alpha: boxAlpha * (0.65 - avgZ * 0.18),
          col: [0.82, 0.85, 0.89], mode: 0
        });
      }
    }

    const chColors = [
      [0.48, 0.71, 0.83],
      [0.87, 0.75, 0.53],
      [0.54, 0.58, 0.66]
    ];

    const srcAnchors = (anchor?.src || [
      [W * 0.25, H * 0.29], [W * 0.50, H * 0.29], [W * 0.75, H * 0.29]
    ]).map(([x0, y0]) => mapPt(x0, y0));
    const tgtAnchors = (anchor?.tgt || [
      [W * 0.34, H * 0.45], [W * 0.50, H * 0.45], [W * 0.66, H * 0.45]
    ]).map(([x0, y0]) => mapPt(x0, y0));

    for (let i = 0; i < this.manifold.length; i++) {
      const pt = this.manifold[i];
      const waveAmp = 0.045 * (1 - converge);
      const wx = pt.x + Math.sin(t * pt.driftFreq + pt.phase) * waveAmp;
      const wy = pt.y + Math.cos(t * pt.driftFreq * 0.8 + pt.phase) * waveAmp;
      const mScale = lerp(0.18, 1.0, expand);
      let [rx, ry, rz] = rotateXYZ(wx * mScale, wy * mScale, pt.z * mScale, rotX, rotY);
      const persp = fov / (fov + rz + 1.8);
      let sx = cx + rx * scale * persp;
      let sy = cy - ry * scale * persp;
      let sr = pt.r * 2.0 * persp * actSt.scale;

      if (converge > 0.001) {
        const slot = ((i / this.manifold.length) + t * 0.18) % 1.0;
        const [ax, ay] = srcAnchors[pt.channel];
        const [bx, by] = tgtAnchors[pt.channel];
        const inv = 1 - slot;
        const c1y = ay + 160 * actSt.scale;
        const c2y = by - 150 * actSt.scale;
        const spread = Math.sin(pt.phase + t * 1.4) * 14 * (1 - slot * 0.65) * actSt.scale;
        const tx = inv ** 3 * ax + 3 * inv ** 2 * slot * ax + 3 * inv * slot ** 2 * bx + slot ** 3 * bx + spread;
        const ty = inv ** 3 * ay + 3 * inv ** 2 * slot * c1y + 3 * inv * slot ** 2 * c2y + slot ** 3 * by;
        sx = lerp(sx, tx, converge);
        sy = lerp(sy, ty, converge);
        rz = lerp(rz, 0.0, converge);
        sr = lerp(sr, (6.2 + (pt.dOpt < 0.42 ? 2.8 : 0)) * actSt.scale, converge);
      }

      let col = [0.60, 0.66, 0.74];
      let emissive = 0.0;
      let alpha = baseAlpha * lerp(0.0, 0.72, expand);

      if (pt.isRandomTrial) {
        const dropP = easeCinema(invLerp(0.14 + i * 0.022, 0.26 + i * 0.022, p));
        const trialBlend = dropP * (1 - smoothstep(0.42, 0.82, converge));
        const tc = chColors[pt.channel];
        const trialCol = i === 7 ? [0.87, 0.75, 0.53] : [0.66, 0.33, 0.33];
        if (dropP > 0.01) {
          sy = lerp(sy - 200 * (1 - converge), sy, dropP);
          col = [
            lerp(lerp(col[0], tc[0], converge), trialCol[0], trialBlend),
            lerp(lerp(col[1], tc[1], converge), trialCol[1], trialBlend),
            lerp(lerp(col[2], tc[2], converge), trialCol[2], trialBlend)
          ];
          sr = lerp(sr, 16.0 * persp * actSt.scale, trialBlend);
          emissive = lerp(converge * 0.16, 0.22, trialBlend);
          alpha = baseAlpha * lerp(lerp(0.62, 0.85, converge) * 0.55, dropP, trialBlend);
        }
      } else if (converge > 0.05) {
        const tc = chColors[pt.channel];
        col = [lerp(col[0], tc[0], converge), lerp(col[1], tc[1], converge), lerp(col[2], tc[2], converge)];
        const chWeight = pt.channel === 2 ? 0.30 : (i % 3 === 0 ? 1.0 : 0.48);
        alpha = baseAlpha * lerp(0.62, 0.85, converge) * chWeight;
        emissive = pt.channel === 2 ? 0.04 : converge * 0.16;
      } else if (pt.dOpt < 0.42) {
        col = [0.87, 0.75, 0.53];
        emissive = 0.12;
        alpha = baseAlpha * 0.82 * expand;
      }

      spheres.push({
        x: sx, y: sy, z: rz, r: sr,
        col, metal: 0.72, rough: 0.30,
        blur: Math.abs(rz - 0.05) * 8.0 + actSt.blur * 1.4,
        emissive, alpha
      });
    }

    this._drawBonds(gl, this.bgBond, bonds, W, H);
    this._drawSpheres(gl, this.bgSphere, spheres, W, H);
  }

  _renderTransitionBridge(gl, tr, accent, W, H) {
    const dir = (tr.fromId % 2 === 1) ? 1 : -1;
    const x0 = W * (dir > 0 ? 0.46 : 0.64);
    const y0 = H * 0.54;
    const x1 = W * (dir > 0 ? 0.62 : 0.48);
    const y1 = H * 0.42;

    const spheres = [];
    const count = 16;
    for (let i = 0; i < count; i++) {
      const frac = i / (count - 1);
      const u = clamp(tr.progress * 1.25 - frac * 0.28, 0, 1);
      const easeU = smoothstep(0, 1, u);
      const spread = (frac - 0.5) * (W * 0.075) * Math.sin(easeU * Math.PI);
      const x = lerp(x0, x1, easeU) + spread;
      const y = lerp(y0, y1, easeU) - Math.sin(easeU * Math.PI) * (H * 0.03);
      spheres.push({
        x, y, z: (frac - 0.5) * 0.4,
        r: (7 + (i % 3) * 3.5) * (0.7 + 0.5 * tr.pulse),
        col: accent,
        metal: 0.75, rough: 0.24,
        blur: 6.5 + (1 - tr.pulse) * 14.0,
        emissive: 0.26,
        alpha: tr.pulse * 0.42 * Math.sin(easeU * Math.PI)
      });
    }
    this._drawSpheres(gl, this.bgSphere, spheres, W, H);
  }
}
