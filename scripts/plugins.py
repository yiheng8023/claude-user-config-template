#!/usr/bin/env python3
"""Check or restore the Claude Code plugin set declared in config/plugins.example.json.

  python3 scripts/plugins.py --check      report missing/disabled plugins (exit 1 on drift)
  python3 scripts/plugins.py --install    install missing plugins and enable disabled ones
  python3 scripts/plugins.py --install --include-optional
  python3 scripts/plugins.py --install --yes
  python3 scripts/plugins.py --install --dry-run
                                         print the commands without running them

Plugin bodies live in ~/.claude/plugins/, not in this repository. install.py
restores settings.json (which lists enabledPlugins); this script restores the
plugin bodies themselves.

Requires the `claude` CLI on PATH. Versions are not pinned here: the active
marketplace snapshot decides. Marketplace/ref choices belong to configuration.
Non-official marketplaces never receive implicit -y unless --yes is passed.
"""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MANIFEST = ROOT / "config" / "plugins.example.json"
SETTINGS_EXAMPLE = ROOT / "config" / "settings.example.json"
CLAUDE_HOME = Path.home() / ".claude"
TRUSTED_AUTO_ACCEPT_MARKETPLACES = frozenset({"claude-plugins-official"})


def load_manifest(include_optional: bool = False) -> list[str]:
    data = json.loads(MANIFEST.read_text(encoding="utf-8-sig"))
    plugins = data.get("plugins", [])
    if include_optional:
        plugins = [*plugins, *data.get("optionalPlugins", [])]
    if not isinstance(plugins, list) or not all(isinstance(p, str) for p in plugins):
        raise SystemExit("plugins.example.json: 'plugins' must be a list of strings")
    return plugins


def load_extra_marketplaces() -> dict[str, dict]:
    if not SETTINGS_EXAMPLE.is_file():
        return {}
    try:
        data = json.loads(SETTINGS_EXAMPLE.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError):
        return {}
    raw = data.get("extraKnownMarketplaces") if isinstance(data, dict) else None
    if not isinstance(raw, dict):
        return {}
    return {k: v for k, v in raw.items() if isinstance(k, str) and isinstance(v, dict)}


def plugin_marketplace(plugin_id: str) -> str:
    return plugin_id.split("@", 1)[1] if "@" in plugin_id else ""


def marketplace_add_target(spec: dict) -> tuple[str | None, bool]:
    src = spec.get("source")
    if not isinstance(src, dict):
        return None, False
    has_ref = bool(src.get("ref"))
    kind = src.get("source")
    if kind == "github" and isinstance(src.get("repo"), str) and src["repo"]:
        return src["repo"], has_ref
    if kind == "git" and isinstance(src.get("url"), str) and src["url"]:
        return src["url"], has_ref
    if kind == "directory" and isinstance(src.get("path"), str) and src["path"]:
        return src["path"], has_ref
    return None, has_ref


def claude_bin() -> str:
    for name in ("claude", "claude.cmd", "claude.exe"):
        found = shutil.which(name)
        if found:
            return found
    raise SystemExit("claude CLI not found on PATH; install Claude Code first")


def run_claude(args: list[str], json_out: bool = True) -> subprocess.CompletedProcess:
    cmd = [claude_bin(), "plugin", *args]
    if json_out and args[0] != "list":
        cmd.append("--json")
    return subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")


def _extract_marketplace_names(data: object) -> set[str]:
    names: set[str] = set()
    entries: list[object] = []
    if isinstance(data, list):
        entries = data
    elif isinstance(data, dict):
        raw_list = data.get("marketplaces")
        if isinstance(raw_list, list):
            entries = raw_list
        else:
            for key in data:
                if isinstance(key, str) and key:
                    names.add(key)
            return names
    for item in entries:
        if isinstance(item, str) and item:
            names.add(item)
        elif isinstance(item, dict):
            name = item.get("name") or item.get("id")
            if isinstance(name, str) and name:
                names.add(name)
    return names


def registered_marketplaces() -> set[str]:
    try:
        proc = run_claude(["marketplace", "list", "--json"], json_out=False)
        if proc.returncode == 0:
            return _extract_marketplace_names(json.loads(proc.stdout))
    except Exception:
        pass
    registry = CLAUDE_HOME / "plugins" / "known_marketplaces.json"
    if not registry.exists():
        return set()
    try:
        data = json.loads(registry.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError):
        return set()
    return set(data.keys()) if isinstance(data, dict) else set()


def installed_from_cli() -> dict[str, dict]:
    proc = run_claude(["list", "--json"], json_out=False)
    if proc.returncode != 0:
        raise RuntimeError((proc.stderr or proc.stdout or "").strip() or "claude plugin list failed")
    data = json.loads(proc.stdout)
    entries = data if isinstance(data, list) else data.get("installed", [])
    return {
        e["id"]: e
        for e in entries
        if isinstance(e, dict)
        and isinstance(e.get("id"), str)
        and e.get("id")
        and e.get("scope") == "user"
        and not e["id"].endswith("@builtin")
    }


