import importlib.util
import json
import tempfile
import unittest
from pathlib import Path
SPEC=importlib.util.spec_from_file_location('verify',Path(__file__).resolve().parents[1]/'scripts/verify.py')
verify=importlib.util.module_from_spec(SPEC);SPEC.loader.exec_module(verify)
class VerifyTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup);self.root=Path(self.tmp.name)
        for rel in verify.REQUIRED:
            file=self.root/rel;file.parent.mkdir(parents=True,exist_ok=True);file.write_text('{}' if file.suffix=='.json' else 'placeholder',encoding='utf-8')
        self.write('config/settings.example.json',{});self.write('config/plugins.example.json',{'plugins':[]})
    def write(self,rel,obj):(self.root/rel).write_text(json.dumps(obj),encoding='utf-8')
    def test_public_rejects_implicit_integrations(self):
        for key in ("hooks", "pluginConfigs", "apiKeyHelper", "extraKnownMarketplaces"):
            self.write("config/settings.example.json", {key: "fixture"})
            self.assertTrue(verify.validate(self.root, True))
        self.write("config/settings.example.json", {})
        self.write("config/mcp-servers.example.json", {"mcpServers": {"demo": {"command": "node"}}})
        self.assertIn("public MCP examples must be disabled", verify.validate(self.root, True))
        self.assertEqual(verify.validate(self.root, False), [])

    def test_guarded_defaults_match_fresh_install(self):
        (self.root / "hooks").mkdir()
        self.write("hooks/guarded-fields.json", {"env": {"FEATURE": "0"}})
        self.write("config/settings.example.json", {"env": {"FEATURE": "1"}})
        self.assertTrue(verify.validate(self.root, False))

    def test_optional_ids_must_be_installable(self):
        for name in ("a@builtin", "b@synced", "-a@market"):
            self.write("config/plugins.example.json", {"optionalPlugins": [name]})
            self.assertIn("invalid optional plugin IDs", verify.validate(self.root, False))

    def test_clean_public_fixture(self):self.assertEqual(verify.validate(self.root,True),[])
    def test_private_memory_is_public_only_failure(self):
        (self.root/'memory').mkdir();(self.root/'memory'/'personal.md').write_text('private note')
        self.assertTrue(any('private memory' in e for e in verify.validate(self.root,True)));self.assertEqual(verify.validate(self.root,False),[])
    def test_mixed_case_memory_is_rejected(self):
        (self.root/'Memory').mkdir();(self.root/'Memory'/'personal.md').write_text('private note')
        self.assertTrue(any('private memory' in e for e in verify.validate(self.root,True)))
    def test_machine_path_is_rejected(self):
        file=self.root/'note.md';file.write_text('X'+':/Users/'+'fixture/private')
        self.assertTrue(any('machine path' in e for e in verify.validate(self.root,True)))
    def test_plugin_drift_and_invalid_json(self):
        self.write('config/plugins.example.json',{'plugins':['missing@market']})
        self.assertIn('plugin manifest and enabledPlugins differ',verify.validate(self.root,False))
        (self.root/'config/plugins.example.json').write_text('{broken')
        self.assertTrue(any('invalid JSON' in e for e in verify.validate(self.root,False)))
    def test_secret_diagnostic_never_contains_payload(self):
        secrets=['sk-'+'A'*32,'sk-proj-'+'A'*20,'sk-or-v1-'+'A'*20,'AIza'+'B'*35,'hf_'+'C'*24,'npm_'+'D'*24]
        for secret in secrets:
            with self.subTest(prefix=secret[:7]):
                (self.root/'note.md').write_text(secret,encoding='utf-8')
                errors=verify.validate(self.root,False)
                self.assertTrue(errors)
                self.assertTrue(all(secret not in e for e in errors))
    def test_missing_hook_script_is_rejected(self):
        self.write('config/settings.example.json',{'hooks':{'SessionStart':[{'hooks':[{'command':'node "__CLAUDE_HOME__/hooks/missing.js"'}]}]}})
        self.assertIn('missing hook script: hooks/missing.js',verify.validate(self.root,False))
    def test_nonempty_guarded_permissions_are_rejected(self):
        (self.root/'hooks').mkdir(exist_ok=True)
        self.write('hooks/guarded-fields.json',{'env':{},'permissions_allow':['Bash(*)']})
        self.assertIn('nonempty guarded permissions_allow: hooks/guarded-fields.json',verify.validate(self.root,False))
    def test_broken_relative_link_is_rejected(self):
        (self.root/'commands').mkdir(exist_ok=True)
        (self.root/'commands'/'demo.md').write_text('See [ref](./missing.md)\n',encoding='utf-8')
        self.assertIn('broken relative link: commands/demo.md -> ./missing.md',verify.validate(self.root,False))
    def test_public_rejects_memory_sync_hook(self):
        (self.root/'hooks').mkdir(exist_ok=True)
        (self.root/'hooks'/'memory-sync.js').write_text('// private hook\n',encoding='utf-8')
        self.assertIn('private hook not allowed in public repo: hooks/memory-sync.js',verify.validate(self.root,True))
        self.assertEqual(verify.validate(self.root,False),[])
    def test_undeclared_custom_marketplace_is_rejected(self):
        self.write('config/plugins.example.json',{'plugins':['tool@custom-market']})
        self.write('config/settings.example.json',{'enabledPlugins':{'tool@custom-market':True}})
        self.assertIn('undeclared marketplace: custom-market',verify.validate(self.root,False))
    def test_agent_frontmatter_validation(self):
        (self.root/'agents').mkdir(exist_ok=True)
        (self.root/'agents'/'bad.md').write_text('---\nname: bad\n---\nbody\n',encoding='utf-8')
        (self.root/'agents'/'good.md').write_text('---\nname: good\ndescription: valid agent\n---\nbody\n',encoding='utf-8')
        errors=verify.validate(self.root,False)
        self.assertIn('invalid agent frontmatter: agents/bad.md',errors)
        self.assertNotIn('invalid agent frontmatter: agents/good.md',errors)
if __name__=='__main__':unittest.main()
