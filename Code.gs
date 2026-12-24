/**
 * รายงาน NDVI เทียบอ้อยตัดเสร็จ ปี 69/70  — Google Apps Script Web App
 * ไฟล์ในโปรเจกต์: Code.gs (ไฟล์นี้) + Index.html
 */

// ===== ตั้งค่า =====
const REPORT_SHEET = 'reportNDVI';   // ชื่อแท็บสรุปรายเขต
const FARMER_SHEET = 'รายนก.';       // ชื่อแท็บรายนักเกษตร (ถ้าไม่มี แท็บรายนักเกษตรจะถูกซ่อน)
const SPREADSHEET_ID = '';           // เว้นว่างถ้าสคริปต์สร้างจากเมนู ส่วนขยาย > Apps Script ในชีต
                                     // ถ้าเป็นสคริปต์แยก ให้ใส่ ID ของ DatabaseNDVI6970
const PLOT_SHEET = 'plots';          // แท็บรายแปลง (ใช้กับแผนที่แบบเรียลไทม์) ดูหัวคอลัมน์ที่รองรับด้านล่าง
// ====================

/* แท็บ 'plots' แถวแรกเป็นหัวคอลัมน์ ชื่อที่รองรับ (ภาษาไทยหรืออังกฤษ ตัวใดตัวหนึ่ง):
   id | รหัสแปลง        — รหัสแปลง (ต้องตรงกับ pid บนแผนที่)
   farmer | ชาวไร่ | ชื่อ — ชื่อชาวไร่
   quota | โควตา
   zone | เขต
   area | ไร่ | พื้นที่    — ไร่ของแปลง
   status | สถานะ         — ตัดแล้ว / ตัดบางส่วน / ยังไม่ตัด  (ถ้าไม่มี จะคำนวณจาก cutPct)
   cutPct | %ตัด          — เปอร์เซ็นต์ที่ตัดแล้ว (ไม่บังคับ)  */

function doGet(e) {
  const api = e && e.parameter && e.parameter.api;
  if (api === 'ver')   return json_({ ver: getVersion_() }, e);
  if (api === 'plots') return json_(getPlots_(), e);
  if (api === 'report') return json_(getSheetData(), e);
  return HtmlService.createHtmlOutputFromFile('Index')
    .setTitle('Dashboard NDVI ปี 69/70')
    .addMetaTag('viewport', 'width=device-width, initial-scale=1')
    // อนุญาตให้ฝังในเว็บอื่น (เช่น แผนที่บน GitHub Pages)
    .setXFrameOptionsMode(HtmlService.XFrameOptionsMode.ALLOWALL);
}

function getSpreadsheet_() {
  return SPREADSHEET_ID ? SpreadsheetApp.openById(SPREADSHEET_ID)
                        : SpreadsheetApp.getActiveSpreadsheet();
}

function readSheet_(ss, name) {
  const sh = ss.getSheetByName(name);
  if (!sh) return null;
  const lr = sh.getLastRow(), lc = sh.getLastColumn();
  if (lr < 1 || lc < 1) return [];
  // ใช้ค่าที่แสดงในชีต (ตัวเลขมีคอมมา/เปอร์เซ็นต์) หน้าเว็บแปลงกลับเป็นตัวเลขเอง
  return sh.getRange(1, 1, lr, lc).getDisplayValues();
}

// หน้าเว็บเรียกฟังก์ชันนี้ทุกครั้งที่เปิด/กด "รีเฟรชข้อมูล"
function getSheetData() {
  const ss = getSpreadsheet_();
  return {
    reportName: REPORT_SHEET,
    report: readSheet_(ss, REPORT_SHEET),
    farmers: readSheet_(ss, FARMER_SHEET)
  };
}


// ---------- API สำหรับแผนที่ (เรียลไทม์) ----------
function json_(obj, e) {
  // รองรับ JSONP (พารามิเตอร์ callback) เพื่อให้เว็บบน GitHub อ่านได้โดยไม่ติด CORS
  const cb = e && e.parameter && e.parameter.callback;
  if (cb && /^[\w$.]+$/.test(cb)) {
    return ContentService.createTextOutput(cb + '(' + JSON.stringify(obj) + ')')
      .setMimeType(ContentService.MimeType.JAVASCRIPT);
  }
  return ContentService.createTextOutput(JSON.stringify(obj)).setMimeType(ContentService.MimeType.JSON);
}

