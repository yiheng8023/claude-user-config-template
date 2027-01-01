# claude-user-config-template

English | [简体中文](README.zh-CN.md)

Public-safe template for a private Claude Code user-configuration repository.
It supplies reusable structure, zero-dependency status line, cross-surface
scaffolding and validation. Keep real memory, personal guidance and private
commands in a private repository. Credentials, account state and machine paths stay local.

## Start here

Requires Git, Python 3.11+ and Node.js 22+.

```bash
python -B scripts/verify.py --public
python -B scripts/install.py --dry-run
python -B scripts/install.py
```

First create your private derivative and replace the placeholder `CLAUDE.md`.
The installer deploys missing files (`CLAUDE.md`, `statusline.js`, `rules/`,
`agents/`, `commands/`, `skills/`, `hooks/`) and missing settings while
retaining existing local files, provider credentials, permission lists, plugin
choices and MCP entries. It skips credential placeholders and disabled MCP
examples. On Windows, newly added `npx` and `uvx` MCP entries are wrapped as
`cmd /c <cmd> ...`. Missing MCP environment variables defer that server until
configured locally.

After reviewing repository file changes:

```bash
python -B scripts/install.py --overwrite-files --dry-run
python -B scripts/install.py --overwrite-files
```

Explicit replacement backs up each differing existing file beside it using a
unique `.bak-<timestamp>` name. Unrelated files in `rules/`, `agents/`,
`commands/`, `skills/` and `hooks/` are never deleted. Settings still use a
missing-only merge. Backups can contain local secrets and remain local, excluded
from Git. Restore the corresponding backup to roll back. Use idle configuration
writers during restore: compare-before-write detects ordinary conflicts but
does not lock external provider tools. Restart Claude Code after changing hooks.
Linked sources/destinations, including junctions, are refused. `--claude-home`
and `--mcp-config` select explicit destinations.

## CLI, Desktop and IDE alignment

| Experience / surface | Configuration | Alignment scope |
| --- | --- | --- |
| Instructions, rules, subagents, commands/skills, hooks, permissions, `attribution`, `pluginConfigs`, user plugins | `~/.claude/` (`CLAUDE.md`, `rules/`, `agents/`, `commands/`, `skills/`, `hooks/`, `settings.json`) | Local CLI and Desktop Code share files. Verify effective behavior separately in each client and IDE. |
| Engineering MCP servers | User level in `~/.claude.json`; project level in `.mcp.json`. | Shared by local Code and CLI. Check trust and connectivity per client. |
| Terminal-only features | `statusLine`, Agent Teams, `-p` scripting mode | CLI only. |
| Desktop Chat / Cowork and UI state | App connectors and `claude_desktop_config.json`, per-folder permission mode memory | Desktop only (local MCP in `claude_desktop_config.json` also reaches local Code). |
| IDE extensions (VS Code / JetBrains) | Inline diffs, panels and editor controls | Extension UI only; no separate config set needed. |

Normal installation leaves Desktop untouched. Quit Desktop before restoring a reviewed, complete local
preferences file. Preview with `python -B scripts/install.py --desktop-config FILE --desktop-dir DIR --dry-run`.
Omit `--dry-run` to back up and replace `claude_desktop_config.json` in that directory. Specify the active
directory for third-party mode or ambiguous Windows locations. Keep backups local. Never use the deployment
selector, a provider profile or the example file as the source.