def installed_from_files() -> dict[str, dict]:
    """Fallback for a broken/old CLI: read the plugin registry and settings."""
    out: dict[str, dict] = {}
    registry = CLAUDE_HOME / "plugins" / "installed_plugins.json"
    if registry.exists():
        data = json.loads(registry.read_text(encoding="utf-8-sig"))
        for name, records in (data.get("plugins") or {}).items():
            for rec in records:
                if rec.get("scope") != "user":
                    continue
                out[name] = {"id": name, "version": rec.get("version"), "enabled": None}
    enabled = {}
    settings = CLAUDE_HOME / "settings.json"
    if settings.exists():
        try:
            enabled = (json.loads(settings.read_text(encoding="utf-8-sig")) or {}).get("enabledPlugins", {})
        except Exception:
            enabled = {}
    for name, rec in out.items():
        rec["enabled"] = bool(enabled.get(name, False))
    return out


def installed_plugins() -> dict[str, dict]:
    try:
        return installed_from_cli()
    except Exception:
        print("(claude plugin list unavailable; falling back to user-scope files)")
        return installed_from_files()


def main() -> int:
    args = sys.argv[1:]
    install = "--install" in args
    dry_run = "--dry-run" in args
    auto_yes = "--yes" in args
    desired = load_manifest("--include-optional" in args)
    if not desired:
        print("No plugins declared for this selection.")
        return 0

    custom_markets = sorted({
        m for p in desired
        if (m := plugin_marketplace(p))
        and m not in TRUSTED_AUTO_ACCEPT_MARKETPLACES
        and m != "builtin"
    })
    missing_markets: list[str] = []
    declared_markets: dict[str, dict] = {}
    if custom_markets:
        known_markets = registered_marketplaces()
        declared_markets = load_extra_marketplaces()
        missing_markets = [m for m in custom_markets if m not in known_markets]

    installed = installed_plugins()

    missing = [p for p in desired if p not in installed]
    disabled = [p for p in desired if p in installed and installed[p].get("enabled") is False]
    extra = sorted(p for p in installed if p not in desired)

    print(f"declared={len(desired)} installed={len(installed)} missing={len(missing)} disabled={len(disabled)}")
    for m in missing_markets:
        print(f"  MISSING MARKETPLACE {m}")
    for p in desired:
        rec = installed.get(p)
        if rec is None:
            print(f"  MISSING  {p}")
        elif rec.get("enabled") is False:
            print(f"  DISABLED {p}  ({rec.get('version')})")
        else:
            print(f"  OK       {p}  ({rec.get('version')})")
    if extra:
        print("installed but not declared (left untouched):")
        for p in extra:
            print(f"  EXTRA    {p}  ({installed[p].get('version')})")

    if not install:
        return 1 if (missing or disabled or missing_markets) else 0

    failed = False
    unready_markets: set[str] = set()
    for m in missing_markets:
        spec = declared_markets.get(m)
        if spec is None:
            print(f"FAILED marketplace {m}: not declared in config/settings.example.json extraKnownMarketplaces")
            failed = True
            unready_markets.add(m)
            continue
        target, has_ref = marketplace_add_target(spec)
        if has_ref:
            print(f"FAILED marketplace {m}: pinned ref is not supported by 'claude plugin marketplace add'; configure extraKnownMarketplaces via scripts/install.py")
            failed = True
            unready_markets.add(m)
            continue
        if not target:
            print(f"FAILED marketplace {m}: unsupported or missing source in extraKnownMarketplaces")
            failed = True
            unready_markets.add(m)
            continue
        if dry_run:
            print(f"[dry-run] claude plugin marketplace add {target} --scope user --json")
            continue
        proc = run_claude(["marketplace", "add", target, "--scope", "user"], json_out=True)
        if proc.returncode != 0:
            print(f"FAILED marketplace add {m}")
            print((proc.stderr or proc.stdout or "").strip()[:500])
            failed = True
            unready_markets.add(m)
        else:
            print(f"added marketplace {m}")

    if dry_run:
        for p in missing:
            if plugin_marketplace(p) in unready_markets:
                continue
            use_yes = auto_yes or (plugin_marketplace(p) in TRUSTED_AUTO_ACCEPT_MARKETPLACES)
            yes_flag = " -y" if use_yes else ""
            print(f"[dry-run] claude plugin install {p} --scope user{yes_flag}")
        for p in disabled:
            print(f"[dry-run] claude plugin enable {p} --scope user")
        return 1 if failed else 0

    for p in missing:
        if plugin_marketplace(p) in unready_markets:
            continue
        cmd_args = ["install", p, "--scope", "user"]
        if auto_yes or (plugin_marketplace(p) in TRUSTED_AUTO_ACCEPT_MARKETPLACES):
            cmd_args.append("-y")
        proc = run_claude(cmd_args)
        ok = proc.returncode == 0
        print(("installed " if ok else "FAILED install ") + p)
        if not ok:
            failed = True
            print((proc.stderr or proc.stdout or "").strip()[:500])
    for p in disabled:
        proc = run_claude(["enable", p, "--scope", "user"])
        ok = proc.returncode == 0
        print(("enabled " if ok else "FAILED enable ") + p)
        if not ok:
            failed = True
            print((proc.stderr or proc.stdout or "").strip()[:500])
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
