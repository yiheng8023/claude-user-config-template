import contextlib
import importlib.util
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
SPEC=importlib.util.spec_from_file_location('plugins',Path(__file__).resolve().parents[1]/'scripts/plugins.py')
plugins=importlib.util.module_from_spec(SPEC);SPEC.loader.exec_module(plugins)
class PluginTests(unittest.TestCase):
    def test_project_scope_does_not_satisfy_user_install(self):
        result=type('Result',(),{'returncode':0,'stdout':json.dumps([{'id':'p@market','scope':'project','enabled':True}])})()
        with patch.object(plugins,'run_claude',return_value=result):self.assertEqual(plugins.installed_from_cli(),{})
    def test_builtin_user_plugins_are_filtered_from_cli_list(self):
        payload=[
            {'id':'cc-plugin-agents-md@builtin','scope':'user','enabled':True},
            {'id':'core@claude-plugins-official','scope':'user','enabled':True},
        ]
        result=type('Result',(),{'returncode':0,'stdout':json.dumps(payload)})()
        with patch.object(plugins,'run_claude',return_value=result):
            self.assertEqual(list(plugins.installed_from_cli().keys()),['core@claude-plugins-official'])
    def test_optional_set_requires_explicit_selection(self):
        with tempfile.TemporaryDirectory() as td:
            file=Path(td)/'manifest.json';file.write_text(json.dumps({'plugins':['core@market'],'optionalPlugins':['cloud@market']}))
            with patch.object(plugins,'MANIFEST',file):
                self.assertEqual(plugins.load_manifest(),['core@market']);self.assertEqual(plugins.load_manifest(True),['core@market','cloud@market'])
    @patch.object(sys, 'argv', ['plugins.py', '--check'])
    def test_empty_template_needs_no_cli(self):
        with patch.object(plugins,'load_manifest',return_value=[]),patch.object(plugins,'installed_plugins',side_effect=AssertionError('CLI should not run')):
            self.assertEqual(plugins.main(),0)
    def test_official_vs_third_party_yes_flag(self):
        desired=['core@claude-plugins-official','addon@custom']
        for argv,expect_custom_yes in [(['plugins.py','--install','--dry-run'],False),(['plugins.py','--install','--dry-run','--yes'],True)]:
            buf=io.StringIO()
            with patch.object(sys,'argv',argv),patch.object(plugins,'load_manifest',return_value=desired),patch.object(plugins,'registered_marketplaces',return_value={'custom'}),patch.object(plugins,'load_extra_marketplaces',return_value={}),patch.object(plugins,'installed_plugins',return_value={}),contextlib.redirect_stdout(buf):
                self.assertEqual(plugins.main(),0)
            out=buf.getvalue()
            self.assertIn('claude plugin install core@claude-plugins-official --scope user' + (' -y' if expect_custom_yes else '') + '\n',out)
            if expect_custom_yes:
                self.assertIn('claude plugin install addon@custom --scope user -y',out)
            else:
                self.assertIn('claude plugin install addon@custom --scope user\n',out)
    def test_custom_marketplace_preflight_and_ref_guard(self):
        desired=['addon@custom']
        buf=io.StringIO()
        with patch.object(sys,'argv',['plugins.py','--check']),patch.object(plugins,'load_manifest',return_value=desired),patch.object(plugins,'registered_marketplaces',return_value=set()),patch.object(plugins,'load_extra_marketplaces',return_value={}),patch.object(plugins,'installed_plugins',return_value={}),contextlib.redirect_stdout(buf):
            self.assertEqual(plugins.main(),1)
        self.assertIn('MISSING MARKETPLACE custom',buf.getvalue())
        buf=io.StringIO()
        with patch.object(sys,'argv',['plugins.py','--install','--dry-run']),patch.object(plugins,'load_manifest',return_value=desired),patch.object(plugins,'registered_marketplaces',return_value=set()),patch.object(plugins,'load_extra_marketplaces',return_value={'custom':{'source':{'source':'git','url':'https://example.invalid/repo.git','ref':'v1.0.0'}}}),patch.object(plugins,'installed_plugins',return_value={}),contextlib.redirect_stdout(buf):
            self.assertEqual(plugins.main(),1)
        self.assertIn('pinned ref',buf.getvalue())
        buf=io.StringIO()
        with patch.object(sys,'argv',['plugins.py','--install','--dry-run']),patch.object(plugins,'load_manifest',return_value=desired),patch.object(plugins,'registered_marketplaces',return_value=set()),patch.object(plugins,'load_extra_marketplaces',return_value={'custom':{'source':{'source':'github','repo':'owner/repo'}}}),patch.object(plugins,'installed_plugins',return_value={}),contextlib.redirect_stdout(buf):
            self.assertEqual(plugins.main(),0)
        self.assertIn('[dry-run] claude plugin marketplace add owner/repo --scope user --json',buf.getvalue())
    def test_only_restricts_install_and_rejects_unknown_before_cli(self):
        with patch.object(plugins, "load_manifest", return_value=["a@market", "b@market"]), \
                patch.object(plugins, "registered_marketplaces", return_value={"market"}), \
                patch.object(plugins, "installed_plugins", return_value={}) as inventory:
            with patch.object(sys, "argv", ["plugins.py", "--install", "--only", "x@market"]), \
                    contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
                plugins.main()
            inventory.assert_not_called()
            output = io.StringIO()
            with patch.object(sys, "argv", ["plugins.py", "--install", "--only", "b@market", "--dry-run"]), \
                    contextlib.redirect_stdout(output):
                self.assertEqual(plugins.main(), 0)
            self.assertIn("install b@market", output.getvalue())
            self.assertNotIn("a@market", output.getvalue())

    def test_successful_command_requires_enabled_user_record(self):
        name = "core@claude-plugins-official"
        with patch.object(plugins, "load_manifest", return_value=[name]), \
                patch.object(sys, "argv", ["plugins.py", "--install"]), \
                patch.object(plugins, "installed_plugins", return_value={}), \
                patch.object(plugins, "run_claude") as run, contextlib.redirect_stdout(io.StringIO()):
            run.return_value.returncode = 0
            for enabled in (None, False, True):
                run.return_value.stdout = json.dumps([{"id": name, "scope": "user", "enabled": enabled}])
                self.assertEqual(plugins.main(), 0 if enabled else 1)

    def test_unknown_state_in_fallback_is_not_auto_enabled(self):
        with tempfile.TemporaryDirectory() as td, patch.object(plugins, "CLAUDE_HOME", Path(td)):
            registry = Path(td) / "plugins/installed_plugins.json"
            registry.parent.mkdir()
            registry.write_text(json.dumps({"plugins": {
                key: [{"scope": "user"}] for key in ("a@market", "b@builtin", "c@synced")}}))
            state = plugins.installed_from_files()
            self.assertEqual(list(state), ["a@market"])
            self.assertIsNone(state["a@market"]["enabled"])
            with patch.object(plugins, "load_manifest", return_value=["a@market"]), \
                    patch.object(plugins, "installed_plugins", return_value=state), \
                    patch.object(plugins, "registered_marketplaces", return_value={"market"}), \
                    patch.object(plugins, "run_claude") as run, \
                    patch.object(sys, "argv", ["plugins.py", "--install"]), contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(plugins.main(), 1)
                run.assert_not_called()

if __name__=='__main__':unittest.main()
