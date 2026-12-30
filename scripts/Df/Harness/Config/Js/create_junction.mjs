// 2026-12-30 Dmitrii Fediuk https://github.com/dmitrii-fediuk
import fs from 'node:fs';
/**
 * 2026-12-30
 * "Extract native_links inline Node.js junction blob into create_junction.mjs":
 * https://github.com/dmitry-ai/harness/issues/1378
 * @private
 * @used-by scripts/Df/Harness/lib/native_links.py
 * @used-by {@link import('./create_junction.mjs')}
 */
const _run = (target, linkPath) => {
	fs.symlinkSync(target, linkPath, 'junction');
};
_run(process.argv[2], process.argv[3]);