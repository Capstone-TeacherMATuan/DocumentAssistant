import fs from 'fs';
import path from 'path';
import { fileURLToPath } from 'url';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const evidenceDir = path.resolve(__dirname, '../../experiments/B05/evidence');
fs.mkdirSync(evidenceDir, { recursive: true });

const records = [];
for (let i = 1; i <= 100; i++) {
  const isVietnamese = i % 5 === 0;
  records.push({
    id: `ref-${String(i).padStart(3, '0')}`,
    type: i % 3 === 0 ? 'paper-conference' : 'article-journal',
    title: isVietnamese
      ? `Nghiên cứu hệ thống quản lý tài liệu học thuật thông minh số ${i}`
      : `Smart Multi-Platform Research Document Management Study No. ${i}`,
    author: isVietnamese
      ? [
          { family: 'Nguyễn', given: 'Gia Thịnh' },
          { family: 'Trần', given: 'Văn Minh' }
        ]
      : [
          { family: 'Smith', given: 'Alice' },
          { family: 'Johnson', given: `Bob ${i}` }
        ],
    'container-title': isVietnamese
      ? 'Tạp chí Khoa học Công nghệ Việt Nam'
      : 'Journal of Software Engineering Systems',
    issued: { 'date-parts': [[2020 + (i % 7)]] },
    volume: String((i % 12) + 1),
    issue: String((i % 4) + 1),
    page: `${i * 2}-${i * 2 + 10}`,
    DOI: `10.1000/docassist.2026.${String(i).padStart(3, '0')}`
  });
}

const outPath = path.join(evidenceDir, 'references-100.json');
fs.writeFileSync(outPath, JSON.stringify(records, null, 2), 'utf-8');
console.log(`[B05] Generated 100 synthetic references -> ${outPath}`);