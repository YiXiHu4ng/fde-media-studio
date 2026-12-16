# DeepSeek Harness (`dsh`) Bundle Plugin — `dsh-plugin-fde-media-studio`

Native **DeepSeek Harness (`dsh`) bundle** that automatically:
1. Mounts all 13 `fms-mcp` tools under `mcp__fde-media-studio__*` with HMR hot-reload;
2. Registers the bundled `fde-media-studio` workflow Skill into `ctx.skills`;
3. Exposes a visual **Settings UI form** (via `@deepseek-ai/schemastery`) so users can configure `styleDir` (Brand Pack path), `defaultTheme`, and `defaultTarget` directly inside DeepSeek Harness.

## Option A: Install directly in DeepSeek Harness UI (No CLI needed)

1. Open DeepSeek Harness → click **插件 (Plugins)** in the left sidebar → click **添加插件 (Add Plugin)**.
2. Paste either the **GitHub bundle URL** or your **local directory path**:
   - **GitHub URL**: `git+https://github.com/YiXiHu4ng/fde-media-studio.git#main&path:/integrations/dsh-plugin`
   - **Local Path**: `/path/to/fde-media-studio/integrations/dsh-plugin`
3. Click **安装 (Install)** → **立即启用 (Enable now)**.
4. Make sure the Python backend (`fms-mcp`) is installed on your machine (`pip install -e /path/to/fde-media-studio`), and optionally set `styleDir` / `mcpCommand` in the plugin settings.

## Option B: Install via CLI

```bash
dsh plugin --profile desktop add /path/to/fde-media-studio/integrations/dsh-plugin
```

## Configuration Example (`cordis.patch.yml` or Settings UI)

```yaml
- id: fde-media-studio
  name: "dsh-plugin-fde-media-studio"
  config:
    styleDir: "/path/to/my-brand-pack"
    defaultTheme: "cobalt_tech"
    defaultTarget: "ppt-both"
```
