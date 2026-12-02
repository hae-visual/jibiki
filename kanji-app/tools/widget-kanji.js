// Widget 字引 Jibiki cho iPhone — chạy bằng app Scriptable (miễn phí trên App Store).
// Mỗi lần làm mới hiện một chữ kanji Kanji Look and Learn đang cần ôn hoặc sắp học tới, lấy từ Anki trên máy tính
// qua server Jibiki (/api/widget) và Tailscale. Bấm vào widget để mở thẻ của chữ đó trong Jibiki.
// Cài đặt: xem phần "Widget trên iPhone" trong kanji-app/README.md.

// Địa chỉ Jibiki trên máy tính. Lấy code từ trang http://<máy tính>:8780/widget.html thì server đã điền sẵn.
const SERVER = "__JIBIKI__";
const LAM_MOI_PHUT = 30;              // iOS tự quyết thời điểm, đây chỉ là mong muốn

const fm = FileManager.local();
const CACHE = fm.joinPath(fm.documentsDirectory(), "jibiki-widget.json");
const mau = (sang, toi) => Color.dynamic(new Color(sang), new Color(toi));
const C = {
  nen: mau("#f5f5f0", "#12151b"),
  chu: mau("#1c2230", "#e5e8ee"),
  mo: mau("#5d6576", "#9aa3b2"),
  ai: mau("#2c4a8a", "#91a9ea"),
  shu: mau("#c0392b", "#ef7a6b"),
};
const MINCHO = size => new Font("HiraMinProN-W6", size);

async function layDuLieu() {
  try {
    const r = new Request(SERVER + "/api/widget");
    r.timeoutInterval = 25;
    const d = await r.loadJSON();
    if (!d.loi) fm.writeString(CACHE, JSON.stringify(d));
    return d;
  } catch (e) {
    // Máy tính tắt, Tailscale tắt…: hiện chữ lần trước.
    if (fm.fileExists(CACHE)) return { ...JSON.parse(fm.readString(CACHE)), offline: true };
    return { loi: "Không kết nối được máy tính. Bật Tailscale và kiểm tra máy tính đang chạy." };
  }
}

function them(stack, text, font, color, opts = {}) {
  const t = stack.addText(text);
  t.font = font;
  t.textColor = color;
  if (opts.lines) t.lineLimit = opts.lines;
  if (opts.center) t.centerAlignText();
  if (opts.scale) t.minimumScaleFactor = opts.scale;
  return t;
}
const nhan = d => (d.loai === "on" ? "CẦN ÔN" : "SẮP HỌC");
const ghiChu = d => d.offline ? "Chưa kết nối · chữ lần trước" : d.cu ? "Anki đang đóng · danh sách cũ" : "";

function wNho(w, d) {
  const top = w.addStack();
  them(top, nhan(d), Font.boldSystemFont(10), C.ai);
  top.addSpacer();
  them(top, `${d.so_on} ôn`, Font.mediumSystemFont(10), C.mo);   // số chữ còn phải ôn
  w.addSpacer();
  const k = w.addStack(); k.addSpacer(); them(k, d.kanji, MINCHO(58), C.chu); k.addSpacer();
  const hv = w.addStack(); hv.addSpacer(); them(hv, d.hv, Font.boldSystemFont(14), C.shu, { lines: 1, scale: 0.6 }); hv.addSpacer();
  const ng = w.addStack(); ng.addSpacer(); them(ng, d.nghia, Font.systemFont(12), C.mo, { lines: 1, scale: 0.7 }); ng.addSpacer();
  w.addSpacer();
}

