/**
 * 左侧瑞士思维链轨道（16:9 为 25% 480px，9:16 为 28% 302px）
 * - 完全数据驱动，支持自定义节点阶段 + 推荐预测（虚线香槟金）与实测回填（实线冷青）双对比卡
 * - 通过实测 DOM 高度自动标定滚动偏移，确保任意幕不发生卡片裁切
 */
import { clamp, lerp, invLerp, easeCinema } from './math-motion.js';

function escapeHtml(str) {
  return String(str ?? '')
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&#39;');
}

export function buildCotTrack(container, cotConfig = {}) {
  const kicker = cotConfig.kicker || 'STUDIO REASONING';
  const title = cotConfig.title || '产品思维链';
  const sub = cotConfig.sub || '实时推演与决策轨迹';
  const stages = cotConfig.stages || [];
  const recCardCfg = cotConfig.predictionCard || null;
  const measCardCfg = cotConfig.measuredCard || null;

  const normalizedStages = stages.map((s, idx) => {
    const start = s.start ?? (idx / Math.max(1, stages.length)) * (recCardCfg ? 0.78 : 1.0);
    const end = s.end ?? ((idx + 1) / Math.max(1, stages.length)) * (recCardCfg ? 0.78 : 1.0);
    const rawLines = s.lines || [];
    const lines = rawLines.map((l, li) => {
      if (typeof l === 'string') {
        const at = start + ((li + 0.3) / Math.max(1, rawLines.length)) * (end - start) * 0.85;
        return { at, text: l };
      }
      return l;
    });
    return {
      id: s.id || String(idx + 1).padStart(2, '0'),
      name: s.name || `阶段 ${idx + 1}`,
      tag: s.tag || '',
      accent: s.accent || '#DEC086',
      start,
      end,
      lines
    };
  });

  const renderCardKv = rows => (rows || []).map(([k, v, cls]) => {
    const safeCls = String(cls || '').replace(/[^a-zA-Z0-9_\-\s]/g, '');
    return `<div class="cot-card-kv"><span>${escapeHtml(k)}</span><span class="${safeCls}">${escapeHtml(v)}</span></div>`;
  }).join('');

  container.innerHTML = `
    <div class="cot-header">
      <div class="cot-kicker"><span class="cot-dot"></span>${escapeHtml(kicker)}</div>
      <div class="cot-head-row">
        <div class="cot-title">${escapeHtml(title)}</div>
        <div class="cot-sub">${escapeHtml(sub)}</div>
      </div>
      <div class="cot-progress-bar"><div class="cot-progress-fill" id="cot-pfill"></div></div>
    </div>
    <div class="cot-body" id="cot-body">
      <div class="cot-scroll" id="cot-scroll">
        ${normalizedStages.map((s, si) => `
          <div class="cot-node" id="cot-node-${si}" style="--node-accent:${escapeHtml(s.accent)}">
            <div class="cot-rail-col">
              <div class="cot-bullet" id="cot-b-${si}"></div>
              <div class="cot-stem"></div>
            </div>
            <div class="cot-node-content">
              <div class="cot-node-head">
                <span class="cot-num">${escapeHtml(s.id)}</span>
                <span class="cot-name">${escapeHtml(s.name)}</span>
                <span class="cot-node-tag" id="cot-tag-${si}">${escapeHtml(s.tag)}</span>
              </div>
              <div class="cot-lines">
                ${s.lines.map((l, li) => `<div class="cot-line" id="cot-l-${si}-${li}">${escapeHtml(l.text)}</div>`).join('')}
              </div>
            </div>
          </div>
        `).join('')}

        ${recCardCfg ? `
          <div class="cot-card-rec" id="cot-card-rec">
            <div class="cot-card-top">
              <span class="cot-badge-pred">${escapeHtml(recCardCfg.badge || '模型推荐 · 预测值')}</span>
              <span class="cot-mono">${escapeHtml(recCardCfg.tag || 'PRED')}</span>
            </div>
            <div class="cot-card-id">${escapeHtml(recCardCfg.title || '推荐方案')}</div>
            ${renderCardKv(recCardCfg.rows)}
          </div>
        ` : ''}

        ${measCardCfg ? `
          <div class="cot-card-meas" id="cot-card-meas">
            <div class="cot-card-top">
              <span class="cot-badge-meas">${escapeHtml(measCardCfg.badge || '实测回填 · 已验证')}</span>
              <span class="cot-mono">${escapeHtml(measCardCfg.tag || '✓ OK')}</span>
            </div>
            <div class="cot-card-id">${escapeHtml(measCardCfg.title || '实测结果')}</div>
            ${renderCardKv(measCardCfg.rows)}
          </div>
        ` : ''}
      </div>
    </div>
    <div class="cot-footer">
      <span id="cot-foot-label">${escapeHtml(cotConfig.footerIdle || '实时决策追踪')}</span>
      <span class="cot-mono" id="cot-foot-pct">00%</span>
    </div>
  `;

  return {
    config: cotConfig,
    body: container.querySelector('#cot-body'),
    pfill: container.querySelector('#cot-pfill'),
    scroll: container.querySelector('#cot-scroll'),
    footLabel: container.querySelector('#cot-foot-label'),
    footPct: container.querySelector('#cot-foot-pct'),
    recCard: container.querySelector('#cot-card-rec'),
    measCard: container.querySelector('#cot-card-meas'),
    scrollMid: 0,
    scrollEnd: 0,
    nodes: normalizedStages.map((s, si) => ({
      stage: s,
      el: container.querySelector(`#cot-node-${si}`),
      bullet: container.querySelector(`#cot-b-${si}`),
      tag: container.querySelector(`#cot-tag-${si}`),
      lines: s.lines.map((l, li) => ({
        at: l.at,
        el: container.querySelector(`#cot-l-${si}-${li}`)
      }))
    }))
  };
}

