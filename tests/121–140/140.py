# 2026-12-29 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from Df.Harness.Analysis.Claim.InlineCalcVerifier import InlineCalcVerifier
import unittest
# 2026-12-29
# "Verify ungrounded prose inline arithmetic across exact and approximate operators":
# https://github.com/dmitry-ai/harness/issues/1276
# @used-by :mod:`unittest`
class T140(unittest.TestCase):
	# 2026-12-29
	# "Verify ungrounded prose inline arithmetic across exact and approximate operators":
	# https://github.com/dmitry-ai/harness/issues/1276
	# @used-by :mod:`unittest`
	def t1(self) -> None:
		v_bad, e_bad = InlineCalcVerifier('Budget 18000 + 6000 = 25000 bytes.', set()).extract()
		self.assertEqual(set(), v_bad)
		self.assertTrue(1 == len(e_bad) and 'derived_calc mismatch' in e_bad[0])
		for op in ('≈', '~=', '≅'):
			v_ap, e_ap = InlineCalcVerifier(f'Total 4023 + 3219 {op} 9999 items.', set()).extract()
			self.assertEqual(set(), v_ap)
			self.assertTrue(1 == len(e_ap) and 'derived_calc mismatch' in e_ap[0], op)
		v_ok, e_ok = InlineCalcVerifier('Budget 18000 + 6000 = 24000 bytes.', set()).extract()
		self.assertEqual((set(), []), (v_ok, e_ok))
	# 2026-12-29
	# "Verify ungrounded prose inline arithmetic across exact and approximate operators":
	# https://github.com/dmitry-ai/harness/issues/1276
	# @used-by :mod:`unittest`
	def t2(self) -> None:
		v_g, e_g = InlineCalcVerifier('Sum 4023 + 3219 = 7242 rows.', {'4023', '3219'}).extract()
		self.assertTrue('7242' in v_g and [] == e_g)
		for text in ('Fixture `4023 + 3219 = 9999` stays exempt.', 'Fixture ``4023 + 3219 = 9999`` stays exempt.'):
			v_un, e_un = InlineCalcVerifier(text, set()).extract()
			self.assertEqual((set(), []), (v_un, e_un))
			v_gr, e_gr = InlineCalcVerifier(text, {'4023', '3219'}).extract()
			self.assertTrue(set() == v_gr and 1 == len(e_gr) and 'derived_calc mismatch' in e_gr[0])
	# 2026-12-29
	# "Verify ungrounded prose inline arithmetic across exact and approximate operators":
	# https://github.com/dmitry-ai/harness/issues/1276
	# @used-by :mod:`unittest`
	def t3(self) -> None:
		for prose in ('Share 1000 / 3 ≈ 330 units.', 'Year 365 * 24 ≈ 8700 hours.', 'Span lines 10-20 = 11 lines.', 'Payload 512 * 1024 ≈ 500 KB.', 'Window 60 * 60 = 1 hour.'):
			self.assertEqual((set(), []), InlineCalcVerifier(prose, set()).extract(), prose)
		v_loose, e_loose = InlineCalcVerifier('Share 1000 / 3 ≈ 330 units.', {'1000', '3'}).extract()
		self.assertEqual((set(), []), (v_loose, e_loose))
		v_tight, e_tight = InlineCalcVerifier('Share 1000 / 3 ≈ 333 units.', {'1000', '3'}).extract()
		self.assertTrue('333' in v_tight and [] == e_tight)
if '__main__' == __name__:
	unittest.main()