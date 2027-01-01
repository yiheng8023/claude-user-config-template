# claude-user-config-template

[English](README.md) | 简体中文

公开安全的 Claude Code 用户配置模板，可独立创建私有配置仓。模板承载可复用结构、
零依赖状态行、跨入口目录脚手架与验证；真实记忆和个人指令只在私仓维护。凭据、账号状态和机器路径只留本机。

## 开始使用

需要 Git、Python 3.11+、Node.js 22+。先创建自己的私有派生仓并替换 `CLAUDE.md` 占位内容。

```bash
python -B scripts/verify.py --public
python -B scripts/install.py --dry-run
python -B scripts/install.py
```

默认只补缺失文件（`CLAUDE.md`、`statusline.js`、`rules/`、`agents/`、`commands/`、`skills/`、`hooks/`）
与字段，保留本机文件、供应商凭据、权限清单、插件选择和已有 MCP。不部署凭据占位符或禁用的 MCP 示例；
Windows 下会对新写入的 `npx` / `uvx` MCP 自动包装 `cmd /c`；缺少本机环境变量的服务暂缓配置。
审查仓库更新后，需要显式覆盖文件时：

```bash
python -B scripts/install.py --overwrite-files --dry-run
python -B scripts/install.py --overwrite-files
```

每个不同的原文件会生成唯一 `.bak-<时间戳>` 备份；不删除额外的规则、子智能体、命令、技能或 hooks。
settings 仍然只补缺失，不重设本机偏好。备份可能含本机凭据，仅留在本机并被 Git 排除；
回滚时恢复对应备份。部署时让供应商工具等其它写入者空闲：写前比较能识别普通冲突，不等于锁住外部进程。
Hook 修改后重启 Claude Code。拒绝符号链接和 Windows junction；可用 `--claude-home` / `--mcp-config` 选择目标。

## CLI、Desktop 与 IDE 三入口对齐

| 体验 / 入口面 | 配置位置 | 对齐范围 |
| --- | --- | --- |
| 指令、规则、子智能体、commands/skills、hooks、权限、`attribution`、`pluginConfigs`、用户级插件 | `~/.claude/`（`CLAUDE.md`、`rules/`、`agents/`、`commands/`、`skills/`、`hooks/`、`settings.json`） | CLI 与 Desktop 本地 Code 共用文件，实际加载情况需在各端和 IDE 分别核对。 |
| 工程用途 MCP | 用户级 `~/.claude.json`，项目级 `.mcp.json`。 | 本地 Code 与 CLI 共用来源，逐端检查信任和连接状态。 |
| 终端专属能力 | `statusLine`、Agent Teams、`-p` 脚本模式 | 仅 CLI。 |
| Desktop Chat / Cowork 与界面状态 | 应用连接器与 `claude_desktop_config.json`、文件夹权限模式记忆 | 仅 Desktop（`claude_desktop_config.json` 中的本机 MCP 也会被本地 Code 读取）。 |
| IDE 扩展（VS Code / JetBrains） | 内联 diff、面板与编辑器控件 | 仅扩展 UI，无需维护第二套配置文件。 |

日常安装不写 Desktop。恢复时先退出 Desktop，使用本机已审查的完整偏好文件和实际配置目录。
`python -B scripts/install.py --desktop-config FILE --desktop-dir DIR --dry-run` 预览后去掉 `--dry-run`。
这会备份并整体替换指定目录里的 `claude_desktop_config.json`。第三方模式或 Windows 多目录时
须明确目标。不要选择部署模式文件、供应商配置或仓库样例。凭据和备份只留本机。

