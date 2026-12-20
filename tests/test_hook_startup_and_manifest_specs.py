# 2026-12-06 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
WT_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = WT_ROOT / 'scripts'
if str(SCRIPTS) not in sys.path:
	sys.path.insert(0, str(SCRIPTS))
CID = '11111111-2222-4333-8444-555555555555'
TK = 'a' * 40
# @used-by :func:`_seed_canary_snapshot_repo()`
# @used-by :func:`_seed_staged_repo()`
# @used-by :meth:`HookStartupAndManifestSpecsTests.test_05_staged_gates_enforces_all_three_specs_using_git_index_isolation()`
# @used-by :meth:`HookStartupAndManifestSpecsTests.test_06_canary_probe_passes_live_checkout_and_rejects_spec_regressions()`
# @used-by :meth:`HookStartupAndManifestSpecsTests.test_07_staged_gates_catches_culp_2_gcm_culp_3_init_and_culp_6_cli_runner()`
def _git(repo: Path, *args: str) -> str:
	proc = subprocess.run(['git', '--no-optional-locks', '-C', str(repo), *args], stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=30, check=True)
	return (proc.stdout or '').strip()
# @used-by :meth:`HookStartupAndManifestSpecsTests.test_06_canary_probe_passes_live_checkout_and_rejects_spec_regressions()`
def _seed_canary_snapshot_repo(base: Path) -> Path:
	repo = base / 'proj/\u2c0f/\u227b/\u2655/\u26ef'
	(repo / 'scripts/agent_tools/gates').mkdir(parents=True, exist_ok=True)
	_git(repo, 'init', '-b', 'main')
	_git(repo, 'config', 'user.email', 'test@example.com')
	_git(repo, 'config', 'user.name', 'Test')
	shutil.copy2(WT_ROOT / 'paths.json', repo / 'paths.json')
	shutil.copy2(WT_ROOT / 'runtime.json', repo / 'runtime.json')
	(repo / 'scripts/agent_tools/__init__.py').write_text('', encoding='utf-8')
	(repo / 'scripts/agent_tools/completion.py').write_text('VAL = 1\n', encoding='utf-8')
	(repo / 'scripts/agent_tools/gates/__init__.py').write_text('def discover_pre_tool_gates():\n\treturn []\n', encoding='utf-8')
	# 2026-12-08 "Extract TrackedWorkspaceSpecification with exact canonical root boundary": https://github.com/dmitry-ai/harness/issues/596
	# 2026-12-08 "Introduce layered Core and Harness text codecs with initial consumer migration": https://github.com/dmitry-ai/harness/issues/622
	# 2026-12-08 "Remove runtime.py PATH shim side-effect and isolate CanaryProbe temp-repo git from shim": https://github.com/dmitry-ai/harness/issues/627
	# 2026-12-08 "Introduce PathUriCodec and migrate primary Harness path/URI consumers": https://github.com/dmitry-ai/harness/issues/623
	for rel in ('scripts/Df/__init__.py', 'scripts/Df/Core/Codec/FileUriCodec.py', 'scripts/Df/Core/Git/SystemGitResolver.py', 'scripts/Df/Core/lib/fs/.py', 'scripts/Df/Core/lib/git.py', 'scripts/Df/Harness/Codec/PathUriCodec.py', 'scripts/Df/Harness/Path/CacheStore.py', 'scripts/Df/Harness/Path/PathReporter.py', 'scripts/Df/Harness/Path/ProjectPaths.py', 'scripts/Df/Harness/Path/Registry.py', 'scripts/Df/Harness/Path/SimilarProjectAuditor.py', 'scripts/Df/Harness/Path/SlotResolver.py', 'scripts/Df/Harness/Path/TrackedWorkspaceSpecification.py', 'scripts/Df/Harness/lib/path_discovery.py', 'scripts/Df/Harness/lib/path_resolve.py', 'scripts/Df/Harness/lib/path_schema.py', 'scripts/Df/Harness/lib/path_state.py', 'scripts/Df/Harness/lib/path_template.py', 'scripts/Df/Harness/lib/uri.py', 'scripts/agent_tools/path_cache.py', 'scripts/agent_tools/path_registry.py', 'scripts/agent_tools/runtime_snapshot.py'):
		src = WT_ROOT / rel
		if src.is_file():
			dst = repo / rel
			dst.parent.mkdir(parents=True, exist_ok=True)
			shutil.copy2(src, dst)
	good_rg = 'import json\nimport sys\ndef _evaluate_payload(payload):\n\treturn {"decision": "allow"}\nif "__main__" == __name__:\n\tsys.stdout.write(json.dumps(_evaluate_payload({})))\n'
	allow_src = 'import json\nimport sys\nif "__main__" == __name__:\n\tsys.stdout.write(json.dumps({"decision": "allow"}))\n'
	(repo / 'scripts/check_rules_and_server_gate.py').write_text(good_rg, encoding='utf-8')
	(repo / 'scripts/check_markdown_slop.py').write_text(allow_src, encoding='utf-8')
	(repo / 'scripts/check_pre_invocation.py').write_text(allow_src, encoding='utf-8')
	(repo / 'scripts/check_stop_gate.py').write_text(allow_src, encoding='utf-8')
	(repo / 'scripts/git_shim.py').write_text('import sys\nif "__main__" == __name__:\n\traise SystemExit(0)\n', encoding='utf-8')
	_git(repo, 'add', '.')
	_git(repo, 'commit', '--no-verify', '-m', 'init')
	return repo
