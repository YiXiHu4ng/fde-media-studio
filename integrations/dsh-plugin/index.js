/**
 * DeepSeek Harness (`dsh`) native Cordis plugin for FDE Media Studio.
 *
 * - Exposes a Schemastery configuration schema (`styleDir`, `defaultTheme`, `defaultTarget`, `mcpCommand`)
 *   rendered directly in the DeepSeek Harness Settings UI with HMR hot-reload.
 * - Composes `@deepseek-ai/dsh-mcp-client` to mount all 13 `fms-mcp` tools under `mcp__fde-media-studio__*`.
 * - Registers the bundled `fde-media-studio` workflow Skill into `ctx.skills` (when available).
 */
import fs from 'node:fs';
import { readFile } from 'node:fs/promises';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import z from '@deepseek-ai/schemastery';
import * as mcpClient from '@deepseek-ai/dsh-mcp-client';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const REPO_ROOT = path.resolve(__dirname, '..', '..');
const LOCAL_SKILL_PATH = path.join(__dirname, 'SKILL.md');
const REPO_SKILL_PATH = path.join(REPO_ROOT, 'adapters', 'SKILL.md');
const SKILL_PATH = fs.existsSync(LOCAL_SKILL_PATH) ? LOCAL_SKILL_PATH : REPO_SKILL_PATH;

export const name = 'fde-media-studio';

export const inject = {
  required: ['tools'],
  optional: ['skills'],
};

export const Config = z.object({
  styleDir: z
    .string()
    .default('')
    .description('External Brand Pack / style directory (brand.json, logo, themes/*.json, photos/, references/). Leave empty to run with built-in defaults or ~/.fde-media-studio/config.json.'),
  defaultTheme: z
    .union([
      z.const('cobalt_tech'),
      z.const('indigo_clean'),
      z.const('engineering_slate'),
      z.const('obsidian_gold'),
      z.const('ai4s_cobalt_dark'),
      z.string().min(1),
    ])
    .default('cobalt_tech')
    .description('Default presentation theme (built-in or any custom theme name inside styleDir/themes/).'),
  defaultTarget: z
    .union([
      z.const('ppt-editable'),
      z.const('ppt-4k'),
      z.const('ppt-both'),
      z.const('ppt-video'),
      z.const('video-4k'),
    ])
    .default('ppt-both')
    .description('Preferred delivery target when the user does not specify one explicitly.'),
  mcpCommand: z
    .string()
    .default('')
    .description('Optional explicit path to the `fms-mcp` executable. Leave empty to auto-detect from the repository .venv or PATH.'),
  toolCallTimeoutMs: z
    .number()
    .min(10000)
    .max(600000)
    .default(180000)
    .description('Timeout per MCP tool call in milliseconds (increase for long 4K renders).'),
  failOnStartupError: z
    .boolean()
    .default(false)
    .description('Whether plugin activation should fail if fms-mcp cannot start immediately.'),
});

export function resolveMcpCommand(explicitCommand = '') {
  if (explicitCommand && explicitCommand.trim()) {
    return explicitCommand.trim();
  }
  const venvCandidates = process.platform === 'win32'
    ? [path.join(REPO_ROOT, '.venv', 'Scripts', 'fms-mcp.exe')]
    : [path.join(REPO_ROOT, '.venv', 'bin', 'fms-mcp')];
  for (const cand of venvCandidates) {
    if (fs.existsSync(cand)) return cand;
  }
  return 'fms-mcp';
}

function parseSkillMarkdown(raw) {
  const fm = /^---\r?\n([\s\S]*?)\r?\n---(?:\r?\n|$)/u.exec(raw);
  if (!fm) {
    return {
      description: 'Generate natively editable PPTX, 4K Studio PPTX, animated slide videos, and 4K promo videos with Brand Pack support.',
      content: raw.trim(),
    };
  }
  const descMatch = /^description:\s*(.+)$/mu.exec(fm[1]);
  const description = descMatch
    ? descMatch[1].trim().replace(/^["']|["']$/g, '')
    : 'Unified PPT & 4K video production workflow.';
  return {
    description,
    content: raw.slice(fm[0].length).trim(),
  };
}

export async function apply(ctx, config) {
  const command = resolveMcpCommand(config.mcpCommand);
  const env = {};
  if (config.styleDir && config.styleDir.trim()) {
    env.FMS_STYLE_DIR = config.styleDir.trim();
  }

  const mcpCwd = fs.existsSync(path.join(REPO_ROOT, 'pyproject.toml'))
    ? REPO_ROOT
    : process.cwd();

  // 1. Mount the 13-tool fms-mcp server cleanly via @deepseek-ai/dsh-mcp-client (effect-scoped HMR)
  ctx.plugin(mcpClient, {
    transport: 'stdio',
    serverName: 'fde-media-studio',
    command,
    args: [],
    env,
    cwd: mcpCwd,
    toolCallTimeoutMs: config.toolCallTimeoutMs ?? 180000,
    failOnStartupError: Boolean(config.failOnStartupError),
  });

  // 2. Register bundled SKILL.md into DeepSeek Harness skill registry if available
  if (ctx.skills && typeof ctx.skills.registerProvider === 'function' && fs.existsSync(SKILL_PATH)) {
    let bundledRank = 100;
    try {
      const dshSkill = await import('@deepseek-ai/dsh-skill');
      if (typeof dshSkill.BUNDLED_SKILL_RANK === 'number') {
        bundledRank = dshSkill.BUNDLED_SKILL_RANK;
      }
    } catch {}

    ctx.skills.registerProvider(() => ({
      name: 'fde-media-studio-plugin',
      async list(options = {}) {
        try {
          const raw = await readFile(SKILL_PATH, { encoding: 'utf8', signal: options.signal });
          const parsed = parseSkillMarkdown(raw);
          const dir = path.dirname(SKILL_PATH).split(path.sep).join('/');
          return {
            candidates: [
              {
                name: 'fde-media-studio',
                description: parsed.description,
                invocation: { modelInvocable: true, userInvocable: true },
                provider: 'fde-media-studio-plugin',
                source: 'bundled',
                rank: bundledRank,
                resourceBase: { kind: 'directory', path: dir },
                locator: SKILL_PATH,
              },
            ],
            complete: true,
          };
        } catch {
          return { candidates: [], complete: true };
        }
      },
      async get(candidate, options = {}) {
        const raw = await readFile(SKILL_PATH, { encoding: 'utf8', signal: options.signal });
        const parsed = parseSkillMarkdown(raw);
        const { rank: _rank, locator: _locator, ...summary } = candidate;
        const runtimeLines = [
          '\n\n## Active DeepSeek Harness Plugin Configuration',
          `- **MCP Tool Prefix**: \`mcp__fde-media-studio__*\``,
          `- **Configured Brand Pack (\`styleDir\`)**: ${config.styleDir ? `\`${config.styleDir}\`` : '(not set — use `fms_init_brand_from_pptx` or `fms_set_style_dir` to bind one)'}`,
          `- **Default Theme**: \`${config.defaultTheme || 'cobalt_tech'}\``,
          `- **Default Target**: \`${config.defaultTarget || 'ppt-both'}\``,
        ];
        return {
          ...summary,
          content: parsed.content + runtimeLines.join('\n'),
        };
      },
    }));
  }
}
