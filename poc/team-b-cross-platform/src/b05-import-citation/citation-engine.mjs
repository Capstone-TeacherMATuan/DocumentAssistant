import { Cite, plugins } from '@citation-js/core';
import '@citation-js/plugin-bibtex';
import '@citation-js/plugin-ris';
import '@citation-js/plugin-csl';

const bibtexConfig = plugins.config.get('@bibtex');
if (bibtexConfig?.format) {
  bibtexConfig.format.asciiOnly = false;
}

function norm(value) {
  return typeof value === 'string' ? value.trim().normalize('NFC') : value;
}

export function formatBibliography(records, style) {
  const cite = new Cite(records);
  const start = performance.now();
  const output = cite.format('bibliography', {
    format: 'text',
    template: style,
    lang: 'en-US'
  });
  const durationMs = Number((performance.now() - start).toFixed(2));
  return { output, durationMs };
}

export function runRoundTrip(records, formatName) {
  const cite = new Cite(records);
  const exported = cite.format(formatName);
  const reimported = new Cite(exported).data;

  let preserved = 0;
  const diffs = [];

  for (const orig of records) {
    const parsed = reimported.find(
      (r) => norm(r.DOI) === norm(orig.DOI) || norm(r.title) === norm(orig.title)
    );

    const ok =
      parsed &&
      norm(parsed.title) === norm(orig.title) &&
      norm(parsed.DOI) === norm(orig.DOI) &&
      parsed.author?.length === orig.author.length &&
      parsed.issued?.['date-parts']?.[0]?.[0] === orig.issued['date-parts'][0][0];

    if (ok) {
      preserved++;
    } else {
      diffs.push({
        id: orig.id,
        reason: parsed ? 'field_mismatch' : 'missing_entry',
        expectedTitle: orig.title,
        actualTitle: parsed?.title ?? null
      });
    }
  }

  return {
    format: formatName,
    total: records.length,
    preserved,
    accuracyPct: Number(((preserved / records.length) * 100).toFixed(2)),
    diffCount: diffs.length,
    sampleDiffs: diffs.slice(0, 5)
  };
}

export function detectDuplicates(existingRecords, incomingRecords) {
  const existingDois = new Set(
    existingRecords.map((r) => r.DOI?.toLowerCase()).filter(Boolean)
  );
  return incomingRecords.map((item) => ({
    id: item.id,
    isDuplicate: Boolean(item.DOI && existingDois.has(item.DOI.toLowerCase()))
  }));
}

export async function lookupCrossrefDoi(doi) {
  const res = await fetch(
    `https://api.crossref.org/works/${encodeURIComponent(doi)}`,
    {
      headers: {
        'User-Agent': 'DocumentAssistant-PoC/1.0 (mailto:23120090@student.hcmus.edu.vn)'
      }
    }
  );
  if (!res.ok) return { status: res.status, error: 'not_found' };
  const json = await res.json();
  const msg = json.message;
  return {
    status: res.status,
    title: msg.title?.[0],
    year: msg.published?.['date-parts']?.[0]?.[0],
    storagePolicy: msg.link?.some((l) => l['content-type'] === 'application/pdf')
      ? 'fulltext_if_licensed'
      : 'metadata_only'
  };
}

export async function lookupArxivId(arxivId) {
  const res = await fetch(
    `https://export.arxiv.org/api/query?id_list=${encodeURIComponent(arxivId)}`
  );
  const xml = await res.text();
  const hasEntry = xml.includes('<entry>') && !xml.includes('<title>Error</title>');
  return { status: res.status, found: hasEntry };
}