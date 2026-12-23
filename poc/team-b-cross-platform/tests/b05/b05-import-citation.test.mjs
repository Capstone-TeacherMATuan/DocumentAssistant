import fs from 'fs';
import path from 'path';
import { fileURLToPath } from 'url';
import { Cite } from '../../src/b05-import-citation/node_modules/@citation-js/core/lib/index.js';
import {
  formatBibliography,
  runRoundTrip,
  detectDuplicates,
  lookupCrossrefDoi,
  lookupArxivId
} from '../../src/b05-import-citation/citation-engine.mjs';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const evidenceDir = path.resolve(__dirname, '../../experiments/B05/evidence');
const fixturePath = path.join(evidenceDir, 'references-100.json');

if (!fs.existsSync(fixturePath)) {
  console.error('Missing fixture. Run `npm run gen` first.');
  process.exit(1);
}

const rawFixture = JSON.parse(fs.readFileSync(fixturePath, 'utf-8'));

const results = {
  environment: {
    nodeVersion: process.version,
    platform: process.platform,
    timestamp: new Date().toISOString()
  },
  metrics: {},
  checks: {}
};

// 1. Format APA / IEEE / Chicago (SLO-38)
const styles = [
  { id: 'apa', file: 'export-apa.txt' },
  { id: 'ieee', file: 'export-ieee.txt' },
  { id: 'chicago-author-date', file: 'export-chicago.txt' }
];

const formatStats = {};
for (const { id, file } of styles) {
  const { output, durationMs } = formatBibliography(rawFixture, id);
  const lines = output.trim().split('\n').filter(Boolean);

  let valid = 0;
  for (const rec of rawFixture) {
    const year = String(rec.issued['date-parts'][0][0]);
    if (lines.some((l) => l.includes(year) && l.includes(rec.title.slice(0, 20)))) {
      valid++;
    }
  }

  formatStats[id] = {
    total: rawFixture.length,
    valid,
    accuracyPct: Number(((valid / rawFixture.length) * 100).toFixed(2)),
    durationMs
  };
  fs.writeFileSync(path.join(evidenceDir, file), output, 'utf-8');
}
results.metrics.bibliographyFormat = formatStats;

// 2. Round-trip BibTeX & RIS
results.metrics.roundTripBibtex = runRoundTrip(rawFixture, 'bibtex');
results.metrics.roundTripRis = runRoundTrip(rawFixture, 'ris');

// 3. Error handling (BibTeX lỗi)
let brokenCaught = false;
try {
  new Cite('@article{broken_entry, title={Unclosed brace');
} catch {
  brokenCaught = true;
}
results.checks.brokenBibtexHandled = brokenCaught;

// 4. Duplicate detection
results.checks.duplicateDetection = detectDuplicates(rawFixture, [
  rawFixture[0],
  { ...rawFixture[1], id: 'dup-doi', title: 'Changed Title Same DOI' },
  { ...rawFixture[2], id: 'unique-new', DOI: '10.1000/unique.999', title: 'New Paper' }
]);

// 5. External DOI & arXiv lookup
results.checks.externalLookups = {
  doiValid: await lookupCrossrefDoi('10.1145/3292500.3330701').catch((e) => ({ error: e.message })),
  arxivValid: await lookupArxivId('1706.03762').catch((e) => ({ error: e.message })),
  arxivInvalid: await lookupArxivId('9999.99999').catch((e) => ({ error: e.message }))
};

// Lưu JSON & CSV vào experiments/B05/evidence/
fs.writeFileSync(
  path.join(evidenceDir, 'b05-results.json'),
  JSON.stringify(results, null, 2),
  'utf-8'
);

const csvRows = [
  'Metric,Target,Actual,DurationMs,Status',
  `APA Format Accuracy,>=99%,${formatStats.apa.accuracyPct}%,${formatStats.apa.durationMs},${formatStats.apa.accuracyPct >= 99 ? 'PASS' : 'FAIL'}`,
  `IEEE Format Accuracy,>=99%,${formatStats.ieee.accuracyPct}%,${formatStats.ieee.durationMs},${formatStats.ieee.accuracyPct >= 99 ? 'PASS' : 'FAIL'}`,
  `Chicago Format Accuracy,>=99%,${formatStats['chicago-author-date'].accuracyPct}%,${formatStats['chicago-author-date'].durationMs},${formatStats['chicago-author-date'].accuracyPct >= 99 ? 'PASS' : 'FAIL'}`,
  `BibTeX Round-trip,>=99%,${results.metrics.roundTripBibtex.accuracyPct}%,N/A,${results.metrics.roundTripBibtex.accuracyPct >= 99 ? 'PASS' : 'FAIL'}`,
  `RIS Round-trip,>=99%,${results.metrics.roundTripRis.accuracyPct}%,N/A,${results.metrics.roundTripRis.accuracyPct >= 99 ? 'PASS' : 'FAIL'}`
];
fs.writeFileSync(path.join(evidenceDir, 'b05-summary.csv'), csvRows.join('\n'), 'utf-8');

console.log('=== B05 PoC EVIDENCE GENERATED ===');
console.log(csvRows.join('\n'));