#!/usr/bin/env python3
"""Validate repository structure, JSON contracts and public/private boundaries."""
from __future__ import annotations
import argparse
import json
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REQUIRED = ['CLAUDE.md', 'README.md', 'README.zh-CN.md', 'statusline.js',
            'scripts/install.py', 'scripts/plugins.py', 'scripts/verify.py',
            'config/settings.example.json', 'config/mcp-servers.example.json',
            'config/plugins.example.json', 'config/claude_desktop_config.example.json',
            'config/repository-policy.json', '.github/workflows/validate.yml']
PATTERNS = [
    (re.compile(r'sk-ant-[A-Za-z0-9_-]{16,}'), 'Anthropic key'),
    (re.compile(r'sk-(?:proj|live|test|or-v1)-[A-Za-z0-9_-]{16,}'), 'prefixed API key'),
    (re.compile(r'sk_(?:live|test)_[A-Za-z0-9]{16,}'), 'Stripe key'),
    (re.compile(r'sk-[A-Za-z0-9]{20,}'), 'API key'),
    (re.compile(r'AIza[0-9A-Za-z_-]{35}'), 'Google API key'),
    (re.compile(r'hf_[A-Za-z0-9]{20,}'), 'Hugging Face token'),
    (re.compile(r'npm_[A-Za-z0-9]{20,}'), 'npm token'),
    (re.compile(r'gh[pousr]_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,}'), 'GitHub token'),
    (re.compile(r'AKIA[0-9A-Z]{16}'), 'AWS key id'),
    (re.compile(r'xox[baprs]-[A-Za-z0-9-]{10,}'), 'Slack token'),
    (re.compile(r'-----BEGIN [A-Z ]*PRIVATE KEY-----'), 'private key'),
    (re.compile(r'eyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}'), 'JWT'),
    (re.compile(r'"(?:password|secret|token|api[_-]?key)"\s*:\s*"(?!<SET_LOCALLY|__|\$\{|<)[^"]{6,}"',re.I), 'literal credential'),
]
MACHINE_PATH = re.compile(r'\b[A-Za-z]:[\\/](?![<_*])[^\s"\'<>]+|/(?:Users|home)/(?!(?:<|__|\*))[A-Za-z0-9_.-]+/')
FORBIDDEN = {'projects','sessions','shell-snapshots','session-env','telemetry','cache','backups'}
SUFFIXES = {'.db','.sqlite','.pem','.key','.p12','.pfx','.log'}


def _iter_hook_commands(node):
    if isinstance(node, dict):
        cmd = node.get('command')
        if isinstance(cmd, str):
            yield cmd
        for value in node.values():
            yield from _iter_hook_commands(value)
    elif isinstance(node, list):
        for item in node:
            yield from _iter_hook_commands(item)


def _has_valid_agent_frontmatter(text: str) -> bool:
    normalized = text.replace('\r\n', '\n')
    if not normalized.startswith('---\n'):
        return False
    end = normalized.find('\n---', 3)
    if end == -1:
        return False
    after = normalized[end + 4:]
    if after and not after.startswith('\n'):
        return False
    block = normalized[4:end] if end > 4 else ''
    fields = {}
    for line in block.splitlines():
        if not line.strip() or line.lstrip().startswith('#'):
            continue
        match = re.match(r'^([A-Za-z_][A-Za-z0-9_-]*):\s*(.*)$', line)
        if match:
            fields[match.group(1)] = match.group(2).strip().strip('"').strip("'")
    return bool(fields.get('name')) and bool(fields.get('description'))


def files(root):
    if (root/'.git').exists():
        proc=subprocess.run(['git','-C',str(root),'ls-files','-z','--cached','--others','--exclude-standard'],capture_output=True,check=True)
        return sorted({root / p for p in proc.stdout.decode('utf-8').split('\0') if p})
    return sorted(p for p in root.rglob('*') if '.git' not in p.parts and '__pycache__' not in p.parts and p.is_file())


def installable_id(value):
    return (isinstance(value, str)
            and re.fullmatch(r'[A-Za-z0-9_][A-Za-z0-9_.-]*@[A-Za-z0-9_][A-Za-z0-9_.-]*', value)
            and not value.endswith(('@builtin', '@synced')))