# @used-by :meth:`HookStartupAndManifestSpecsTests.test_05_staged_gates_enforces_all_three_specs_using_git_index_isolation()`
# @used-by :meth:`HookStartupAndManifestSpecsTests.test_07_staged_gates_catches_culp_2_gcm_culp_3_init_and_culp_6_cli_runner()`
def _seed_staged_repo(base: Path) -> Path:
	repo = base / 'staged_harness'
	repo.mkdir(parents=True)
	_git(repo, 'init', '-b', 'main')
	_git(repo, 'config', 'user.email', 'test@example.com')
	_git(repo, 'config', 'user.name', 'Test')
	hdr = '# 2026-12-06 Dmitrii Fediuk https://github.com/dmitrii-fediuk\n'
	files = {
		'platforms/antigravity/hooks.json': json.dumps({'rules-and-server-gate': {'PreToolUse': [{'matcher': 'write_file|edit_file|run_command', 'hooks': [{'type': 'command', 'command': 'python harness_hook_runner.py check_rules_and_server_gate.py', 'timeout': 10}]}]}}, indent=2) + '\n',
		'scripts/Df/Harness/Hook/RulesServerGate.py': hdr + 'class RulesServerGate:\n\t# @used-by :meth:`RulesServerGate.run()`\n\tdef __apply_markdown_slop(self, name, payload):\n\t\tif name in (\'edit_file\', \'write_file\'):\n\t\t\treturn MarkdownSlopGate(payload).run()\n\t\treturn {}\n\t# @used-by unused\n\tdef run(self):\n\t\treturn self.__apply_markdown_slop(\'write_file\', {})\n',
		'scripts/Df/Harness/Upwork/CliRunner.py': hdr + 'import sys\nclass CliRunner:\n\t# @used-by unused\n\tdef run(self) -> int:\n\t\treturn 0\n',
		'scripts/Df/Harness/Upwork/GlobalCustomizationManager.py': hdr + 'class GlobalCustomizationManager:\n\t# @used-by unused\n\t@staticmethod\n\tdef canonical_global_hooks(primary=None) -> dict:\n\t\treturn {\'rules-and-server-gate\': {\'PreToolUse\': [{\'matcher\': \'write_file|edit_file\', \'hooks\': [{\'type\': \'command\', \'command\': \'python harness_hook_runner.py check_rules_and_server_gate.py\'}]}]}}\n',
		'scripts/Df/Harness/lib/hook_pre_invocation_ops.py': hdr + '# @used-by unused\ndef dfh_format_turn_begin_message(canon_root, res, *, conversation_id=None) -> dict:\n\treturn {\'injectSteps\': [{\'systemMessage\': {\'systemMessage\': f\'turn_key={res}, conversation_id={conversation_id}, scratch_answer=a.md, answer_prepare_cmd=python harness.py answer-prepare . --response-file a.md --consume-input --conversation {conversation_id} --platform antigravity\'}}]}\n',
		'scripts/agent_tools/__init__.py': hdr + 'from importlib import import_module\n# @used-by :mod:`agent_tools`\ndef __getattr__(name: str):\n\treturn import_module(f\'.{name}\', __name__)\n',
		'scripts/check_pre_invocation.py': hdr + 'import json\n# @used-by unused\ndef evaluate_pre_invocation_payload(payload: dict) -> dict:\n\treturn {}\n',
		'scripts/unrelated.py': hdr + '# @used-by unused\ndef ok() -> int:\n\treturn 1\n',
	}
	for rel, content in files.items():
		dst = repo / rel
		dst.parent.mkdir(parents=True, exist_ok=True)
		dst.write_text(content, encoding='utf-8')
	_git(repo, 'add', '.')
	_git(repo, 'commit', '--no-verify', '-m', 'init')
	return repo
