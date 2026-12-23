import http from 'node:http';
import fs from 'node:fs';
import path from 'node:path';
import { chromium } from 'playwright';

const ROOT = process.cwd();
const READER_DIR = path.join(ROOT, 'poc/team-b-cross-platform/src/b02-pdf-reader');
const DATASET_DIR = path.join(ROOT, 'poc/team-b-cross-platform/tests/b02/local_b02_dataset');
const EVIDENCE_DIR = path.join(ROOT, 'poc/team-b-cross-platform/experiments/B02/evidence');
const SHOT_DIR = path.join(ROOT, 'poc/team-b-cross-platform/tests/b02/auto_screenshots');
const OUT_CSV = path.join(EVIDENCE_DIR, 'b02_10pdf_test_log.csv');

fs.mkdirSync(EVIDENCE_DIR, { recursive: true });
fs.mkdirSync(SHOT_DIR, { recursive: true });

function csvCell(v) {
  const s = String(v ?? '');
  return /[",\r\n]/.test(s) ? `"${s.replace(/"/g, '""')}"` : s;
}

function inferType(name) {
  const lower = name.toLowerCase();
  if (lower.includes('synthetic_20mb')) return 'synthetic_text_heavy';
  if (lower.includes('rotated')) return 'synthetic_rotated';
  if (lower.includes('synthetic_scan')) return 'synthetic_scan';
  if (lower.includes('scan')) return 'real_scan_no_ocr';
  if (lower.includes('tiengviet') || lower.includes('vn')) return 'vietnamese_no_doi';
  if (lower.includes('survey')) return 'arxiv_text_survey';
  return 'scientific_pdf';
}

function normToViewportRect(r, W, H, deg) {
  if (deg === 90)  return { x: (1 - r.y - r.h) * W, y: r.x * H,             w: r.h * W, h: r.w * H };
  if (deg === 180) return { x: (1 - r.x - r.w) * W, y: (1 - r.y - r.h) * H, w: r.w * W, h: r.h * H };
  if (deg === 270) return { x: r.y * W,             y: (1 - r.x - r.w) * H, w: r.h * W, h: r.w * H };
  return                  { x: r.x * W,             y: r.y * H,             w: r.w * W, h: r.h * H };
}

function startStaticServer(dir) {
  return new Promise((resolve) => {
    const server = http.createServer((req, res) => {
      const cleanUrl = (req.url || '/').split('?')[0];
      const filePath = path.join(dir, cleanUrl === '/' ? 'index.html' : cleanUrl);
      if (fs.existsSync(filePath) && fs.statSync(filePath).isFile()) {
        res.writeHead(200, {
          'Content-Type': filePath.endsWith('.html') ? 'text/html; charset=utf-8' : 'application/octet-stream',
        });
        fs.createReadStream(filePath).pipe(res);
      } else {
        res.writeHead(404);
        res.end('Not found');
      }
    });
    server.listen(0, '127.0.0.1', () => {
      const { port } = server.address();
      resolve({ server, url: `http://127.0.0.1:${port}` });
    });
  });
}

async function getCanvasSize(page) {
  return page.evaluate(() => {
    const c = document.getElementById('pdfCanvas');
    return { w: c.width, h: c.height };
  });
}

async function getFirstHlStyle(page) {
  return page.evaluate(() => {
    const el = document.querySelector('#overlay .hl');
    if (!el) return null;
    return {
      left: parseFloat(el.style.left),
      top: parseFloat(el.style.top),
      width: parseFloat(el.style.width),
      height: parseFloat(el.style.height),
    };
  });
}

// Chờ renderPage() + renderAnnotations() hoàn tất hẳn (tránh race condition khi đổi zoom/rotation)
async function selectAndWaitRerender(page, selector, value, expectedW, expectedH, timeout = 20000) {
  await page.evaluate(() => {
    window.__prevHl = document.querySelector('#overlay .hl');
  });
  await page.selectOption(selector, String(value));
  await page.waitForFunction(
    ({ ew, eh }) => {
      const c = document.getElementById('pdfCanvas');
      const el = document.querySelector('#overlay .hl');
      const dimOk = Math.abs(c.width - Math.floor(ew)) <= 2 && Math.abs(c.height - Math.floor(eh)) <= 2;
      return dimOk && Boolean(el) && el !== window.__prevHl;
    },
    { ew: expectedW, eh: expectedH },
    { timeout }
  );
  await page.evaluate(() => {
    delete window.__prevHl;
  });
}