def validate(root: Path, public: bool) -> list[str]:
    errors=[]
    for name in REQUIRED:
        if not (root/name).is_file(): errors.append('missing: '+name)
    documents={}
    markdown_docs=[]
    for file in files(root):
        rel=file.relative_to(root).as_posix()
        if file.is_symlink() or (hasattr(file,'is_junction') and file.is_junction()):
            errors.append('linked file: '+rel);continue
        if not file.is_file(): continue
        try: text=file.read_text(encoding='utf-8')
        except UnicodeError:
            errors.append('unexpected binary/non-UTF8 file: '+rel);continue
        for regex,label in PATTERNS:
            if regex.search(text): errors.append(label+': '+rel)
        if file.suffix=='.json':
            try: documents[rel]=json.loads(text)
            except ValueError: errors.append('invalid JSON: '+rel)
        elif file.suffix=='.md' and any(rel.startswith(p) for p in ('rules/','agents/','commands/','skills/')) and rel not in {'rules/README.md','agents/README.md','commands/README.md','skills/README.md'}:
            markdown_docs.append((file,rel,text))
        if public:
            if rel.lower().startswith('memory/') and rel!='memory/README.md': errors.append('private memory: '+rel)
            if any(part.lower() in FORBIDDEN for part in file.relative_to(root).parts) or file.suffix.lower() in SUFFIXES: errors.append('private runtime file: '+rel)
            if MACHINE_PATH.search(text): errors.append('machine path: '+rel)
    if public:
        for rel in ('hooks/memory-sync.js','hooks/memory-sync-config.json'):
            if (root/rel).exists(): errors.append('private hook not allowed in public repo: '+rel)
    settings=documents.get('config/settings.example.json',{})
    manifest=documents.get('config/plugins.example.json',{})
    if not isinstance(settings,dict) or not isinstance(manifest,dict):
        errors.append('settings/plugin manifest must be objects');return errors
    plugins=manifest.get('plugins',[]);enabled=settings.get('enabledPlugins',{})
    plugins_synced=False
    if not isinstance(plugins,list) or not all(installable_id(p) for p in plugins):
        errors.append('invalid plugin IDs')
    elif len(plugins)!=len(set(plugins)) or not isinstance(enabled,dict) or set(plugins)!={k for k,v in enabled.items() if v is True}:
        errors.append('plugin manifest and enabledPlugins differ')
    else:
        plugins_synced=True
    optional=manifest.get('optionalPlugins',[])
    optional_valid=False
    if not isinstance(optional,list) or not all(installable_id(p) for p in optional):
        errors.append('invalid optional plugin IDs')
    elif len(optional)!=len(set(optional)) or (isinstance(plugins,list) and any(p in plugins for p in optional)):
        errors.append('duplicate default/optional plugin IDs')
    else:
        optional_valid=True
    if plugins_synced and optional_valid:
        extra_markets=settings.get('extraKnownMarketplaces',{})
        declared_markets=set(extra_markets.keys()) if isinstance(extra_markets,dict) else set()
        for market in sorted({p.split('@',1)[1] for p in (*plugins,*optional) if p.split('@',1)[1] != 'claude-plugins-official'}):
            if market not in declared_markets:
                errors.append('undeclared marketplace: '+market)
    for cmd in _iter_hook_commands(settings.get('hooks',{})):
        for hook_name in re.findall(r'__CLAUDE_HOME__/hooks/([^\s"\']+)',cmd):
            if not (root/'hooks'/hook_name).is_file():
                errors.append('missing hook script: hooks/'+hook_name)
    for rel in ('hooks/guarded-fields.json','hooks/guarded-fields.example.json'):
        if rel not in documents: continue
        gd=documents[rel]
        if not isinstance(gd,dict):
            errors.append('JSON object required: '+rel);continue
        perms=gd.get('permissions_allow')
        if perms is not None and (not isinstance(perms,list) or len(perms)>0):
            errors.append('nonempty guarded permissions_allow: '+rel)
        genv=gd.get('env',{})
        if not isinstance(genv,dict) or not all(isinstance(k,str) and isinstance(v,str) for k,v in genv.items()):
            errors.append('invalid guarded env: '+rel)
        elif rel=='hooks/guarded-fields.json' and genv:
            senv=settings.get('env')
            for key in sorted(genv):
                if not isinstance(senv, dict) or key not in senv:
                    errors.append('guarded env key absent from settings.example.json: '+key)
                elif genv[key] != senv[key]:
                    errors.append('guarded env differs from settings.example.json: '+key)
    if 'hooks/memory-sync-config.json' in documents:
        msc=documents['hooks/memory-sync-config.json']
        if not isinstance(msc,dict) or not isinstance(msc.get('remote'),str) or not msc['remote'].strip() or not isinstance(msc.get('branch'),str) or not re.fullmatch(r'[A-Za-z0-9_-]+',msc['branch']):
            errors.append('invalid memory-sync config: hooks/memory-sync-config.json')
    for file,rel,text in markdown_docs:
        if rel.startswith('agents/') and not _has_valid_agent_frontmatter(text):
            errors.append('invalid agent frontmatter: '+rel)
        for target in re.findall(r'\]\((\./[^)#?\s]+)',text):
            if not (file.parent/target).exists():
                errors.append(f'broken relative link: {rel} -> {target}')
    mcp = documents.get('config/mcp-servers.example.json', {})
    servers = mcp.get('mcpServers', {}) if isinstance(mcp, dict) else None
    if not isinstance(servers, dict):
        errors.append('mcpServers must be an object')
    else:
        for name, server in servers.items():
            if not isinstance(server, dict) or any(
                key in server and type(server[key]) is not bool for key in ('disabled', '_optional')
            ):
                errors.append('invalid MCP entry or selection flag')
            elif public and not server.get('disabled'):
                errors.append('public MCP examples must be disabled')
    if public and (settings.get('env') or settings.get('model') or settings.get('enabledPlugins')
                   or settings.get('apiKeyHelper') or settings.get('extraKnownMarketplaces')
                   or settings.get('hooks') or settings.get('pluginConfigs') or plugins or optional):
        errors.append('public template must omit provider, marketplace, hook and plugin selections')
    for name,data in documents.items():
        if name.startswith('config/') and not isinstance(data,dict): errors.append('JSON object required: '+name)
    return errors


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    mode=parser.add_mutually_exclusive_group();mode.add_argument('--public',action='store_true');mode.add_argument('--private',action='store_true')
    args=parser.parse_args()
    policy=json.loads((ROOT/'config/repository-policy.json').read_text(encoding='utf-8'))
    if policy.get('visibility') not in {'public','private'}: raise SystemExit('invalid repository visibility policy')
    public=args.public or (not args.private and policy['visibility']=='public')
    errors=validate(ROOT,public)
    for error in errors: print('FAIL '+error)
    print(f"Verification {'failed' if errors else 'passed'} ({'public' if public else 'private'} policy)")
    return 1 if errors else 0

if __name__=='__main__': raise SystemExit(main())
