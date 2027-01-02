# 2026-12-31 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from unittest.mock import patch
from Df.Harness.Command.ShellCallNormalizer import ShellCallNormalizer
from Df.Harness.Gate.ActiveTurnPointer import ActiveTurnPointer
from Df.Harness.Gate.ExternalWriteGate import ExternalWriteGate
from Df.Harness.Gate.PreToolRegistry import PreToolRegistry
from Df.Harness.Hook.AdvisoryBus import AdvisoryBus
from agent_tools.gates import external_write
import atexit
import shutil
import tempfile
import unittest
# 2026-12-31
# "Support read-only GraphQL and owned-repo soft-redirect in ExternalWriteGate":
# https://github.com/dmitry-ai/harness/issues/1587
class T237(unittest.TestCase):
	_TMP = Path(tempfile.mkdtemp(prefix='df_t236_')).resolve()
	_WARM = (PreToolRegistry.discover(tool_name='run_command'), ExternalWriteGate().check('run_command', {'CommandLine': 'echo warm'}))
	atexit.register(shutil.rmtree, _TMP, True)
	# 2026-12-31
	# "Support read-only GraphQL and owned-repo soft-redirect in ExternalWriteGate":
	# https://github.com/dmitry-ai/harness/issues/1587
	# @used-by :mod:`unittest`
	def t1(self) -> None:
		self.assertEqual(ShellCallNormalizer.SHELL_TOOLS, ExternalWriteGate.TOOLS)
		self.assertEqual(ShellCallNormalizer.SHELL_TOOLS, external_write.TOOLS)
		self.assertEqual(ShellCallNormalizer.SHELL_TOOLS, PreToolRegistry.BUILTIN_TOOLS_MANIFEST['external_write'])
		gate = ExternalWriteGate()
		cmd = 'gh issue create --repo octocat/hello-world --title x'
		cases = (('run_command', {'CommandLine': cmd}), ('bash', {'command': cmd}), ('exec_command', {'cmd': cmd}), ('exec', {'command': cmd}), ('shell', {'command': cmd}))
		for tool, args in cases:
			res = gate.check(tool, args, {'cwd': str(self._TMP)})
			self.assertIsInstance(res, str, tool)
			self.assertIn('df_github_issue.py', str(res))
	# 2026-12-31
	# "Support read-only GraphQL and owned-repo soft-redirect in ExternalWriteGate":
	# https://github.com/dmitry-ai/harness/issues/1587
	# @used-by :mod:`unittest`
	def t2(self) -> None:
		gate = ExternalWriteGate()
		allowed = (
			"gh api graphql -f query='{ viewer { login } }'",
			"gh api graphql --raw-field query='query Get($n: Int!) { repository(owner:\"a\",name:\"b\") { issue(number:$n) { title } } }'",
			"gh api graphql -X POST -f query='query { node(id:\"x\") { ... on Issue { mutation } } }'",
			"gh api /graphql -F owner=dmitry-ai -f query='query { viewer { login } }'",
		)
		for cmd in allowed:
			self.assertIsNone(gate.check('run_command', {'CommandLine': cmd}), cmd)
		denied = (
			"gh api graphql -f query='mutation { createIssue(input:{}) { clientMutationId } }'",
			"gh api graphql -fquery='mutation { createIssue(input:{}) { clientMutationId } }'",
			"gh api graphql -f query='query A { viewer { login } } mutation B { closeIssue(input:{}) { clientMutationId } }'",
			"gh api graphql -f query='subscription { issueUpdated { id } }'",
			'gh api graphql -F query=@mut.graphql',
			'gh api graphql -Fquery=@mut.graphql',
			'gh api graphql --input payload.json',
			"gh api graphql -f query='{ viewer { login } }' -f query='mutation { x }'",
			'gh api repos/octocat/hello-world/issues -ftitle=pwned',
			"gh api --method=POST -X DELETE graphql -f query='{ viewer { login } }'",
			'gh api -X GET -X POST repos/octocat/hello-world/issues -f title=pwned',
			'gh api graphql -f query="$OP { createIssue(input:{}) { clientMutationId } }"',
			'gh api graphql -f query="${OP} { x }"',
			'gh api graphql -f query="$env:OP { x }"',
			'gh api graphql -f query="$(echo mutation) { x }"',
			'gh api graphql -f query="query { viewer { login } } $TAIL"',
		)
		for cmd in denied:
			res = gate.check('run_command', {'CommandLine': cmd})
			self.assertIsInstance(res, str, cmd)
			self.assertIn('df_github_issue.py', str(res), cmd)
	# 2026-12-31
	# "Support read-only GraphQL and owned-repo soft-redirect in ExternalWriteGate":
	# https://github.com/dmitry-ai/harness/issues/1587
	# @used-by :mod:`unittest`
	def t3(self) -> None:
		gate = ExternalWriteGate()
		self.assertIn('df_github_issue.py', str(gate.check('run_command', {'CommandLine': 'gh issue edit --repo dmitry-ai/harness 1 --title x'})))
		res_iss = gate.check('bash', {'command': 'HARNESS_ADVISED_OVERRIDE="urgent-meta" gh issue edit --repo dmitry-ai/harness 1 --title x'})
		self.assertIsInstance(res_iss, dict)
		self.assertEqual('allow', res_iss.get('decision'))
		self.assertEqual('urgent-meta', res_iss['advisory']['override_reason'])
		res_rel = gate.check('exec_command', {'cmd': 'HARNESS_ADVISED_OVERRIDE="hotfix" gh release create v1.0 --repo dmitry-ai/harness'})
		self.assertIsInstance(res_rel, dict)
		self.assertEqual('allow', res_rel.get('decision'))
		self.assertEqual('hotfix', res_rel['advisory']['override_reason'])
		proj = self._TMP / 'uw_proj'
		(proj / 'ꘖ/data/turns').mkdir(parents=True, exist_ok=True)
		self.assertIsNone(gate.check('run_command', {'CommandLine': f'python scripts/df_github_issue.py create --repo dmitry-ai/harness --project-root "{proj}"'}, {'cwd': str(proj)}))
		# 2027-01-02
		# "Route Gate and TurnStatePerimeterCheck runtime lookups to V3 contours (Slice B2)":
		# https://github.com/dmitry-ai/harness/issues/1711
		v3_proj = self._TMP / 'uw_v3_proj'
		(v3_proj / 'ꘖ/Ⰿ/♕/turns').mkdir(parents=True, exist_ok=True)
		(v3_proj / 'ꘖ/Ⰿ/♕/project.json').write_text('{"fs_version":3}\n', encoding='utf-8')
		with patch('agent_tools.path_registry.project_paths', side_effect=ValueError('fallback')):
			self.assertEqual(v3_proj, ExternalWriteGate.upwork_project_root_for_command(f'echo "{v3_proj}"', payload={'cwd': str(v3_proj)}))
	# 2026-12-31
	# "Support read-only GraphQL and owned-repo soft-redirect in ExternalWriteGate":
	# https://github.com/dmitry-ai/harness/issues/1587
	# @used-by :mod:`unittest`
	def t4(self) -> None:
		gate = ExternalWriteGate()
		no_git = self._TMP / 'no_git'
		no_git.mkdir(exist_ok=True)
		owned_cwd = str(Path(__file__).resolve().parents[2])
		denied = (
			('HARNESS_ADVISED_OVERRIDE="try" gh issue edit --repo octocat/hello-world 1 --title x', str(no_git)),
			('HARNESS_ADVISED_OVERRIDE="try" gh issue edit 1 --title x', str(no_git)),
			('HARNESS_ADVISED_OVERRIDE="try" gh issue edit --repo dmitry-ai/harness 1 && gh issue edit --repo octocat/hello-world 2', str(no_git)),
			('GH_REPO=octocat/hello-world HARNESS_ADVISED_OVERRIDE="x" gh issue edit 1 --title pwned', owned_cwd),
			('$env:GH_REPO="octocat/hello-world"; $env:HARNESS_ADVISED_OVERRIDE="x"; gh issue edit 1 --title pwned', owned_cwd),
			('cd C:/tmp && HARNESS_ADVISED_OVERRIDE="x" gh issue edit 1 --title pwned', owned_cwd),
			('HARNESS_ADVISED_OVERRIDE="x" gh issue edit https://github.com/octocat/hello-world/issues/1 --repo dmitry-ai/harness --title pwned', owned_cwd),
			('HARNESS_ADVISED_OVERRIDE="x" gh issue edit --repo octocat/hello-world --repo dmitry-ai/harness 1 --title pwned', owned_cwd),
		)
		for cmd, cwd in denied:
			res = gate.check('run_command', {'CommandLine': cmd}, {'cwd': cwd})
			self.assertIsInstance(res, str, cmd)
			self.assertIn('df_github_issue.py', str(res), cmd)
	# 2026-12-31
	# "Support read-only GraphQL and owned-repo soft-redirect in ExternalWriteGate":
	# https://github.com/dmitry-ai/harness/issues/1587
	# @used-by :mod:`unittest`
	def t5(self) -> None:
		tdir = self._TMP / 'turns'
		tdir.mkdir(exist_ok=True)
		bind = {'turn_key': 'tk236', 'turns_dir': str(tdir)}
		cmd = 'HARNESS_ADVISED_OVERRIDE="diag" gh issue edit --repo dmitry-ai/harness 1 --title x'
		fake_gate = [{'check': external_write.check, 'module': 'agent_tools.gates.external_write', 'name': external_write.NAME, 'priority': external_write.PRIORITY, 'tools': external_write.TOOLS}]
		with patch.object(PreToolRegistry, 'discover', return_value=fake_gate), patch.object(ActiveTurnPointer, 'resolve_turn_context', return_value=bind):
			dec = PreToolRegistry().run('bash', {'command': cmd}, {'conversationId': '11111111-1111-4111-8111-111111111111', 'cwd': str(self._TMP)}, record_stall=False)
		self.assertEqual('allow', dec.get('decision'))
		self.assertIn('[HARNESS HINT]', str(dec.get('reason') or ''))
		self.assertTrue(AdvisoryBus.advisories_path(tdir, 'tk236').is_file())
if '__main__' == __name__:
	unittest.main()