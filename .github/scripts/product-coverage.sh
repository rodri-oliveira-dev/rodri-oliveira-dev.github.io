#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/../.."
mkdir -p coverage
rm -f coverage/lcov.info
node --test --experimental-test-coverage \
  --test-coverage-include='assets/js/**' \
  --test-coverage-include='sw.js' \
  --test-coverage-include='docs/evidence/issue-540/extract-lighthouse.mjs' \
  --test-coverage-include='docs/evidence/issue-540/measure-navigation.cjs' \
  --test-reporter=spec --test-reporter-destination=stdout \
  --test-reporter=lcov --test-reporter-destination=coverage/lcov.info \
  .github/scripts/test-site-i18n.cjs \
  .github/scripts/test-pwa.cjs \
  .github/scripts/test-pwa-web-push.mjs \
  .github/scripts/test-services.cjs \
  .github/scripts/test-webmcp.mjs \
  .github/scripts/test-webmcp-services.mjs \
  .github/scripts/test-browser-product.cjs \
  .github/scripts/test-navigation-motion.mjs \
  .github/scripts/test-analytics-unit.cjs \
  .github/scripts/test-authorial-client.cjs \
  .github/scripts/test-pwa-client-states.cjs \
  .github/scripts/test-security-edge-policy.cjs \
  .github/scripts/test-performance-evidence.mjs

node --input-type=commonjs - <<'NODE'
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const records = fs.readFileSync('coverage/lcov.info', 'utf8').split('end_of_record');
const covered = new Map();
const evidenceTools = [
  'docs/evidence/issue-540/extract-lighthouse.mjs',
  'docs/evidence/issue-540/measure-navigation.cjs',
];
for (const record of records) {
  const source = record.match(/^SF:(.+)$/m)?.[1];
  if (!source) continue;
  const relative = path.relative(process.cwd(), path.resolve(source.trim())).split(path.sep).join('/');
  assert.ok(relative === 'sw.js' || relative.startsWith('assets/js/') || evidenceTools.includes(relative),
    'Unexpected coverage source: ' + relative);
  assert.ok(fs.existsSync(relative), 'Missing source: ' + relative);
  covered.set(relative, (covered.get(relative) || 0) + Number(record.match(/^LH:(\d+)$/m)?.[1] || 0));
}
for (const required of [
  'sw.js', 'assets/js/site.js', 'assets/js/authorial.js', 'assets/js/home-screen-install.js', 'assets/js/contrast.js',
  'assets/js/navigation-motion.mjs', 'assets/js/not-found.js',
  'assets/js/pwa-register.js', 'assets/js/analytics.mjs', 'assets/js/web-push-lifecycle.mjs', 'assets/js/web-push-platform.mjs',
  'assets/js/web-push-view.mjs', 'assets/js/webmcp-tools.mjs', 'assets/js/webmcp-services.mjs',
  ...evidenceTools,
]) {
  assert.ok(covered.get(required) > 0, 'No executed source lines in LCOV: ' + required);
}
console.log('LCOV validated for ' + covered.size + ' product and evidence source files.');
NODE

# The gateway tests import the TypeScript handler directly as well as exercising
# the Wrangler bundle in Miniflare. Include the directly executed lines in the
# same LCOV artifact consumed by SonarQube. Include the audit CLI exercised
# by the dependency tests. The npm and gateway fixtures stay outside the report.
(
  cd edge/cloudflare-worker
  npm ci --include=dev --ignore-scripts --no-audit --no-fund
  npm run build
)
node --test --experimental-test-coverage \
  --test-coverage-include='edge/cloudflare-worker/src/**' \
  --test-coverage-include='edge/cloudflare-worker/scripts/audit-dependencies.mjs' \
  --test-reporter=spec --test-reporter-destination=stdout \
  --test-reporter=lcov --test-reporter-destination=coverage/worker-lcov.info \
  edge/cloudflare-worker/test/*.test.mjs
node --input-type=commonjs - <<'NODE'
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const worker = fs.readFileSync('coverage/worker-lcov.info', 'utf8');
const records = worker.split('end_of_record').filter((record) => record.trim());
const expected = new Set([
  'edge/cloudflare-worker/src/index.ts',
  'edge/cloudflare-worker/scripts/audit-dependencies.mjs',
]);
for (const record of records) {
  const source = record.match(/^SF:(.+)$/m)?.[1];
  const relative = path.relative(process.cwd(), path.resolve(source.trim())).split(path.sep).join('/');
  assert.ok(expected.delete(relative), 'Unexpected or duplicate Worker coverage source: ' + relative);
  assert.ok(Number(record.match(/^LH:(\d+)$/m)?.[1] || 0) > 0, 'Worker source was not executed: ' + relative);
}
assert.equal(expected.size, 0, 'Worker coverage is missing a required source');
fs.appendFileSync('coverage/lcov.info', worker);
console.log('LCOV includes directly executed Worker and npm audit source.');
NODE