async function main() {
  if (!fs.existsSync(DATASET_DIR)) {
    throw new Error(`Không tìm thấy thư mục dataset: ${DATASET_DIR}`);
  }
  const files = fs.readdirSync(DATASET_DIR).filter((f) => f.toLowerCase().endsWith('.pdf')).sort();
  if (files.length === 0) {
    throw new Error(`Không có file .pdf nào trong ${DATASET_DIR}`);
  }

  const { server, url } = await startStaticServer(READER_DIR);
  let browser;
  try {
    try {
      browser = await chromium.launch({ channel: 'msedge', headless: true });
    } catch {
      console.log('Không mở được Edge, chuyển sang Chromium của Playwright...');
      browser = await chromium.launch({ headless: true });
    }

    const context = await browser.newContext({ viewport: { width: 1440, height: 960 } });
    const page = await context.newPage();

    let promptReply = '';
    page.on('dialog', async (dialog) => {
      if (dialog.type() === 'prompt') await dialog.accept(promptReply);
      else await dialog.dismiss();
    });

    const rows = [];
    for (let i = 0; i < files.length; i++) {
      const fileName = files[i];
      const fullPath = path.join(DATASET_DIR, fileName);
      const sizeMB = (fs.statSync(fullPath).size / (1024 * 1024)).toFixed(2);
      const type = inferType(fileName);

      let pages = '';
      let embedRotate = '';
      let openOk = 'FAIL';
      let hlZoomRotOk = 'FAIL';
      let noteCrudOk = 'FAIL';
      let citeJumpOk = 'FAIL';
      const notes = [];

      console.log(`[${i + 1}/${files.length}] Đang kiểm thử: ${fileName} (${sizeMB} MiB)`);
      try {
        await page.goto(url, { waitUntil: 'networkidle', timeout: 30000 });
        // Xóa sạch localStorage trước khi nạp mỗi file để tránh dính khóa cũ từ file trước
        await page.evaluate(() => localStorage.clear());
        await page.setInputFiles('#pdfInput', fullPath);

        await page.waitForFunction(
          (fn) => document.getElementById('logOut').textContent.includes(`Đã nạp: ${fn} |`),
          fileName,
          { timeout: 30000 }
        );

        const logText = await page.locator('#logOut').textContent();
        const line = logText.split('\n').find((l) => l.includes(`Đã nạp: ${fileName} |`)) || '';
        const match = line.match(/\|\s*[\d.]+\s*MiB\s*\|\s*(\d+)\s*trang\s*\|\s*page1\s*\/Rotate=(\d+)°/);
        if (match) {
          pages = Number(match[1]);
          embedRotate = Number(match[2]);
          openOk = pages > 0 ? 'PASS' : 'FAIL';
        } else {
          openOk = 'FAIL';
          notes.push('Không parse được metadata từ log nạp PDF');
        }

        // Xác nhận trạng thái sạch ban đầu
        await page.waitForFunction(() => document.getElementById('annCount').textContent === '0');

        // 1) Tạo 1 annotation bằng thao tác kéo chuột ở phần đầu trang 1
        const size0 = await getCanvasSize(page);
        await page.evaluate(() => {
          const pane = document.getElementById('canvasPane');
          if (pane) {
            pane.scrollTop = 0;
            pane.scrollLeft = 0;
          }
        });
        const box = await page.locator('#overlay').boundingBox();
        if (!box) throw new Error('Không lấy được boundingBox của #overlay');

        const startX = box.x + Math.max(20, box.width * 0.14);
        const startY = box.y + Math.min(120, box.height * 0.15);
        const endX = box.x + Math.min(box.width - 20, box.width * 0.52);
        const endY = startY + Math.min(34, box.height * 0.06);

        promptReply = 'Auto note B02';
        await page.mouse.move(startX, startY);
        await page.mouse.down();
        await page.mouse.move(endX, endY, { steps: 5 });
        await page.mouse.up();

        await page.waitForFunction(() => document.getElementById('annCount').textContent === '1', { timeout: 5000 });
        const hl0 = await getFirstHlStyle(page);

        // Đọc đúng khóa localStorage của file hiện tại
        const normSaved = await page.evaluate((fn) => {
          const raw = localStorage.getItem(`b02_anns_${fn}`);
          const arr = raw ? JSON.parse(raw) : [];
          return arr[0]?.anchor?.rects?.[0] || null;
        }, fileName);

        // 2) Đổi tuần tự Zoom=1.5 rồi Xoay thêm=90° để tránh race condition
        await selectAndWaitRerender(page, '#zoomSel', '1.5', size0.w * 1.5, size0.h * 1.5);
        await selectAndWaitRerender(page, '#rotSel', '90', size0.h * 1.5, size0.w * 1.5);

        const size1 = await getCanvasSize(page);
        const hl1 = await getFirstHlStyle(page);
        const totalRot1 = ((Number(embedRotate) || 0) + 90) % 360;

        let zoomRotErrPx = Infinity;
        let backErrPx = Infinity;

        if (!hl0) {
          notes.push('Không tìm thấy phần tử .hl ban đầu');
        } else if (!normSaved) {
          notes.push(`Không đọc được tọa độ chuẩn hóa từ localStorage (key=b02_anns_${fileName})`);
        } else if (!hl1) {
          notes.push('Không tìm thấy phần tử .hl sau khi zoom=1.5 / rot+90');
        } else {
          const expected = normToViewportRect(normSaved, size1.w, size1.h, totalRot1);
          zoomRotErrPx = Math.max(
            Math.abs(hl1.left - expected.x),
            Math.abs(hl1.top - expected.y),
            Math.abs(hl1.width - expected.w),
            Math.abs(hl1.height - expected.h)
          );
          const inBounds =
            hl1.left >= -1 &&
            hl1.top >= -1 &&
            hl1.left + hl1.width <= size1.w + 1 &&
            hl1.top + hl1.height <= size1.h + 1;

          if (zoomRotErrPx <= 1.5 && inBounds) {
            hlZoomRotOk = 'PASS';
          } else {
            notes.push(`Lệch tọa độ tại zoom=1.5/rot+90: err=${zoomRotErrPx.toFixed(3)}px, inBounds=${inBounds}`);
          }
        }

        // Chụp ảnh ở trạng thái zoom 1.5 + xoay 90° để kiểm tra trực quan
        const shotName = `${String(i + 1).padStart(2, '0')}_${fileName.replace(/\.pdf$/i, '')}_z150_r90.png`;
        await page.screenshot({ path: path.join(SHOT_DIR, shotName) });

        // Đưa tuần tự về Xoay thêm=0° rồi Zoom=1.0
        await selectAndWaitRerender(page, '#rotSel', '0', size0.w * 1.5, size0.h * 1.5);
        await selectAndWaitRerender(page, '#zoomSel', '1', size0.w, size0.h);

        const hlBack = await getFirstHlStyle(page);
        if (!hlBack) {
          hlZoomRotOk = 'FAIL';
          notes.push('Không tìm thấy phần tử .hl sau khi trả về zoom=1.0 / rot=0');
        } else if (hl0) {
          backErrPx = Math.max(
            Math.abs(hlBack.left - hl0.left),
            Math.abs(hlBack.top - hl0.top),
            Math.abs(hlBack.width - hl0.width),
            Math.abs(hlBack.height - hl0.height)
          );
          if (backErrPx > 1.5) {
            hlZoomRotOk = 'FAIL';
            notes.push(`Không trở về đúng tọa độ gốc: backErr=${backErrPx.toFixed(3)}px`);
          }
        }

        // 3) Kiểm tra Sửa & Xóa ghi chú (CRUD)
        const createdText = await page.locator('#annList .ann-item').first().textContent();
        promptReply = 'Auto note updated B02';
        await page.locator('#annList .ann-item button', { hasText: 'Sửa' }).first().click();
        await page.waitForFunction(() =>
          document.querySelector('#annList .ann-item')?.textContent.includes('Auto note updated B02')
        );
        await page.locator('#annList .ann-item button', { hasText: 'Xóa' }).first().click();
        await page.waitForFunction(() => document.getElementById('annCount').textContent === '0');
        if (createdText && createdText.includes('Auto note B02')) noteCrudOk = 'PASS';

        // 4) Kiểm tra Citation Deep Jump (FR2-D05-09)
        const expectedPage = Math.min(Number(pages) || 1, 2);
        await page.click('#btnSampleCite');
        await page.click('#btnJumpCite');
        await page.waitForFunction(
          (ep) =>
            document.getElementById('pageInput').value === String(ep) &&
            document.querySelectorAll('#overlay .hl.area').length >= 1,
          expectedPage,
          { timeout: 15000 }
        );
        citeJumpOk = 'PASS';

        // Xóa sạch localStorage sau mỗi file
        await page.evaluate(() => localStorage.clear());

        if (type.includes('scan')) notes.push('PDF scan không text layer: chỉ area box (cần kiểm tra mắt & OCR A01)');
        if (Number(embedRotate) !== 0) notes.push(`embed /Rotate=${embedRotate}° (cần kiểm tra mắt)`);
        if (type.includes('vietnamese')) notes.push('Kiểm tra mắt Unicode tiếng Việt');
        if (Number.isFinite(zoomRotErrPx)) notes.push(`dom_err=${zoomRotErrPx.toFixed(3)}px`);
        if (Number.isFinite(backErrPx)) notes.push(`back_err=${backErrPx.toFixed(3)}px`);
      } catch (err) {
        notes.push(`ERROR: ${err.message.split('\n')[0]}`);
      }

      rows.push([
        i + 1,
        fileName,
        type,
        sizeMB,
        pages,
        embedRotate,
        openOk,
        hlZoomRotOk,
        noteCrudOk,
        citeJumpOk,
        notes.join('; '),
      ]);
      console.log(`  -> open=${openOk} | hlZoomRot=${hlZoomRotOk} | crud=${noteCrudOk} | cite=${citeJumpOk} | ${notes.join('; ')}`);
    }

    const header =
      'no,file_name,type,size_mb,pages,embed_rotate,open_ok,highlight_zoom_rot_ok,note_crud_ok,citation_jump_ok,notes';
    const csv = [header, ...rows.map((r) => r.map(csvCell).join(','))].join('\n') + '\n';
    fs.writeFileSync(OUT_CSV, csv, 'utf8');
    console.log(`\nHoàn tất! Đã ghi báo cáo tự động vào: ${OUT_CSV}`);
    console.log(`Ảnh chụp kiểm tra mắt nằm tại: ${SHOT_DIR}`);
  } finally {
    await browser?.close();
    server.close();
  }
}

main().catch((err) => {
  console.error(err);
  process.exit(1);
});