export function measureCotMetrics(cotDom) {
  if (!cotDom || !cotDom.body) return;
  const bodyH = cotDom.body.clientHeight || 740;
  const lastNode = cotDom.nodes[cotDom.nodes.length - 1];
  const nodeBottom = lastNode ? (lastNode.el.offsetTop + lastNode.el.offsetHeight) : 0;
  const cardEl = cotDom.measCard || cotDom.recCard;
  const endBottom = cardEl ? (cardEl.offsetTop + cardEl.offsetHeight) : nodeBottom;
  cotDom.scrollMid = -Math.max(0, nodeBottom - bodyH + 28);
  cotDom.scrollEnd = -Math.max(0, endBottom - bodyH + 24);
}

export function updateCotTrack(cotDom, st) {
  if (!cotDom || !cotDom.pfill) return;
  const clock = st.cotClock;
  cotDom.pfill.style.width = `${(clock * 100).toFixed(1)}%`;
  cotDom.footPct.textContent = `${String(Math.round(clock * 100)).padStart(2, '0')}%`;

  const recStart = cotDom.config?.recRevealAt ?? 0.78;
  const measStart = cotDom.config?.measRevealAt ?? 0.86;
  if (clock < recStart) {
    cotDom.footLabel.textContent = cotDom.config?.footerIdle || '实时决策追踪';
  } else if (clock < measStart) {
    cotDom.footLabel.textContent = cotDom.config?.footerMid || '方案派发 · 待验证';
  } else {
    cotDom.footLabel.textContent = cotDom.config?.footerDone || '实测回填 · 闭环更新';
  }

  for (const n of cotDom.nodes) {
    const enter = easeCinema(invLerp(n.stage.start - 0.015, n.stage.start + 0.02, clock));
    const isActive = clock >= n.stage.start && clock < n.stage.end + 0.005;
    const isDone = clock >= n.stage.end + 0.005;

    n.el.style.opacity = String(clamp(enter * (isDone ? 0.72 : 1.0), 0.14, 1.0));
    n.el.classList.toggle('is-active', isActive);
    n.el.classList.toggle('is-done', isDone);

    for (const l of n.lines) {
      const lp = easeCinema(invLerp(l.at, l.at + 0.025, clock));
      l.el.style.opacity = String(lp);
      l.el.style.transform = `translateY(${lerp(6, 0, lp).toFixed(1)}px)`;
    }
  }

  if (cotDom.recCard) {
    const recP = easeCinema(invLerp(recStart, recStart + 0.065, clock));
    cotDom.recCard.style.opacity = String(recP);
    cotDom.recCard.style.transform = `translateY(${lerp(16, 0, recP).toFixed(1)}px)`;
  }

  if (cotDom.measCard) {
    const measP = easeCinema(invLerp(measStart, measStart + 0.070, clock));
    cotDom.measCard.style.opacity = String(measP);
    cotDom.measCard.style.transform = `translateY(${lerp(16, 0, measP).toFixed(1)}px)`;
  }

  const scrollTarget =
    clock < 0.42 ? 0 :
    clock < recStart ? lerp(0, cotDom.scrollMid, easeCinema(invLerp(0.42, recStart, clock))) :
    lerp(cotDom.scrollMid, cotDom.scrollEnd, easeCinema(invLerp(recStart, Math.min(0.96, measStart + 0.06), clock)));

  cotDom.scroll.style.transform = `translate3d(0, ${scrollTarget.toFixed(1)}px, 0)`;
}