# @used-by :meth:`HookStartupAndManifestSpecsTests.test_06_canary_probe_passes_live_checkout_and_rejects_spec_regressions()`
def _seed_staging_dir(base: Path, name: str, *, gcm_src: str | None=None, ops_src: str | None=None, rg_gate_src: str | None=None) -> Path:
	staging = base / name
	sdir = staging / 'scripts'
	sdir.mkdir(parents=True, exist_ok=True)
	allow = 'import json\nimport sys\nif "__main__" == __name__:\n\tsys.stdout.write(json.dumps({}))\n'
	for hook in ('check_pre_invocation.py', 'check_rules_and_server_gate.py', 'check_markdown_slop.py', 'check_stop_gate.py'):
		(sdir / hook).write_text(allow, encoding='utf-8')
	if None is not gcm_src:
		p = sdir / 'Df/Harness/Upwork/GlobalCustomizationManager.py'
		p.parent.mkdir(parents=True, exist_ok=True)
		p.write_text(gcm_src, encoding='utf-8')
	if None is not rg_gate_src:
		p = sdir / 'Df/Harness/Hook/RulesServerGate.py'
		p.parent.mkdir(parents=True, exist_ok=True)
		p.write_text(rg_gate_src, encoding='utf-8')
	if None is not ops_src:
		p = sdir / 'Df/Harness/lib/hook_pre_invocation_ops.py'
		p.parent.mkdir(parents=True, exist_ok=True)
		p.write_text(ops_src, encoding='utf-8')
	return staging
