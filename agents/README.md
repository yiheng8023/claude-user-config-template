# Custom Subagents

Place public-safe custom subagent definitions here (`agents/<name>.md`). When
installed to `~/.claude/agents/`, they are shared automatically across the
Claude Code CLI, Desktop local Code tab and IDE extensions (VS Code / JetBrains).

Each file must start with YAML frontmatter containing non-empty `name` and
`description` fields. Optional Claude Code fields include `disallowedTools`,
`tools`, `model` and `effort`. Keep personal workflows and secrets out of the
public template.
