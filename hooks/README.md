# Optional settings guardian

The template does not register a startup hook. In a private derivative only,
copy `guarded-fields.example.json` to `guarded-fields.json`. Declare matching
string defaults in its `env` and in `config/settings.example.json`. Merge
this fragment into the private settings example.

```json
{
  "hooks": {
    "SessionStart": [{
      "matcher": "startup",
      "hooks": [{
        "type": "command",
        "command": "node \"__CLAUDE_HOME__/hooks/settings-guard.js\"",
        "timeout": 15
      }]
    }]
  }
}
```

Preview with `python -B scripts/install.py --overwrite-files --dry-run`.
Review the files before applying. Existing hook arrays are preserved, so
merge the entry manually if a startup list already exists, replacing
`__CLAUDE_HOME__` with your Claude directory in live settings. Restart Claude Code.
Run `node hooks/settings-guard.js --check` to check for missing fields.

The guard only adds absent env keys. It never restores permission grants.
Keep personal declarations and automatic upload or push hooks private.
