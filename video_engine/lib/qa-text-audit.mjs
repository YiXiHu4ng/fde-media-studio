/**
 * Canvas2D fillText 全文本包围盒审计引擎：
 * 1. 防越界（OVERFLOW）：检测任意文本绘制包围盒（含旋转矩阵）是否超出画布边界
 * 2. 防重叠（OVERLAP）：检测同画布同帧两段可见文本包围盒是否发生实质重叠
 * 3. 防单字孤行（ORPHAN_LINE）：检测多行段落的末行是否退化为单个孤字（去标点后长度 <= 1）
 */

const PUNCT_RE = /[\s，。、；：！？「」『』""''（）()\-—·•,.!?;:]/g;

/**
 * 浏览器端 initScript：拦截 CanvasRenderingContext2D.prototype.fillText，
 * 在 QA 开启期间记录每次可见绘制的精确变换后包围盒（逻辑画布坐标系）。
 */
export function getCanvasAuditInitScript() {
  return `(() => {
    const origFillText = CanvasRenderingContext2D.prototype.fillText;
    window.__QA_TEXT_AUDIT_ACTIVE__ = false;
    window.__QA_TEXT_DRAWS__ = [];

    function parseFontSize(fontStr) {
      const m = String(fontStr || '').match(/(\\d+(?:\\.\\d+)?)px/);
      return m ? Number(m[1]) : 16;
    }

    CanvasRenderingContext2D.prototype.fillText = function(text, x, y, maxWidth) {
      if (window.__QA_TEXT_AUDIT_ACTIVE__) {
        const str = String(text ?? '');
        const trimmed = str.trim();
        const alpha = Number(this.globalAlpha ?? 1);
        if (trimmed.length > 0 && alpha >= 0.08 && this.canvas) {
          const canvas = this.canvas;
          const logicalW = canvas.clientWidth || parseFloat(canvas.style.width) || canvas.width;
          const logicalH = canvas.clientHeight || parseFloat(canvas.style.height) || canvas.height;
          const dprX = logicalW > 0 ? (canvas.width / logicalW) : 1;
          const dprY = logicalH > 0 ? (canvas.height / logicalH) : 1;

          const m = this.measureText(str);
          const fontSize = parseFontSize(this.font);
          const rawW = Number.isFinite(maxWidth) ? Math.min(m.width, maxWidth) : m.width;

          let leftOff = 0;
          let rightOff = rawW;
          if (Number.isFinite(m.actualBoundingBoxLeft) && Number.isFinite(m.actualBoundingBoxRight) && !Number.isFinite(maxWidth)) {
            leftOff = -m.actualBoundingBoxLeft;
            rightOff = m.actualBoundingBoxRight;
          } else if (this.textAlign === 'center') {
            leftOff = -rawW / 2;
            rightOff = rawW / 2;
          } else if (this.textAlign === 'right' || this.textAlign === 'end') {
            leftOff = -rawW;
            rightOff = 0;
          }

          const ascent = Number.isFinite(m.actualBoundingBoxAscent) && m.actualBoundingBoxAscent > 0
            ? m.actualBoundingBoxAscent
            : fontSize * 0.82;
          const descent = Number.isFinite(m.actualBoundingBoxDescent) && m.actualBoundingBoxDescent >= 0
            ? m.actualBoundingBoxDescent
            : fontSize * 0.22;

          let topOff = -ascent;
          let botOff = descent;
          if (this.textBaseline === 'top') {
            topOff = 0;
            botOff = ascent + descent;
          } else if (this.textBaseline === 'middle') {
            topOff = -(ascent + descent) / 2;
            botOff = (ascent + descent) / 2;
          } else if (this.textBaseline === 'bottom') {
            topOff = -(ascent + descent);
            botOff = 0;
          }

          const mat = this.getTransform();
          const corners = [
            [x + leftOff, y + topOff],
            [x + rightOff, y + topOff],
            [x + rightOff, y + botOff],
            [x + leftOff, y + botOff]
          ].map(([cx, cy]) => ({
            x: (mat.a * cx + mat.c * cy + mat.e) / dprX,
            y: (mat.b * cx + mat.d * cy + mat.f) / dprY
          }));

          const minX = Math.min(corners[0].x, corners[1].x, corners[2].x, corners[3].x);
          const maxX = Math.max(corners[0].x, corners[1].x, corners[2].x, corners[3].x);
          const minY = Math.min(corners[0].y, corners[1].y, corners[2].y, corners[3].y);
          const maxY = Math.max(corners[0].y, corners[1].y, corners[2].y, corners[3].y);

          window.__QA_TEXT_DRAWS__.push({
            canvasId: canvas.id || 'unnamed-canvas',
            canvasW: logicalW,
            canvasH: logicalH,
            text: trimmed,
            x: Number(minX.toFixed(1)),
            y: Number(minY.toFixed(1)),
            right: Number(maxX.toFixed(1)),
            bottom: Number(maxY.toFixed(1)),
            width: Number((maxX - minX).toFixed(1)),
            height: Number((maxY - minY).toFixed(1)),
            fontSize,
            textAlign: this.textAlign || 'start',
            alpha: Number(alpha.toFixed(3)),
            rotated: Math.abs(mat.b) > 0.05 || Math.abs(mat.c) > 0.05
          });
        }
      }
      return origFillText.apply(this, arguments);
    };
  })();`;
}