# 2026-12-06 "Add hook startup and manifest specifications to StagedGates and CanaryProbe": https://github.com/dmitry-ai/harness/issues/559
class HookStartupAndManifestSpecsTests(unittest.TestCase):
	# @used-by :mod:`unittest`
	def test_01_startup_budget_spec_static_ast_guards_hooks_init_and_cli_runner(self) -> None:
		from Df.Harness.Gate.HookStartupBudgetSpecification import HookStartupBudgetSpecification
		spec = HookStartupBudgetSpecification()
		live_targets = ['scripts/check_pre_invocation.py', 'scripts/check_rules_and_server_gate.py', 'scripts/check_markdown_slop.py', 'scripts/check_stop_gate.py', 'scripts/agent_tools/__init__.py', 'scripts/Df/Harness/Upwork/CliRunner.py']
		self.assertEqual([], spec.verify_staged(WT_ROOT, live_targets, use_index=False))
		for rel in live_targets:
			self.assertTrue(spec.is_target(rel), rel)
		self.assertFalse(spec.is_target('scripts/unrelated.py'))
		pre_cases = (
			'from agent_tools import completion\n',
			'try:\n\tfrom agent_tools import completion\nexcept ImportError:\n\tpass\n',
			'if importlib.import_module("agent_tools.completion"):\n\tpass\n',
			'def evaluate_pre_invocation_payload(payload):\n\tfrom agent_tools import completion\n\treturn {}\n',
			'def _try_fast_exit(payload):\n\tfrom agent_tools import runtime\n\treturn {}\n',
			'def broken(:\n',
		)
		for bad in pre_cases:
			self.assertFalse(spec.is_satisfied_by('scripts/check_pre_invocation.py', bad), bad)
		self.assertTrue(spec.is_satisfied_by('scripts/check_pre_invocation.py', 'from typing import TYPE_CHECKING\nif TYPE_CHECKING:\n\tfrom agent_tools import completion\ndef _lazy_begin():\n\tfrom agent_tools import completion\n\treturn completion\n'))
		self.assertTrue(spec.evaluate_source('scripts/agent_tools/__init__.py', 'from . import statements as df_analysis\n'))
		self.assertTrue(spec.evaluate_source('scripts/agent_tools/__init__.py', 'import sqlite3\n'))
		self.assertTrue(spec.evaluate_source('scripts/Df/Harness/Upwork/CliRunner.py', 'from Df.Harness.Completion.AnswerPreparer import AnswerPreparer\n'))
		self.assertTrue(spec.evaluate_source('scripts/check_rules_and_server_gate.py', 'from agent_tools import git_gate\n'))
		self.assertTrue(spec.evaluate_source('scripts/check_markdown_slop.py', 'from agent_tools import path_registry\n'))
		self.assertTrue(spec.evaluate_source('scripts/check_stop_gate.py', 'from Df.Harness.Hook.StopGate import StopGate\n'))
	# @used-by :mod:`unittest`
	def test_02_startup_budget_spec_importtime_parser_and_hook_budgets(self) -> None:
		from Df.Harness.Gate.HookStartupBudgetSpecification import HookStartupBudgetSpecification
		spec = HookStartupBudgetSpecification()
		raw_stderr = 'import time: self [us] | cumulative | imported package\nimport time:       120 |        120 | json\nimport time:       250 |        370 |   agent_tools.completion\nimport time:        80 |         80 | json\n'
		parsed = spec.parse_importtime(raw_stderr)
		self.assertEqual(('json', 'agent_tools.completion'), parsed)
		self.assertFalse(spec.is_importtime_satisfied('check_pre_invocation.py', parsed))
		self.assertTrue(spec.is_importtime_satisfied('check_pre_invocation.py', ('json', 'os', 'pathlib', 'sqlite3', 'sys')))
		too_many = tuple((f'stdlib_mod_{i}' for i in range(spec.HOOK_IMPORTTIME_BUDGETS['check_pre_invocation.py']['max_modules'] + 5)))
		self.assertTrue(spec.evaluate_importtime('check_pre_invocation.py', too_many))
		self.assertTrue(spec.evaluate_importtime('check_stop_gate.py', ('json', 'agent_tools.statements')))
		self.assertTrue(spec.evaluate_importtime('check_rules_and_server_gate.py', ('json', 'agent_tools.path_registry')))
		self.assertTrue(spec.evaluate_importtime('check_markdown_slop.py', ('json', 'Df.Harness.Path.ProjectPaths')))
	# @used-by :mod:`unittest`
	def test_03_manifest_overlap_spec_detects_embedded_and_duplicate_dispatch(self) -> None:
		from Df.Harness.Gate.HookManifestOverlapSpecification import HookManifestOverlapSpecification
		from Df.Harness.Upwork.GlobalCustomizationManager import GlobalCustomizationManager
		spec = HookManifestOverlapSpecification()
		self.assertEqual([], spec.verify_staged(WT_ROOT, ['platforms/antigravity/hooks.json', 'scripts/Df/Harness/Upwork/GlobalCustomizationManager.py', 'scripts/Df/Harness/Hook/RulesServerGate.py'], use_index=False))
		live_hooks = GlobalCustomizationManager.canonical_global_hooks(WT_ROOT)
		embed_rg = 'class RulesServerGate:\n\t@staticmethod\n\tdef __apply_markdown_slop(name, args, dec, payload, pending):\n\t\tif name in ("edit_file", "write_file"):\n\t\t\tfrom Df.Harness.Hook.MarkdownSlopGate import MarkdownSlopGate\n\t\t\treturn MarkdownSlopGate(payload).run()\n\t\treturn dec\n\tdef run(self):\n\t\treturn self.__apply_markdown_slop("write_file", {}, {}, {}, {})\n'
		self.assertTrue(spec.is_satisfied_by(live_hooks, embed_rg))
		dup_embedded = {**live_hooks, 'doc4-anti-slop-gate': {'PreToolUse': [{'matcher': 'write_file|edit_file', 'hooks': [{'type': 'command', 'command': 'python harness_hook_runner.py check_markdown_slop.py', 'timeout': 10}]}]}}
		self.assertTrue(spec.evaluate_manifest(dup_embedded, embed_rg))
		self.assertTrue(spec.evaluate_manifest(dup_embedded, None))
		no_embed_rg = 'class RulesServerGate:\n\tdef run(self):\n\t\treturn {"decision": "allow"}\n'
		self.assertEqual([], spec.evaluate_manifest(dup_embedded, no_embed_rg))
		yoda_write_rg = 'class RulesServerGate:\n\tdef run(self, name=""):\n\t\tif "write_file" == name:\n\t\t\treturn MarkdownSlopGate({}).run()\n\t\treturn {}\n'
		self.assertEqual({'check_markdown_slop.py': frozenset({'write_file'})}, spec.detect_embedded_gates(yoda_write_rg)[0])
		dup_script = {**live_hooks, 'extra-rules': {'PreToolUse': [{'matcher': 'write_file', 'hooks': [{'type': 'command', 'command': 'python harness_hook_runner.py check_rules_and_server_gate.py', 'timeout': 10}]}]}}
		self.assertTrue(spec.evaluate_manifest(dup_script, embed_rg))
		bad_gcm = 'class GlobalCustomizationManager:\n\t@staticmethod\n\tdef canonical_global_hooks(primary=None):\n\t\treturn {"doc4-anti-slop-gate": {"PreToolUse": [{"matcher": "write_file|edit_file", "hooks": [{"type": "command", "command": "python harness_hook_runner.py check_markdown_slop.py"}]}]}, "rules-and-server-gate": {"PreToolUse": [{"matcher": "write_file|edit_file", "hooks": [{"type": "command", "command": "python harness_hook_runner.py check_rules_and_server_gate.py"}]}]}}\n'
		self.assertTrue(spec.evaluate_global_customization_source(bad_gcm, embed_rg))
		self.assertTrue(spec.evaluate_manifest_json('{not valid json', embed_rg))
		self.assertTrue(spec.evaluate_global_customization_source('def broken(:\n', embed_rg))
	# @used-by :mod:`unittest`
	def test_04_turn_begin_command_spec_validates_source_and_runtime_message(self) -> None:
		from Df.Harness.Gate.TurnBeginCommandSpecification import TurnBeginCommandSpecification
		from Df.Harness.lib.hook_pre_invocation_ops import dfh_format_turn_begin_message
		spec = TurnBeginCommandSpecification()
		self.assertEqual([], spec.verify_staged(WT_ROOT, ['scripts/Df/Harness/lib/hook_pre_invocation_ops.py'], use_index=False))
		live_msg = dfh_format_turn_begin_message(Path('C:/tmp/proj'), {'turn_key': TK, 'conversation_id': CID}, conversation_id=CID)
		self.assertTrue(spec.is_message_satisfied(live_msg, expected_turn_key=TK, expected_conversation_id=CID))
		dead_helper = 'def _format_answer_prepare_cmd():\n\treturn "answer-prepare --response-file --consume-input --conversation --platform antigravity"\ndef dfh_format_turn_begin_message(canon_root, res):\n\t# conversation_id= scratch_answer= answer_prepare_cmd=\n\treturn {"injectSteps": [{"systemMessage": {"systemMessage": f"turn_key={res}"}}]}\n'
		self.assertFalse(spec.is_satisfied_by(dead_helper))
		missing_cid = {'injectSteps': [{'systemMessage': {'systemMessage': f'Harness PreInvocation: turn-begin initialized (turn_key={TK}, scratch_answer=C:/tmp/a.md, answer_prepare_cmd=python "h.py" answer-prepare "C:/tmp" --response-file "C:/tmp/a.md" --consume-input --platform antigravity).'}}]}
		self.assertTrue(spec.evaluate_message(missing_cid, expected_turn_key=TK, expected_conversation_id=CID))
		bad_quote = {'injectSteps': [{'systemMessage': {'systemMessage': f'Harness PreInvocation: turn-begin initialized (turn_key={TK}, conversation_id={CID}, scratch_answer=C:/tmp/a.md, answer_prepare_cmd=python "unterminated).'}}]}
		self.assertTrue(spec.evaluate_message(bad_quote, expected_turn_key=TK, expected_conversation_id=CID))
	# @used-by :mod:`unittest`
	def test_05_staged_gates_enforces_all_three_specs_using_git_index_isolation(self) -> None:
		from Df.Harness.Gate.StagedGates import StagedGates
		with tempfile.TemporaryDirectory() as td:
			repo = _seed_staged_repo(Path(td).resolve())
			self.assertEqual([], StagedGates(repo, ['scripts/unrelated.py'], use_index=True).verify())
			pre_p = repo / 'scripts/check_pre_invocation.py'
			orig_pre = pre_p.read_text(encoding='utf-8')
			pre_p.write_text('from agent_tools import completion\n' + orig_pre, encoding='utf-8')
			_git(repo, 'add', 'scripts/check_pre_invocation.py')
			pre_p.write_text(orig_pre, encoding='utf-8')
			idx_errs = StagedGates(repo, ['scripts/check_pre_invocation.py'], use_index=True).verify()
			self.assertTrue(any(('HookStartupBudgetSpecification' in e or 'completion' in e for e in idx_errs)), idx_errs)
			_git(repo, 'add', 'scripts/check_pre_invocation.py')
			pre_p.write_text('from agent_tools import completion\n' + orig_pre, encoding='utf-8')
			clean_idx_errs = [e for e in StagedGates(repo, ['scripts/check_pre_invocation.py'], use_index=True).verify() if 'HookStartupBudgetSpecification' in e]
			self.assertEqual([], clean_idx_errs)
			pre_p.write_text(orig_pre, encoding='utf-8')
			hooks_p = repo / 'platforms/antigravity/hooks.json'
			hooks_obj = json.loads(hooks_p.read_text(encoding='utf-8'))
			hooks_obj['doc4-anti-slop-gate'] = {'PreToolUse': [{'matcher': 'write_file|edit_file', 'hooks': [{'type': 'command', 'command': 'python harness_hook_runner.py check_markdown_slop.py', 'timeout': 10}]}]}
			hooks_p.write_text(json.dumps(hooks_obj, indent=2) + '\n', encoding='utf-8')
			_git(repo, 'add', 'platforms/antigravity/hooks.json')
			self.assertTrue(any(('HookManifestOverlapSpecification' in e or 'check_markdown_slop.py' in e for e in StagedGates(repo, ['platforms/antigravity/hooks.json'], use_index=True).verify())))
			ops_p = repo / 'scripts/Df/Harness/lib/hook_pre_invocation_ops.py'
			ops_p.write_text('# 2026-12-06 Dmitrii Fediuk https://github.com/dmitrii-fediuk\ndef dfh_format_turn_begin_message(canon_root, res):\n\treturn {"injectSteps": [{"systemMessage": {"systemMessage": f"turn_key={res}"}}]}\n', encoding='utf-8')
			_git(repo, 'add', 'scripts/Df/Harness/lib/hook_pre_invocation_ops.py')
			self.assertTrue(any(('TurnBeginCommandSpecification' in e or 'answer-prepare' in e for e in StagedGates(repo, ['scripts/Df/Harness/lib/hook_pre_invocation_ops.py'], use_index=True).verify())))
	# @used-by :mod:`unittest`
	def test_06_canary_probe_passes_live_checkout_and_rejects_spec_regressions(self) -> None:
		from Df.Harness.Runtime.CanaryProbe import CanaryProbe
		from Df.Harness.lib.snapshot_canary_ops import dfh_is_parallel_worker_env, dfh_run_hook_spec_canary
		from agent_tools.runtime_snapshot import promote_runtime_snapshot
		ok_spec, detail_spec = dfh_run_hook_spec_canary(WT_ROOT)
		self.assertTrue(ok_spec, detail_spec)
		meta = json.loads(detail_spec)
		self.assertEqual(['check_markdown_slop.py', 'check_pre_invocation.py', 'check_rules_and_server_gate.py', 'check_stop_gate.py'], sorted(meta['hook_module_counts'].keys()))
		# 2026-12-20 "Stabilize parallel test worker isolation across cleanup locks and canary probes": https://github.com/dmitry-ai/harness/issues/794
		ok_all, detail_all = CanaryProbe(WT_ROOT, enforce_wall_clock=not dfh_is_parallel_worker_env()).run()
		self.assertTrue(ok_all, detail_all)
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			repo = _seed_canary_snapshot_repo(root)
			store = root / 'store'
			sha1 = promote_runtime_snapshot(repo, store_dir=store)['commit_sha']
			bad_pre = 'from pathlib import Path\nimport json\nimport sys\nsys.path.insert(0, str(Path(__file__).resolve().parent))\nimport agent_tools.completion\nif "__main__" == __name__:\n\tsys.stdout.write(json.dumps({}))\n'
			(repo / 'scripts/check_pre_invocation.py').write_text(bad_pre, encoding='utf-8')
			_git(repo, 'add', 'scripts/check_pre_invocation.py')
			_git(repo, 'commit', '--no-verify', '-m', 'eager completion import')
			blocked = promote_runtime_snapshot(repo, store_dir=store)
			self.assertFalse(blocked['valid'], blocked)
			self.assertFalse(blocked['promoted'], blocked)
			self.assertEqual(sha1, json.loads((store / 'current.json').read_text(encoding='utf-8'))['current'])
			bad_gcm = 'class GlobalCustomizationManager:\n\t@staticmethod\n\tdef canonical_global_hooks(primary=None):\n\t\treturn {"doc4-anti-slop-gate": {"PreToolUse": [{"matcher": "write_file|edit_file", "hooks": [{"type": "command", "command": "python harness_hook_runner.py check_markdown_slop.py"}]}]}, "rules-and-server-gate": {"PreToolUse": [{"matcher": "write_file|edit_file", "hooks": [{"type": "command", "command": "python harness_hook_runner.py check_rules_and_server_gate.py"}]}]}}\n'
			embed_rg = 'class RulesServerGate:\n\tdef __apply_markdown_slop(self, name, payload):\n\t\tif name in ("edit_file", "write_file"):\n\t\t\treturn MarkdownSlopGate(payload).run()\n\tdef run(self):\n\t\treturn self.__apply_markdown_slop("write_file", {})\n'
			st_dup = _seed_staging_dir(root, 'st_dup', gcm_src=bad_gcm, rg_gate_src=embed_rg)
			self.assertFalse(dfh_run_hook_spec_canary(st_dup)[0])
			bad_ops = 'def dfh_format_turn_begin_message(canon_root, res, *, conversation_id=None):\n\treturn {"injectSteps": [{"systemMessage": {"systemMessage": f"Harness PreInvocation: turn-begin initialized (turn_key={res[\'turn_key\']})."}}]}\n'
			st_ops = _seed_staging_dir(root, 'st_ops', ops_src=bad_ops)
			self.assertFalse(dfh_run_hook_spec_canary(st_ops)[0])
	# @used-by :mod:`unittest`
	def test_07_staged_gates_catches_culp_2_gcm_culp_3_init_and_culp_6_cli_runner(self) -> None:
		from Df.Harness.Gate.StagedGates import StagedGates
		with tempfile.TemporaryDirectory() as td:
			repo = _seed_staged_repo(Path(td).resolve())
			init_p = repo / 'scripts/agent_tools/__init__.py'
			init_p.write_text('# 2026-12-06 Dmitrii Fediuk https://github.com/dmitrii-fediuk\nfrom . import statements as df_analysis\n', encoding='utf-8')
			_git(repo, 'add', 'scripts/agent_tools/__init__.py')
			self.assertTrue(any(('HookStartupBudgetSpecification' in e for e in StagedGates(repo, ['scripts/agent_tools/__init__.py'], use_index=True).verify())))
			cli_p = repo / 'scripts/Df/Harness/Upwork/CliRunner.py'
			cli_p.write_text('# 2026-12-06 Dmitrii Fediuk https://github.com/dmitrii-fediuk\nfrom Df.Harness.Completion.AnswerPreparer import AnswerPreparer\nclass CliRunner:\n\t# @used-by :mod:`Df.Harness.Upwork.CliRunner`\n\tdef run(self) -> int:\n\t\treturn 0\n', encoding='utf-8')
			_git(repo, 'add', 'scripts/Df/Harness/Upwork/CliRunner.py')
			self.assertTrue(any(('HookStartupBudgetSpecification' in e for e in StagedGates(repo, ['scripts/Df/Harness/Upwork/CliRunner.py'], use_index=True).verify())))
			gcm_p = repo / 'scripts/Df/Harness/Upwork/GlobalCustomizationManager.py'
			gcm_p.write_text('# 2026-12-06 Dmitrii Fediuk https://github.com/dmitrii-fediuk\nclass GlobalCustomizationManager:\n\t# @used-by :mod:`Df.Harness.Upwork.GlobalCustomizationManager`\n\t@staticmethod\n\tdef canonical_global_hooks(primary=None) -> dict:\n\t\treturn {"doc4-anti-slop-gate": {"PreToolUse": [{"matcher": "write_file|edit_file", "hooks": [{"type": "command", "command": "python harness_hook_runner.py check_markdown_slop.py"}]}]}, "rules-and-server-gate": {"PreToolUse": [{"matcher": "write_file|edit_file", "hooks": [{"type": "command", "command": "python harness_hook_runner.py check_rules_and_server_gate.py"}]}]}}\n', encoding='utf-8')
			_git(repo, 'add', 'scripts/Df/Harness/Upwork/GlobalCustomizationManager.py')
			self.assertTrue(any(('HookManifestOverlapSpecification' in e for e in StagedGates(repo, ['scripts/Df/Harness/Upwork/GlobalCustomizationManager.py'], use_index=True).verify())))
if '__main__' == __name__:
	unittest.main()
