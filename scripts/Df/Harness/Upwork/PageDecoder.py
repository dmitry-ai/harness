# 2026-11-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from Df.Harness.Upwork.JobUrlParser import JobUrlParser
import json
import re
# 2026-11-26 "Move analysis workflow classes into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/380
class PageDecoder:
	# @used-by :func:`agent_tools.upwork_extract.decode_page()`
	# @used-by :meth:`Df.Harness.Upwork.JobExtractor.JobExtractor.__capture_on_page()`
	# @used-by :meth:`test_df_harness_s11_wave2a_upwork.DfHarnessS11Wave2aUpworkTests.test_upwork_extract_classes()`
	def __init__(self, page, job_id: str) -> None:
		self.__page = page
		self.__job_id = job_id
	# @used-by :func:`agent_tools.upwork_extract.decode_page()`
	# @used-by :meth:`Df.Harness.Upwork.JobExtractor.JobExtractor.__capture_on_page()`
	# @used-by :meth:`test_df_harness_s11_wave2a_upwork.DfHarnessS11Wave2aUpworkTests.test_upwork_extract_classes()`
	def decode(self) -> dict:
		if not isinstance(self.__page, dict):
			raise ValueError('Browser page state is unavailable')
		raw = self.__page.get('nuxt') or ''
		decoded = JobUrlParser.resolve_nuxt_devalue(json.loads(raw)) if raw else {}
		details = (decoded.get('vuex') or {}).get('jobDetails') or {} if isinstance(decoded, dict) else {}
		if (details.get('job') or {}).get('ciphertext') == self.__job_id:
			r = details
		else:
			status = ' '.join((str(self.__page.get(k) or '') for k in ('title', 'heading', 'body')))
			if re.search('access denied|not authorized|no longer available|do not have permission|don.t have permission', status, re.I):
				raise PermissionError('Upwork denies access to this job. No job data captured; do not bypass the restriction.')
			if not raw:
				raise ValueError('Selected tab has no Upwork source data; it may be unloaded or use an unsupported page format')
			raise ValueError('Selected page data does not match the requested job ID')
		return r