/**
 * 纯函数审计逻辑：对一帧内采集到的 fillText 包围盒数组执行越界、重叠与单字孤行检测。
 */
export function auditTextDraws(draws, {
  overflowTolerancePx = 3,
  overlapMinPx = 3,
  overlapAreaRatio = 0.14,
  minAlphaForOverlap = 0.25
} = {}) {
  const overflows = [];
  const overlaps = [];
  const orphans = [];

  // 按 canvasId 分组
  const byCanvas = new Map();
  for (const d of draws || []) {
    if (!d || !d.text) continue;
    if (!byCanvas.has(d.canvasId)) byCanvas.set(d.canvasId, []);
    byCanvas.get(d.canvasId).push(d);
  }

  for (const [canvasId, list] of byCanvas.entries()) {
    // 1. 越界检测
    for (const d of list) {
      const tol = overflowTolerancePx;
      const outLeft = d.x < -tol;
      const outTop = d.y < -tol;
      const outRight = d.right > d.canvasW + tol;
      const outBottom = d.bottom > d.canvasH + tol;
      if (outLeft || outTop || outRight || outBottom) {
        overflows.push({
          type: 'OVERFLOW',
          canvasId,
          text: d.text,
          box: { x: d.x, y: d.y, right: d.right, bottom: d.bottom },
          bounds: { width: d.canvasW, height: d.canvasH }
        });
      }
    }

    // 2. 两两重叠检测（仅对高可见度文本）
    const vis = list.filter(d => (d.alpha ?? 1) >= minAlphaForOverlap && d.width > 1 && d.height > 1);
    for (let i = 0; i < vis.length; i++) {
      const a = vis[i];
      for (let j = i + 1; j < vis.length; j++) {
        const b = vis[j];
        // 忽略同坐标同文描边/阴影叠加绘制
        if (a.text === b.text && Math.abs(a.x - b.x) < 3 && Math.abs(a.y - b.y) < 3) {
          continue;
        }
        const ix1 = Math.max(a.x, b.x);
        const iy1 = Math.max(a.y, b.y);
        const ix2 = Math.min(a.right, b.right);
        const iy2 = Math.min(a.bottom, b.bottom);
        const iw = ix2 - ix1;
        const ih = iy2 - iy1;
        if (iw > overlapMinPx && ih > overlapMinPx) {
          const interArea = iw * ih;
          const minArea = Math.min(a.width * a.height, b.width * b.height);
          const ratio = minArea > 0 ? interArea / minArea : 0;
          if (ratio >= overlapAreaRatio) {
            overlaps.push({
              type: 'OVERLAP',
              canvasId,
              textA: a.text,
              textB: b.text,
              overlapRatio: Number(ratio.toFixed(3)),
              boxA: { x: a.x, y: a.y, right: a.right, bottom: a.bottom },
              boxB: { x: b.x, y: b.y, right: b.right, bottom: b.bottom }
            });
          }
        }
      }
    }

    // 3. 单字孤行检测（识别同一段连续换行文本，检查末行去除标点后是否仅余 1 个汉字/字符）
    const horizontal = list
      .filter(d => !d.rotated && (d.alpha ?? 1) >= minAlphaForOverlap)
      .sort((a, b) => a.y - b.y || a.x - b.x);

    const used = new Set();
    for (let i = 0; i < horizontal.length; i++) {
      if (used.has(i)) continue;
      const first = horizontal[i];
      const block = [first];
      used.add(i);

      for (let j = i + 1; j < horizontal.length; j++) {
        if (used.has(j)) continue;
        const prev = block[block.length - 1];
        const cand = horizontal[j];
        const sameSize = Math.abs(cand.fontSize - prev.fontSize) <= 1.2;
        const sameAlign = Math.abs(cand.x - prev.x) <= 6
          || Math.abs((cand.x + cand.right) / 2 - (prev.x + prev.right) / 2) <= 6;
        const dy = cand.y - prev.y;
        const isNextLine = dy >= prev.fontSize * 0.9 && dy <= prev.fontSize * 2.35;
        if (sameSize && sameAlign && isNextLine) {
          block.push(cand);
          used.add(j);
        }
      }

      if (block.length >= 2) {
        const prevLine = block[block.length - 2];
        const lastLine = block[block.length - 1];
        const prevClean = prevLine.text.replace(PUNCT_RE, '');
        const lastClean = lastLine.text.replace(PUNCT_RE, '');
        // 排除列表/表格数据列（如坐标轴数字 "140", "145" 或单字母代号），要求上一行是较长自然语言文本 (>= 6 字符)
        const isNaturalSentence = prevClean.length >= 6 && /[\u4e00-\u9fa5]/.test(prevClean);
        if (isNaturalSentence && lastClean.length === 1) {
          orphans.push({
            type: 'ORPHAN_LINE',
            canvasId,
            prevLine: prevLine.text,
            orphanLine: lastLine.text,
            box: { x: lastLine.x, y: lastLine.y, right: lastLine.right, bottom: lastLine.bottom }
          });
        }
      }
    }
  }

  return {
    ok: overflows.length === 0 && overlaps.length === 0 && orphans.length === 0,
    totalDraws: (draws || []).length,
    overflows,
    overlaps,
    orphans
  };
}