供应商路由、Desktop 模型选择和
文件夹权限模式可能不同。用同一目录打开两端，通过 `/status` 对照配置、模型与插件/MCP 清单。
Desktop 应用、其 Code 运行时、IDE 扩展与独立 CLI 各自更新。
参见 [Claude Code 桌面配置文档](https://code.claude.com/docs/en/desktop#shared-configuration)。

### 三端核对

- CLI、本机 Desktop Code 与本机 VS Code 扩展优先共用用户配置。在同一项目开新会话，核对指令、权限、
  模型和推理强度，再等 MCP 完成连接后比较用户级插件与服务。内置工具、界面状态和远程环境单独核对。
- VS Code 通过共享 `env` 读取供应商设置。检查 `claudeCode.environmentVariables` 与工作区覆盖。
  已使用外部认证时可设置 `claudeCode.disableLoginPrompt`，无需复制密钥。
- 第三方 Desktop 的 `defaultModelEffort` 可以和共享 `effortLevel` 对齐。它也影响 Chat 和 Cowork，
  手动选择的偏好可能优先。恢复偏好文件不会恢复网关或模型映射。

[VS Code 配置](https://code.claude.com/docs/en/vs-code) · [Desktop 模型与推理强度](https://claude.com/docs/third-party/claude-desktop/models)

## 目录结构

```text
CLAUDE.md                         可替换的公开安全指令
rules/README.md                   模块化规则放置说明（~/.claude/rules/）
agents/README.md                  自定义子智能体放置说明（~/.claude/agents/）
commands/README.md                命令与技能放置说明
config/settings.example.json      不绑定供应商的设置（attribution/deny）
config/mcp-servers.example.json   禁用的 MCP 占位示例
config/plugins.example.json       默认空插件集合
config/repository-policy.json     公私仓验证策略
config/claude_desktop_config.example.json
hooks/settings-guard.js           仅补缺失 env 的守护器
hooks/guarded-fields.example.json 默认空的显式声明示例
memory/README.md                  记忆边界说明
docs/                             公私边界与派生仓说明
scripts/install.py                增量安装／skills、rules、agents 与 Windows MCP 包装
scripts/plugins.py                用户级插件检查与恢复（@builtin 过滤 + 显式 --yes）
scripts/verify.py                 结构、JSON、frontmatter、断链与公开边界校验
tests/                            安装器、校验器、状态行与 Hook 回归测试
statusline.js                     零依赖状态行（--no-optional-locks）
```

## 插件与守护器

私有清单和 `enabledPlugins` 只记录新机默认恢复的插件，完整目录交给 Claude 查找。
有明确用途的候选可放入 `optionalPlugins`，或在具体项目用 local scope 按需安装。
`--include-optional` 会选中全部可选项。用户级恢复面向本机共享的 Code 客户端。
支持账号同步的登录下，账号插件可单向同步到 CLI。
参见 [插件作用域](https://code.claude.com/docs/en/discover-plugins#choose-an-install-scope)与
[账号插件同步](https://support.claude.com/en/articles/13837440-use-plugins-in-claude)。

```bash
python -B scripts/plugins.py --check
python -B scripts/plugins.py --install --dry-run
python -B scripts/plugins.py --install
```

用 `--only 完整插件ID` 单独选择清单内的默认或可选插件，可重复指定。`--include-optional` 会一次选中全部。
脚本只管理 user 作用域，排除 `@builtin` 和 `@synced`，保留未选中的安装。新装或启用后会重新查询 CLI，
状态不明时返回非零。它会先核对第三方市场，带固定 `ref` 的来源应在私仓通过 `extraKnownMarketplaces` 配置。
所有市场的安装命令都不再自动接受执行额外命令。只有审查过来源和命令后才使用 `--yes`，最好配合 `--only`。

公仓不注册 Hook、不指定会话保留期，指令发现遵循客户端默认值。私有派生仓需要守护器时，
按 [Hook 配置](hooks/README.md) 显式启用。要提供按需 MCP，在私仓用真实服务替换禁用样例，
删除 `disabled` 并标记 `"_optional": true`，用 `python -B scripts/install.py --with-mcp NAME --dry-run` 预览。
升级时旧 Hook 和双读偏好原样保留，请在用户设置内单独复核。

## 私仓调优思路

- **`attribution` 对象形式**：推荐 `{"commit": "", "pr": "", "sessionUrl": false}`，
  跨混合版本兼容并显式关闭云端会话 URL。
- **敏感文件拒绝读取**：`permissions.deny` 默认拒绝读取 `.env`、`.env.local`、`.env.production`、
  `*.pem`、`*.key`（放行 `.env.example`）。
- **跨宿主双读 `AGENTS.md`**：设置
  `pluginConfigs["cc-plugin-agents-md@builtin"].options.instructionFiles = "claude-md-and-agents-md"`
  使 Claude 原生同时读取 `CLAUDE.md` 与 `AGENTS.md`。
- 默认保留客户端压缩策略，按实际网关容量核对上下文窗口。文件拒读规则无法隔离 shell 或 MCP。

- **子智能体分档 vs 强锁**：`CLAUDE_CODE_SUBAGENT_MODEL_FORCE=1` 是预算锁；
  若使用按角色分档的 `agents/`（`model` + `effort` frontmatter），建议设为 `"0"`。
- **Windows 原生 PowerShell 工具**：如需启用 `CLAUDE_CODE_USE_POWERSHELL_TOOL`，应同步对齐
  `permissions.allow` 与安全 Hook。
- **状态行**：`statusline.js` 通过 `execFileSync` 调用 `git --no-optional-locks` 并设 `windowsHide: true`，
  防止索引锁竞争与 Windows 弹窗闪烁。

参照[官方环境变量](https://code.claude.com/docs/en/env-vars)与[权限说明](https://code.claude.com/docs/en/permissions)核对。
CC Switch 为可选的本机供应商/MCP 工具；模板不依赖它，不存其数据库、凭据、模型映射或本机网关。

## 验证和公私边界

```bash
python -B scripts/verify.py --public
python -B -m unittest discover -s tests -p "test_*.py" -v
node --test tests/*.test.js
```

CI 使用 SHA 固定版本的 Actions（`checkout@v7.0.1`、`setup-python@v7.0.0`、`setup-node@v6.5.0`）
与 Node 24，在 `ubuntu-latest`（`3.13`、`3.14`、`3.15`）、`windows-latest`（`3.13`、`3.15`）、
`macos-latest`（`3.13`、`3.15`）显式运行公开策略及行为检查。公开策略解析 JSON、校验插件集合与
marketplace 声明、Hook 脚本存在性、guarded-fields 契约、agent frontmatter 与相对链接，
拒绝私人记忆/私有 Hook 和具体机器路径，并扫描常见凭据格式（覆盖 `sk-ant-*`、`sk-proj-*`、`sk-live-*`、
`sk-test-*`、`sk-or-v1-*`、`sk_live_*`、`sk_test_*`、`sk-*`、`AIza*`、`hf_*`、`npm_*`、
GitHub/AWS/Slack token、私钥块、JWT 与 JSON 凭据字面量）且不打印命中载荷。它不等于完整的机密信息分类器。

私有派生仓应明确把 `config/repository-policy.json` 改为 `private`，运行 `verify.py --private`，
并修改其自己的 CI 参数。派生仓必须保持私有。对本公开模板的贡献始终通过 `--public`，修改策略文件无法绕过 CI 的显式公开检查。

[公私边界](docs/public-private-boundary.md) · [私仓搭建](docs/private-repo-setup.md) · [仓库关系](docs/relationship-map.md)
