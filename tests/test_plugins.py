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
            self.assertIn('claude plugin install core@claude-plugins-official --scope user -y',out)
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
if __name__=='__main__':unittest.main()
