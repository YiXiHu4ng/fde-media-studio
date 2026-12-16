# DeepSeek Harness (`dsh`) Plugin — `dsh-plugin-fde-media-studio`

Native Cordis plugin for **DeepSeek Harness (`dsh`)** that automatically:
1. Mounts all 13 `fms-mcp` tools under `mcp__fde-media-studio__*` with HMR hot-reload;
2. Registers the `fde-media-studio` workflow Skill into `ctx.skills`;
3. Exposes a visual **Settings UI form** (via `@deepseek-ai/schemastery`) so users can configure their own `styleDir` (Brand Pack path), `defaultTheme`, and `defaultTarget` directly inside DeepSeek Harness.

## Install into a `dsh` Profile

```bash
# 1. Make sure fde-media-studio Python environment is installed
cd /path/to/fde-media-studio
python3 -m venv .venv && .venv/bin/pip install -e .

# 2. Install the Cordis plugin into your dsh profile (e.g. desktop / web / tui)
dsh plugin --profile desktop add /path/to/fde-media-studio/integrations/dsh-plugin
```

## Configure in `cordis.patch.yml` (or via DeepSeek Harness Web UI Settings)

```yaml
- id: fde-media-studio
  name: "dsh-plugin-fde-media-studio"
  config:
    styleDir: "/path/to/my-brand-pack"
    defaultTheme: "cobalt_tech"
    defaultTarget: "ppt-both"
```
