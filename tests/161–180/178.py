# 2026-12-30 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from Df.Apps.Magento.Common.MagentoCommandClassifier import MagentoCommandClassifier
from Df.Apps.Magento.Common.MagentoPosixReadOnlySpecification import MagentoPosixReadOnlySpecification
import unittest
# 2026-12-30
# "Extract MagentoPosixReadOnlySpecification to admit benign stream redirects and read-only POSIX
# SSH diagnostics":
# https://github.com/dmitry-ai/harness/issues/1373
class T178(unittest.TestCase):
	# 2026-12-30
	# "Extract MagentoPosixReadOnlySpecification to admit benign stream redirects and read-only POSIX
	# SSH diagnostics":
	# https://github.com/dmitry-ai/harness/issues/1373
	# @used-by :mod:`unittest`
	def t1(self) -> None:
		for cmd in ('ssh u@h "php bin/magento cache:status 2>&1"', 'ssh u@h "ls /html 2>/dev/null"', 'ssh u@h "ls /html >/dev/null"', 'ssh u@h "ls /html &>/dev/null"', 'ssh u@h "ls /html" 2>&1', 'ssh u@h "ls /html" 2>/dev/null', 'ssh u@h "crontab -l"', 'ssh u@h "awk \'{print $1}\' /html/a.log"', 'ssh u@h "jq . /html/a.json"', 'ssh u@h "cut -d: -f1 /html/a.log"', 'ssh u@h "uniq -c /html/a.log"', 'ssh u@h "zcat /html/a.gz"', 'ssh u@h "zgrep err /html/a.gz"', 'ssh u@h "sha256sum /html/a.php"', 'ssh u@h "md5sum /html/a.php"', 'ssh u@h "date -u +%Y-%m-%d"', 'ssh u@h "hostname -f"'):
			self.assertFalse(MagentoCommandClassifier.classify(cmd)['blocked'], cmd)
	# 2026-12-30
	# "Extract MagentoPosixReadOnlySpecification to admit benign stream redirects and read-only POSIX
	# SSH diagnostics":
	# https://github.com/dmitry-ai/harness/issues/1373
	# @used-by :mod:`unittest`
	def t2(self) -> None:
		for cmd in ('ssh u@h "echo ok;" 2>&1 "php bin/magento setup:upgrade"', 'ssh u@h "find . 2>&1 -delete"', 'ssh u@h "hostname 2>&1 evil.host"', 'ssh u@h "uniq 2>&1 in out"', 'ssh u@h "date 2>&1 -s 2020-01-01"', 'ssh u@h "sort 2>&1 -o /tmp/out f"', 'ssh u@h "rg 2>&1 --pre=sh pat"', 'ssh u@h "awk 2>&1 -i inplace \'{print}\' f"', 'ssh u@h "cat" < /dev/null', 'ssh u@h "echo x > /tmp/evil.php"'):
			self.assertTrue(MagentoCommandClassifier.classify(cmd)['blocked'], cmd)
	# 2026-12-30
	# "Extract MagentoPosixReadOnlySpecification to admit benign stream redirects and read-only POSIX
	# SSH diagnostics":
	# https://github.com/dmitry-ai/harness/issues/1373
	# @used-by :mod:`unittest`
	def t3(self) -> None:
		php_r = self._sh('ssh u@h', 'php', '-r', 'unlink("/tmp/x");')
		for cmd in (php_r, 'ssh u@h "crontab -e"', 'ssh u@h "crontab -r"', 'ssh u@h "crontab /tmp/f"', 'ssh u@h "crontab -"', 'ssh u@h "crontab -u root -l"', 'ssh u@h "awk -i inplace \'{print}\' f"', 'ssh u@h "awk -o out \'{print}\' f"', 'ssh u@h "awk -d out \'{print}\' f"', 'ssh u@h "awk -p out \'{print}\' f"', 'ssh u@h "awk -f /tmp/x.awk f"', 'ssh u@h "awk -E /tmp/x.awk f"', 'ssh u@h "awk -l mod \'{print}\' f"', 'ssh u@h "awk \'@load \\"filefuncs\\"\'"', 'ssh u@h "awk \'BEGIN{system(\\"id\\")}\'"', 'ssh u@h "awk \'BEGIN{print \\"id\\" | \\"sh\\"}\'"', 'ssh u@h "awk \'{print > \\"out\\"}\' f"', 'ssh u@h "uniq in out"', 'ssh u@h "date -s 2026-01-01"', 'ssh u@h "date -us 2026-01-01"', 'ssh u@h "date --file=/tmp/d"', 'ssh u@h "date 010100002026"', 'ssh u@h "hostname evil.host"', 'ssh u@h "sort --compress-program=sh f"', 'ssh u@h "sort -o out f"', 'ssh u@h "rg --pre=sh x"', 'ssh u@h "rm -rf /tmp/x"', 'ssh u@h "php bin/magento setup:upgrade"', 'ssh u@h "composer require a/b"', 'scp a u@h:/tmp'):
			self.assertTrue(MagentoCommandClassifier.classify(cmd)['blocked'], cmd)
	# 2026-12-30
	# "Extract MagentoPosixReadOnlySpecification to admit benign stream redirects and read-only POSIX
	# SSH diagnostics":
	# https://github.com/dmitry-ai/harness/issues/1373
	# @used-by :mod:`unittest`
	def t4(self) -> None:
		spec = MagentoPosixReadOnlySpecification
		for op, tgt in (('2>&1', ''), ('1>&2', ''), ('2>', '/dev/null'), ('>', '/dev/null'), ('&>', '/dev/null')):
			self.assertTrue(spec.is_safe_ro_redirect(op, tgt), f'{op} {tgt}')
		for op, tgt in (('2>&1', '-delete'), ('1>&2', 'evil'), ('<', '/dev/null'), ('>', '/tmp/x'), ('>>', '/tmp/x'), ('>', '&1'), ('>', '&2'), ('>', '$null'), ('>', '/DEV/NULL')):
			self.assertFalse(spec.is_safe_ro_redirect(op, tgt), f'{op} {tgt}')
		self.assertTrue(spec.is_posix_readonly('date', ('-d', 'yesterday', '+%F')))
		self.assertTrue(spec.is_posix_readonly('hostname', ()))
		self.assertFalse(spec.is_posix_readonly('env', ('FOO=bar',)))
	# 2026-12-30
	# "Extract MagentoPosixReadOnlySpecification to admit benign stream redirects and read-only POSIX
	# SSH diagnostics":
	# https://github.com/dmitry-ai/harness/issues/1373
	# @used-by :mod:`unittest`
	def t5(self) -> None:
		for ok in ('ssh u@h "awk -F: -v n=1 \'{print $1}\' /html/a.log"', 'ssh u@h "sort -rnk2 -t: /html/a.log"', 'ssh u@h "date --utc +%F"'):
			self.assertFalse(MagentoCommandClassifier.classify(ok)['blocked'], ok)
		awk_nl = 'ssh u@h "awk \'BEGIN{system \\\n(\\"id\\")}\'"'
		for bad in (awk_nl, 'ssh u@h "echo pwn > \'&1\'"', 'ssh u@h "echo pwn > \'$null\'"', 'ssh u@h "echo pwn > /DEV/NULL"', 'ssh u@h "ls" > \'&1\'', 'ssh u@h "ls" > \'$null\'', 'ssh u@h "awk -bi inplace \'{print}\' f"', 'ssh u@h "awk -W dump-variables=/tmp/o \'{print}\' f"', 'ssh u@h "awk --inc=inplace \'{print}\' f"', 'ssh u@h "awk --fi=/tmp/x.awk f"', 'ssh u@h "date --s=2020-01-01"', 'ssh u@h "date --s \'+2 days\'"', 'ssh u@h "date --f=/etc/passwd"', 'ssh u@h "sort --out=/tmp/o f"', 'ssh u@h "sort --comp=sh f"'):
			self.assertTrue(MagentoCommandClassifier.classify(bad)['blocked'], bad)
	# 2026-12-30
	# "Extract MagentoPosixReadOnlySpecification to admit benign stream redirects and read-only POSIX
	# SSH diagnostics":
	# https://github.com/dmitry-ai/harness/issues/1373
	# @used-by :meth:`T178.t3()`
	@staticmethod
	def _sh(prefix: str, exe: str, flag: str, body: str) -> str:
		return f"{prefix} \"{exe} {flag} '{body}'\""