Provider routing, the Desktop model picker and
folder permission mode can differ. Compare `/status` in the same folder across
CLI and Desktop and check their plugin and MCP inventories. The Desktop app,
its internal Code runtime, IDE extensions and CLI update independently. For
details, see
[Claude Code desktop configuration](https://code.claude.com/docs/en/desktop#shared-configuration).

### Check local client alignment

- Start new sessions in the same project in the CLI, Desktop Code and VS Code. Compare instructions, permissions,
  model and effort. Wait for MCP connections before comparing servers and user plugins. Check bundled tools,
  UI preferences and remote environments separately.
- Keep provider variables in shared user `env`. Review VS Code workspace overrides and
  `claudeCode.environmentVariables`. With external authentication, consider `claudeCode.disableLoginPrompt`
  without duplicating credentials.
- Third-party Desktop can align `defaultModelEffort` with shared `effortLevel`. This also affects Chat and Cowork.
  Remembered choices may take precedence. Restoring preferences does not restore gateways or model mappings.

[VS Code settings](https://code.claude.com/docs/en/vs-code) · [Desktop models and effort](https://claude.com/docs/third-party/claude-desktop/models)

## Layout

```text
CLAUDE.md                         Replaceable public-safe global guidance
rules/README.md                   Modular rules placement guidance (~/.claude/rules/)
agents/README.md                  Custom subagents placement guidance (~/.claude/agents/)
commands/README.md                Slash command and skills placement guidance
config/settings.example.json      Provider-neutral settings (attribution, deny)
config/mcp-servers.example.json   Disabled MCP placeholder
config/plugins.example.json       Empty plugin set
config/repository-policy.json     Public/private verification policy
config/claude_desktop_config.example.json
hooks/settings-guard.js           Missing-env guardian (no permission grants)
hooks/guarded-fields.example.json Empty opt-in declaration example
memory/README.md                  Memory boundary placeholder
docs/                             Private setup and public/private boundaries
scripts/install.py                Additive installer; skills/rules/agents + Windows MCP wrap
scripts/plugins.py                User-scope plugin check/restore (@builtin filter + explicit --yes)
scripts/verify.py                 Structure, JSON, frontmatter, links and public-safety checks
tests/                            Installer, validator, statusline and hook regression tests
statusline.js                     Zero-dependency status line (--no-optional-locks)
```

## Plugins and guardian

Add the plugins you want on fresh user restores to the private manifest and
`enabledPlugins`. Browse the full catalog in Claude. Put selected extras in
`optionalPlugins` or install them at local scope in a specific repository.
`--include-optional` selects the whole optional set. User-scope restore checks
apply to the shared local Code clients. Account plugins can also sync one way
into the CLI under supported Claude account sign-in. See
[plugin scopes](https://code.claude.com/docs/en/discover-plugins#choose-an-install-scope)
and [account plugin sync](https://support.claude.com/en/articles/13837440-use-plugins-in-claude).

```bash
python -B scripts/plugins.py --check
python -B scripts/plugins.py --install --dry-run
python -B scripts/plugins.py --install
```

Use `--only plugin@marketplace` to select a declared default or optional plugin. Repeat for a subset,
or use `--include-optional` for all. The script checks user scope, excludes `@builtin` and `@synced`,
and leaves other installations alone. It rechecks CLI enablement after changes and fails on unknown state.
It checks third-party marketplace registration first. Configure pinned refs via `extraKnownMarketplaces`
in your private settings. No marketplace receives automatic approval for extra commands.
Use `--yes` only after reviewing the source and command, preferably with `--only`.

The public template registers no hooks, leaves session retention to the client and uses native instruction
discovery. To opt in, see [guardian setup](hooks/README.md). To offer an optional MCP in a private fork,
replace the placeholder, remove `disabled`, set `"_optional": true` and preview with
`python -B scripts/install.py --with-mcp NAME --dry-run`. Review any existing startup hooks and dual-file
preferences separately. Upgrades preserve them.

## Tuning decisions for private derivatives

Keep decisions tied to the actual provider and workload:

- **Attribution**: prefer the object form
  `{"commit": "", "pr": "", "sessionUrl": false}` to disable remote session URL
  trailers across mixed CLI versions.
- **Secret read denials**: `permissions.deny` blocks direct reads of real secret
  files (`Read(**/.env)`, `Read(**/.env.local)`, `Read(**/.env.production)`,
  `Read(**/*.pem)`, `Read(**/*.key)`) while keeping `.env.example` readable.
- **Cross-agent instructions**: enabling
  `pluginConfigs["cc-plugin-agents-md@builtin"].options.instructionFiles = "claude-md-and-agents-md"`
  lets Claude read both `CLAUDE.md` and `AGENTS.md`.
- Keep native compaction until you verify gateway capacity. File-tool deny rules cannot isolate shell or MCP access.

- **Subagent models**: forcing a single model via
  `CLAUDE_CODE_SUBAGENT_MODEL_FORCE=1` is a budget guard; set `"0"` when using
  role-tiered custom `agents/` (`model` + `effort` frontmatter) so each agent
  uses its declared tier.
- **Windows shell**: if enabling the native `PowerShell` tool, align
  `permissions.allow` and guard hooks accordingly (the template does not force
  `CLAUDE_CODE_USE_POWERSHELL_TOOL`).
- **Status line**: `statusline.js` calls `git --no-optional-locks` via
  `execFileSync` with `windowsHide: true` to avoid index lock contention and
  Windows console flicker.

Verify tradeoffs against the
[official environment reference](https://code.claude.com/docs/en/env-vars) and
[permission reference](https://code.claude.com/docs/en/permissions). CC Switch is
optional local provider/MCP tooling; this template does not require it or store
its database, credentials, provider mappings or local gateway.

## Verification and repository boundary

```bash
python -B scripts/verify.py --public
python -B -m unittest discover -s tests -p "test_*.py" -v
node --test tests/*.test.js
```

CI runs the explicit public gate and behavioral checks using SHA-pinned Actions
(`checkout@v7.0.1`, `setup-python@v7.0.0`, `setup-node@v6.5.0`) and Node 24
across `ubuntu-latest` (`3.13`, `3.14`, `3.15`), `windows-latest` (`3.13`,
`3.15`) and `macos-latest` (`3.13`, `3.15`). The public gate parses JSON, checks
plugin-set and marketplace consistency, validates hook scripts, guarded-fields
declarations, agent frontmatter and relative Markdown links, rejects private
memory/hooks and concrete machine paths, and scans selected credential formats
(including `sk-ant-*`, `sk-proj-*`, `sk-live-*`, `sk-test-*`, `sk-or-v1-*`,
`sk_live_*`, `sk_test_*`, `sk-*`, `AIza*`, `hf_*`, `npm_*`, GitHub/AWS/Slack
tokens, private keys, JWTs and JSON credential literals) without printing
matched payloads. It is not a complete confidential-information classifier.

For a private derivative, intentionally change `config/repository-policy.json`
to `private` and run `python -B scripts/verify.py --private`; replace its CI flag
too. Keep the derivative private. Public contributions always pass `--public`;
changing a local policy file does not bypass that CI gate.

[Public/private boundary](docs/public-private-boundary.md) ·
[Private setup](docs/private-repo-setup.md) ·
[Repository relationship](docs/relationship-map.md)