function wVua(w, d, lon) {
  const row = w.addStack();
  row.centerAlignContent();
  const trai = row.addStack();
  trai.size = new Size(lon ? 120 : 96, 0);
  trai.layoutVertically();
  const k = trai.addStack(); k.addSpacer(); them(k, d.kanji, MINCHO(lon ? 84 : 66), C.chu); k.addSpacer();
  if (!lon) {  // cỡ lớn có dòng đếm riêng ở cuối
    trai.addSpacer(4);
    const dem = trai.addStack(); dem.addSpacer();
    them(dem, `Còn ${d.so_on} chữ cần ôn`, Font.mediumSystemFont(10), C.mo, { lines: 1, scale: 0.7 });
    dem.addSpacer();
  }
  row.addSpacer(12);
  const phai = row.addStack();
  phai.layoutVertically();
  them(phai, `${nhan(d)} · ${d.bai}`, Font.boldSystemFont(10), C.ai, { lines: 1, scale: 0.7 });
  phai.addSpacer(2);
  them(phai, d.hv, Font.boldSystemFont(lon ? 22 : 18), C.shu, { lines: 1, scale: 0.6 });
  them(phai, d.nghia, Font.mediumSystemFont(lon ? 16 : 14), C.chu, { lines: 2, scale: 0.8 });
  phai.addSpacer(3);
  const doc = [d.on && `On: ${d.on}`, d.kun && `Kun: ${d.kun}`].filter(Boolean).join("   ");
  if (doc) them(phai, doc, Font.systemFont(11), C.mo, { lines: 1, scale: 0.7 });
  if (!lon && d.nho) { phai.addSpacer(3); them(phai, d.nho, Font.italicSystemFont(11), C.mo, { lines: 2, scale: 0.85 }); }
  if (lon) {
    w.addSpacer(12);
    if (d.nho) {
      them(w, "Cách nhớ", Font.boldSystemFont(11), C.ai);
      w.addSpacer(2);
      them(w, d.nho, Font.systemFont(14), C.chu, { lines: 6, scale: 0.8 });
    }
    w.addSpacer();
    them(w, `Còn ${d.so_on} chữ cần ôn · ${d.so_moi} chữ chưa học`, Font.systemFont(11), C.mo, { lines: 1 });
  }
}

function wKhoaManHinh(w, d, loai) {
  if (loai === "accessoryInline") { them(w, `${d.kanji} ${d.hv} · ${d.nghia}`, Font.systemFont(12), Color.white()); return; }
  if (loai === "accessoryCircular") {
    w.addAccessoryWidgetBackground = true;
    const s = w.addStack(); s.addSpacer(); them(s, d.kanji, MINCHO(30), Color.white()); s.addSpacer();
    return;
  }
  const row = w.addStack();
  row.centerAlignContent();
  them(row, d.kanji, MINCHO(34), Color.white());
  row.addSpacer(8);
  const col = row.addStack(); col.layoutVertically();
  them(col, d.hv, Font.boldSystemFont(14), Color.white(), { lines: 1, scale: 0.6 });
  them(col, d.nghia, Font.systemFont(12), Color.white(), { lines: 2, scale: 0.7 });
}

async function taoWidget(loai) {
  const d = await layDuLieu();
  const w = new ListWidget();
  const khoa = loai && loai.startsWith("accessory");
  if (!khoa) { w.backgroundColor = C.nen; w.setPadding(14, 16, 14, 16); }
  w.refreshAfterDate = new Date(Date.now() + LAM_MOI_PHUT * 60 * 1000);
  if (d.loi) {
    them(w, "字引", MINCHO(18), khoa ? Color.white() : C.ai);
    w.addSpacer(4);
    them(w, d.loi, Font.systemFont(12), khoa ? Color.white() : C.mo, { lines: 4, scale: 0.7 });
    w.url = SERVER + "/";
    return w;
  }
  w.url = SERVER + "/#lookup/" + encodeURIComponent(d.kanji);
  if (khoa) wKhoaManHinh(w, d, loai);
  else if (loai === "small") wNho(w, d);
  else wVua(w, d, loai === "large" || loai === "extraLarge");
  const note = ghiChu(d);
  if (note && !khoa) { w.addSpacer(4); them(w, note, Font.systemFont(9), C.mo, { lines: 1 }); }
  return w;
}

const loai = config.widgetFamily || "medium";
const widget = await taoWidget(loai);
if (config.runsInWidget) Script.setWidget(widget);
else await widget.presentMedium();   // chạy trong app Scriptable: xem thử cỡ vừa
Script.complete();
