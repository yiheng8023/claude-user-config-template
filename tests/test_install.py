import contextlib
import importlib.util
import io
import json
import os
import tempfile
import unittest
import unittest.mock
from pathlib import Path

SPEC=importlib.util.spec_from_file_location('installer',Path(__file__).resolve().parents[1]/'scripts/install.py')
install=importlib.util.module_from_spec(SPEC);SPEC.loader.exec_module(install)

class InstallTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.base=Path(self.tmp.name).resolve();self.root=self.base/'repo';self.live=self.base/'home with spaces'/'.claude';self.mcp=self.base/'global.json'
        (self.root/'config').mkdir(parents=True)
        (self.root/'commands').mkdir();(self.root/'hooks').mkdir()
        (self.root/'CLAUDE.md').write_text('repo guidance',encoding='utf-8')
        (self.root/'statusline.js').write_text('// status',encoding='utf-8')
        (self.root/'commands'/'owned.md').write_text('new command',encoding='utf-8')
        (self.root/'hooks'/'owned.js').write_text('// new hook',encoding='utf-8')
        defaults={'env':{'LOCAL_PROVIDER':'default','AUTH_VALUE':'<SET_LOCALLY: own key>','NEW_FLAG':'1'},'permissions':{'allow':['example']},'enabledPlugins':{'example@market':True},'statusLine':{'command':'node "__CLAUDE_HOME__/statusline.js"'}}
        self.write(self.root/'config/settings.example.json',defaults)
        self.write(self.root/'config/mcp-servers.example.json',{'mcpServers':{'example':{'disabled':True},'ready':{'command':'node','args':[]}}})
    def write(self,path,obj):
        path.parent.mkdir(parents=True,exist_ok=True);path.write_text(json.dumps(obj),encoding='utf-8')
    def run_install(self,**kwargs):
        with contextlib.redirect_stdout(io.StringIO()):install.install(self.root,self.live,self.mcp,**kwargs)
    def test_preserves_local_files_provider_and_revoked_grants(self):
        self.write(self.live/'settings.json',{'env':{'LOCAL_PROVIDER':'local'},'permissions':{'allow':[]},'enabledPlugins':{'local@market':False}})
        (self.live/'commands').mkdir();(self.live/'commands'/'local.md').write_text('mine')
        (self.live/'commands'/'owned.md').write_text('edited locally')
        self.run_install()
        settings=json.loads((self.live/'settings.json').read_text())
        self.assertEqual(settings['env']['LOCAL_PROVIDER'],'local');self.assertNotIn('AUTH_VALUE',settings['env'])
        self.assertEqual(settings['permissions']['allow'],[]);self.assertEqual(settings['enabledPlugins'],{'local@market':False})
        self.assertEqual((self.live/'commands'/'owned.md').read_text(),'edited locally');self.assertTrue((self.live/'commands'/'local.md').exists())
        self.assertIn('node "',settings['statusLine']['command']);self.assertNotIn('__CLAUDE_HOME__',settings['statusLine']['command'])
    def test_explicit_overwrite_backs_up_and_keeps_unrelated(self):
        (self.live/'hooks').mkdir(parents=True);(self.live/'hooks'/'owned.js').write_text('// old');(self.live/'hooks'/'local.js').write_text('// mine')
        self.run_install(overwrite_files=True)
        backups=list((self.live/'hooks').glob('owned.js.bak-*'));self.assertEqual(len(backups),1);self.assertEqual(backups[0].read_text(),'// old')
        self.assertTrue((self.live/'hooks'/'local.js').exists())
    def test_dry_run_writes_nothing(self):
        self.run_install(dry_run=True,overwrite_files=True);self.assertFalse(self.live.exists());self.assertFalse(self.mcp.exists())
    def test_invalid_mcp_aborts_before_files(self):
        self.mcp.write_text('{bad json')
        with self.assertRaises(ValueError):self.run_install()
        self.assertFalse(self.live.exists())
    def test_idempotent_and_disabled_example_not_installed(self):
        self.run_install();before={str(p):p.read_bytes() for p in self.base.rglob('*') if p.is_file()};self.run_install(overwrite_files=True)
        after={str(p):p.read_bytes() for p in self.base.rglob('*') if p.is_file()};self.assertEqual(before,after)
        self.assertNotIn('example',json.loads(self.mcp.read_text())['mcpServers'])
    def test_missing_environment_server_is_deferred(self):
        self.write(self.root/'config/mcp-servers.example.json',{'mcpServers':{'later':{'env':{'VALUE':'${CLAUDE_CONFIG_TEST_MISSING_VALUE}'}}}})
        with unittest.mock.patch.dict(os.environ,{},clear=True):self.run_install()
        self.assertFalse(self.mcp.exists())
    def test_provider_environment_does_not_receive_foreign_model_defaults(self):
        defaults={'env':{'ANTHROPIC_BASE_URL':'provider-default','ANTHROPIC_MODEL':'foreign-model','CLAUDE_CODE_SUBAGENT_MODEL':'foreign-model','SAFE_FLAG':'1'},'model':'sonnet'}
        self.write(self.root/'config/settings.example.json',defaults)
        self.write(self.live/'settings.json',{'env':{'ANTHROPIC_AUTH_TOKEN':'local-fixture'}})
        self.run_install()
        settings=json.loads((self.live/'settings.json').read_text())
        self.assertNotIn('ANTHROPIC_MODEL',settings['env']);self.assertNotIn('CLAUDE_CODE_SUBAGENT_MODEL',settings['env']);self.assertNotIn('model',settings)
        self.assertEqual(settings['env']['SAFE_FLAG'],'1')
    def test_windows_desktop_path_requires_choice_for_multiple_locations(self):
        roaming, local = self.base / "roaming", self.base / "local"
        env = {"APPDATA": str(roaming), "LOCALAPPDATA": str(local)}
        with unittest.mock.patch.object(install.sys, "platform", "win32"), unittest.mock.patch.dict(os.environ, env):
            self.assertEqual(install.desktop_config_path(), roaming / "Claude/claude_desktop_config.json")
            (local / "Claude-3p").mkdir(parents=True)
            source = self.base / "desktop.json"
            self.write(source, {"preferences": {}})
            with self.assertRaisesRegex(ValueError, "--desktop-dir"):
                self.run_install(desktop_source=source)
            self.assertFalse(self.live.exists())

    def test_desktop_dir_restores_selected_preferences_only(self):
        profile = self.base / "active profile"
        target = profile / "claude_desktop_config.json"
        self.write(target, {"deploymentMode": "3p", "preferences": {"value": 1}})
        source = self.base / "reviewed.json"
        self.write(source, {"deploymentMode": "3p", "preferences": {"value": 2}})
        args = ["install.py", "--claude-home", str(self.live), "--mcp-config", str(self.mcp),
                "--desktop-config", str(source), "--desktop-dir", str(profile)]
        with unittest.mock.patch.object(install, "ROOT", self.root), contextlib.redirect_stdout(io.StringIO()):
            before = target.read_bytes()
            with unittest.mock.patch.object(install.sys, "argv", args + ["--dry-run"]):
                install.main()
            self.assertEqual(target.read_bytes(), before)
            with unittest.mock.patch.object(install.sys, "argv", args):
                install.main()
            self.assertEqual(target.read_bytes(), source.read_bytes())
            self.assertEqual([p.read_bytes() for p in profile.glob("*.bak-*")], [before])

    def test_invalid_desktop_input_aborts_before_other_writes(self):
        source, target = self.base / "source.json", self.base / "active.json"
        with self.assertRaises(FileNotFoundError):
            self.run_install(desktop_source=source, desktop_target=target)
        for data, existing in [({"inferenceProvider": "gateway"}, {}),
                               ({"preferences": {}}, {"deploymentMode": "3p"}),
                               ({"deploymentMode": "3p"}, {"preferences": {}}),
                               ({"deploymentMode": "3p", "preferences": {}}, {"preferences": {}}),
                               ({"preferences": {}}, {"deploymentMode": "3p", "preferences": {}})]:
            self.write(source, data)
            self.write(target, existing)
            with self.assertRaises(ValueError):
                self.run_install(desktop_source=source, desktop_target=target)
            self.assertEqual(json.loads(target.read_bytes()), existing)
        self.assertFalse(self.live.exists())

    def test_desktop_restore_is_explicit_and_backed_up(self):
        source=self.base/'desktop-local.json';target=self.base/'desktop-live.json'
        self.write(source,{'mcpServers':{}});self.write(target,{'old':True})
        self.run_install(desktop_source=source,desktop_target=target)
        self.assertEqual(json.loads(target.read_text()),{'mcpServers':{}});self.assertEqual(len(list(self.base.glob('desktop-live.json.bak-*'))),1)
    def test_cloud_provider_flags_do_not_receive_foreign_provider_defaults(self):
        self.write(self.root/'config/settings.example.json',{'env':{'ANTHROPIC_BASE_URL':'foreign','ANTHROPIC_MODEL':'foreign'},'model':'sonnet'})
        for provider in ['CLAUDE_CODE_USE_BEDROCK','CLAUDE_CODE_USE_VERTEX','CLAUDE_CODE_USE_FOUNDRY']:
            self.write(self.live/'settings.json',{'env':{provider:'1'}})
            self.run_install()
            result=json.loads((self.live/'settings.json').read_text())
            self.assertNotIn('ANTHROPIC_BASE_URL',result['env']);self.assertNotIn('ANTHROPIC_MODEL',result['env']);self.assertNotIn('model',result)
    def test_shell_provider_selection_is_preserved(self):
        self.write(self.root/'config/settings.example.json',{'env':{'ANTHROPIC_BASE_URL':'foreign'},'model':'sonnet'})
        with unittest.mock.patch.dict(os.environ,{'CLAUDE_CODE_USE_BEDROCK':'true'}):self.run_install()
        settings=json.loads((self.live/'settings.json').read_text())
        self.assertNotIn('ANTHROPIC_BASE_URL',settings.get('env',{}));self.assertNotIn('model',settings)
    def test_concurrent_settings_and_mcp_edits_are_preserved(self):
        for target in ['settings','mcp']:
            with self.subTest(target=target):
                path=self.live/'settings.json' if target=='settings' else self.mcp
                self.write(path,{'before':True})
                real_write=install.write_file
                changed=False
                def concurrent(file,content,**kwargs):
                    nonlocal changed
                    if not changed:
                        self.write(path,{'new_owner_value':True});changed=True
                    return real_write(file,content,**kwargs)
                with unittest.mock.patch.object(install,'write_file',side_effect=concurrent):
                    with self.assertRaises(RuntimeError):self.run_install(overwrite_files=True)
                self.assertEqual(json.loads(path.read_text()),{'new_owner_value':True})
    def test_linked_destination_is_rejected_before_any_write(self):
        outside=self.base/'outside';outside.mkdir();self.live.mkdir(parents=True)
        try:(self.live/'commands').symlink_to(outside,target_is_directory=True)
        except OSError:self.skipTest('OS does not permit test symlinks')
        with self.assertRaises(ValueError):self.run_install(overwrite_files=True)
        self.assertFalse((self.live/'CLAUDE.md').exists());self.assertEqual(list(outside.iterdir()),[])
    def test_rules_agents_and_skills_deploy_skipping_only_top_readme(self):
        for rel,content in [
            ('rules/hygiene.md','rule'),
            ('rules/README.md','skip'),
            ('agents/scout.md','---\nname: scout\ndescription: demo\n---\n'),
            ('agents/README.md','skip'),
            ('skills/README.md','skip'),
            ('skills/demo/SKILL.md','skill'),
            ('skills/demo/README.md','keep nested'),
        ]:
            file=self.root/rel;file.parent.mkdir(parents=True,exist_ok=True);file.write_text(content,encoding='utf-8')
        self.run_install()
        self.assertTrue((self.live/'rules'/'hygiene.md').exists())
        self.assertFalse((self.live/'rules'/'README.md').exists())
        self.assertTrue((self.live/'agents'/'scout.md').exists())
        self.assertFalse((self.live/'agents'/'README.md').exists())
        self.assertFalse((self.live/'skills'/'README.md').exists())
        self.assertTrue((self.live/'skills'/'demo'/'SKILL.md').exists())
        self.assertTrue((self.live/'skills'/'demo'/'README.md').exists())
    def test_prepare_mcp_wraps_npx_uvx_on_windows_only(self):
        manifest={'mcpServers':{
            'pw':{'command':'npx','args':['-y','pkg']},
            'ft':{'command':'uvx','args':['mcp-server-fetch']},
            'keep':{'command':'npx','args':['-y','new-pkg']},
        }}
        existing={'mcpServers':{'keep':{'command':'npx','args':['-y','existing-pkg']}}}
        win_result,win_skipped=install.prepare_mcp(manifest,existing,platform='win32')
        self.assertEqual(win_skipped,[])
        self.assertEqual(win_result['mcpServers']['pw'],{'command':'cmd','args':['/c','npx','-y','pkg']})
        self.assertEqual(win_result['mcpServers']['ft'],{'command':'cmd','args':['/c','uvx','mcp-server-fetch']})
        self.assertEqual(win_result['mcpServers']['keep'],{'command':'npx','args':['-y','existing-pkg']})
        linux_result,_=install.prepare_mcp(manifest,existing,platform='linux')
        self.assertEqual(linux_result['mcpServers']['pw'],{'command':'npx','args':['-y','pkg']})
        self.assertEqual(linux_result['mcpServers']['ft'],{'command':'uvx','args':['mcp-server-fetch']})

    def test_shipped_restore_keeps_routes_local_and_optional_integrations_out(self):
        with unittest.mock.patch.dict(os.environ, {}, clear=True), contextlib.redirect_stdout(io.StringIO()):
            install.install(install.ROOT, self.live, self.mcp)
        settings = json.loads((self.live / "settings.json").read_bytes())
        self.assertFalse(any(key.startswith("ANTHROPIC_") for key in settings.get("env", {})))
        self.assertNotIn("autoCompactWindow", settings)
        self.assertNotIn("model", settings)
        servers = json.loads(self.mcp.read_bytes()).get("mcpServers", {}) if self.mcp.exists() else {}
        manifest = json.loads((install.ROOT / "config/mcp-servers.example.json").read_bytes())
        for name, entry in manifest["mcpServers"].items():
            if entry.get("disabled") or entry.get("_optional"):
                self.assertNotIn(name, servers)

    def test_optional_mcp_is_selected_by_name_without_changing_existing(self):
        manifest = {"mcpServers": {"extra": {"_optional": True, "command": "node"},
                                   "other": {"_optional": True, "command": "uvx"},
                                   "off": {"disabled": True, "_optional": True}}}
        self.write(self.root / "config/mcp-servers.example.json", manifest)
        for key in ("typo", "off"):
            with self.assertRaises(ValueError):
                self.run_install(with_mcp=[key])
            self.assertFalse(self.live.exists())
        self.run_install()
        self.assertFalse(self.mcp.exists())
        self.run_install(with_mcp=["extra"])
        self.assertEqual(json.loads(self.mcp.read_text()), {"mcpServers": {"extra": {"command": "node"}}})
        self.write(self.mcp, {"mcpServers": {"extra": {"command": "mine"}}})
        self.run_install(with_mcp=["extra"])
        self.assertEqual(json.loads(self.mcp.read_text())["mcpServers"]["extra"]["command"], "mine")

    def test_invalid_optional_flag_fails_before_install(self):
        for flag in ("disabled", "_optional"):
            with self.assertRaises(ValueError):
                install.prepare_mcp({"mcpServers": {"demo": {flag: "false"}}}, {})

    def test_provider_selection_is_not_masked_by_local_empty_value_or_helper(self):
        self.write(self.root / "config/settings.example.json",
                   {"env": {"ANTHROPIC_BASE_URL": "example", "CLAUDE_CODE_USE_VERTEX": "1"},
                    "autoCompactWindow": 300000, "model": "sonnet"})
        for shell, local in [({}, {"apiKeyHelper": "example"}), ({}, {"model": "custom"}),
                             ({"ANTHROPIC_BASE_URL": "mine"}, {"env": {"ANTHROPIC_BASE_URL": ""}})]:
            self.write(self.live / "settings.json", local)
            with unittest.mock.patch.dict(os.environ, shell, clear=True):
                self.run_install()
            result = json.loads((self.live / "settings.json").read_text())
            self.assertEqual(result.get("env", {}), local.get("env", {}))
            self.assertEqual(result.get("model"), local.get("model"))
            self.assertNotIn("autoCompactWindow", result)

    def test_ignored_backups_and_hidden_work_files_are_not_deployed(self):
        for name in ("owned.js.bak-123", ".work/file.js", "__pycache__/old.pyc"):
            self.write(self.root / "hooks" / name, {})
        self.run_install()
        self.assertEqual([p.name for p in (self.live / "hooks").iterdir()], ["owned.js"])

if __name__=='__main__':unittest.main()