// ตัวเลขเวอร์ชัน: เปลี่ยนทุกครั้งที่ไฟล์ชีตถูกแก้ไข แผนที่ถามค่านี้ทุก 30 วินาที แล้วโหลดข้อมูลเต็มเฉพาะเมื่อเปลี่ยน
function getVersion_() {
  const id = getSpreadsheet_().getId();
  return String(DriveApp.getFileById(id).getLastUpdated().getTime());
}

function pick_(hdr, names) {
  for (const n of names) {
    const i = hdr.indexOf(n.toLowerCase());
    if (i >= 0) return i;
  }
  return -1;
}

function statusOf_(raw, cutPct) {
  const t = String(raw || '').replace(/\s+/g, '');
  if (t.indexOf('บางส่วน') >= 0 || t === 'part') return 'part';
  if (t.indexOf('ยังไม่') >= 0 || t === 'unc') return 'unc';
  if (t.indexOf('ตัด') >= 0 || t === 'cut') return 'cut';
  if (!isNaN(cutPct)) return cutPct >= 80 ? 'cut' : (cutPct <= 20 ? 'unc' : 'part');
  return 'unk';
}

function getPlots_() {
  const sh = getSpreadsheet_().getSheetByName(PLOT_SHEET);
  if (!sh) return { error: 'ไม่พบแท็บ ' + PLOT_SHEET };
  const v = sh.getDataRange().getValues();
  if (v.length < 2) return { meta: {}, plots: [] };
  const hdr = v[0].map(function (h) { return String(h).trim().toLowerCase(); });
  const c = {
    id: pick_(hdr, ['id', 'รหัสแปลง', 'pid']),
    farmer: pick_(hdr, ['farmer', 'ชาวไร่', 'ชื่อ', 'ชื่อชาวไร่']),
    quota: pick_(hdr, ['quota', 'โควตา']),
    zone: pick_(hdr, ['zone', 'เขต']),
    area: pick_(hdr, ['area', 'ไร่', 'พื้นที่']),
    status: pick_(hdr, ['status', 'สถานะ']),
    cutPct: pick_(hdr, ['cutpct', '%ตัด', 'เปอร์เซ็นต์ตัด'])
  };
  if (c.id < 0) return { error: 'แท็บ ' + PLOT_SHEET + ' ไม่มีคอลัมน์ id / รหัสแปลง' };
  const plots = [];
  for (let r = 1; r < v.length; r++) {
    const row = v[r];
    const id = String(row[c.id]).trim();
    if (!id) continue;
    const cut = c.cutPct >= 0 ? parseFloat(String(row[c.cutPct]).replace('%', '')) : NaN;
    plots.push({
      id: id,
      farmer: c.farmer >= 0 ? String(row[c.farmer]) : '',
      quota: c.quota >= 0 ? String(row[c.quota]) : '',
      zone: c.zone >= 0 ? String(row[c.zone]) : '',
      area: c.area >= 0 ? Number(row[c.area]) || 0 : 0,
      cutPct: isNaN(cut) ? 0 : cut,
      status: statusOf_(c.status >= 0 ? row[c.status] : '', cut)
    });
  }
  const tz = Session.getScriptTimeZone();
  return { meta: { updated: Utilities.formatDate(new Date(), tz, 'dd/MM/yyyy HH:mm') }, plots: plots };
}


// ---------- ตัวช่วย: สร้างแท็บ plots พร้อมหัวคอลัมน์ ----------
// รันฟังก์ชันนี้ 1 ครั้งจากเมนู Run แล้วนำข้อมูลรายแปลงมาวางต่อจากแถวหัวตาราง
function setupPlotsSheet() {
  const ss = getSpreadsheet_();
  let sh = ss.getSheetByName(PLOT_SHEET);
  if (!sh) sh = ss.insertSheet(PLOT_SHEET);
  if (sh.getLastRow() === 0) {
    sh.getRange(1, 1, 2, 7).setValues([
      ['id', 'farmer', 'quota', 'zone', 'area', 'status', 'cutPct'],
      ['P0001', 'ตัวอย่าง ชื่อชาวไร่', '1001', '1', 12.5, 'ยังไม่ตัด', 0]
    ]);
    sh.setFrozenRows(1);
    sh.getRange(1, 1, 1, 7).setFontWeight('bold').setBackground('#e6f4ea');
  }
  SpreadsheetApp.getUi && SpreadsheetApp.getActive() && SpreadsheetApp.getActive().toast('สร้างแท็บ ' + PLOT_SHEET + ' แล้ว', 'พร้อมใช้งาน');
}
