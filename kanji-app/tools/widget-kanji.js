// Widget 字引 Jibiki cho iPhone — chạy bằng app Scriptable (miễn phí trên App Store).
// Hiện một chữ kanji Kanji Look and Learn đang cần ôn hoặc sắp học tới, mỗi chữ một tiếng (24 chữ/ngày). Widget tải một loạt 72 chữ
// từ Anki trên máy tính (server Jibiki /api/widget, qua Tailscale) và lưu trên iPhone, nên máy tính tắt thì vẫn đổi
// chữ được khoảng ba ngày. Bấm vào widget để mở thẻ của chữ đó trong Jibiki.
// Cài đặt: xem phần "Widget trên iPhone" trong kanji-app/README.md.

// Địa chỉ Jibiki trên máy tính. Lấy code từ trang http://<máy tính>:8780/widget.html thì server đã điền sẵn.
const SERVER = "__JIBIKI__";
const LO = 72;             // số chữ mỗi lần tải: 72 × 1 tiếng = 3 ngày
const DOI_PHUT = 60;       // mỗi chữ hiện một tiếng (24 chữ/ngày); đổi số này nếu muốn nhanh hoặc chậm hơn
const TAI_LAI_PHUT = 60;   // tải lại loạt chữ tối đa mỗi giờ, để chữ đã ôn xong rời khỏi danh sách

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

// Loạt chữ đã lưu trên iPhone; quá TAI_LAI_PHUT thì tải loạt mới, không tải được (máy tính tắt, Tailscale tắt…)
// thì dùng tiếp loạt đã lưu và đánh dấu offline.
async function layLo() {
  let lo = null;
  try { lo = JSON.parse(fm.readString(CACHE)); } catch (e) {}
  if (!lo || !Array.isArray(lo.chu) || !lo.chu.length) lo = null;   // chưa có, hoặc bản widget cũ chỉ lưu một chữ
  if (lo && Date.now() - (lo.tai_luc || 0) < TAI_LAI_PHUT * 60000) return lo;
  try {
    const r = new Request(SERVER + "/api/widget?lo=" + LO);
    r.timeoutInterval = 15;
    const d = await r.loadJSON();
    if (d.chu && d.chu.length) {
      d.tai_luc = Date.now();
      fm.writeString(CACHE, JSON.stringify(d));
      return d;
    }
    if (!lo) return d;   // server trả lỗi (Anki chưa có chữ nào…)
  } catch (e) {
    if (!lo) return { loi: "Không kết nối được máy tính. Bật Tailscale và kiểm tra máy tính đang chạy." };
  }
  return { ...lo, offline: true };
}

// Chữ của khung DOI_PHUT phút hiện tại: theo giờ, không theo số lần iOS làm mới, nên lần làm mới nào trong cùng khung
// cũng ra cùng một chữ, và các chữ lần lượt hiện hết trước khi lặp lại.
function chuHienTai(lo) {
  const khung = Math.floor(Date.now() / (DOI_PHUT * 60000));
  return { ...lo.chu[khung % lo.chu.length], so_on: lo.so_on, so_moi: lo.so_moi, cu: lo.cu, offline: lo.offline,
           cap_nhat: lo.cap_nhat, het_khung: new Date((khung + 1) * DOI_PHUT * 60000) };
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
const ghiChu = d => d.offline ? `Chưa kết nối · chữ đã lưu lúc ${d.cap_nhat}` : d.cu ? "Anki đang đóng · danh sách cũ" : "";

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
  them(col, d.hv + (d.offline ? " ·cũ" : ""), Font.boldSystemFont(14), Color.white(), { lines: 1, scale: 0.6 });
  them(col, d.nghia, Font.systemFont(12), Color.white(), { lines: 2, scale: 0.7 });
}

async function taoWidget(loai) {
  const lo = await layLo();
  const w = new ListWidget();
  const khoa = loai && loai.startsWith("accessory");
  if (!khoa) { w.backgroundColor = C.nen; w.setPadding(14, 16, 14, 16); }
  if (lo.loi) {
    w.refreshAfterDate = new Date(Date.now() + 15 * 60000);   // chưa có chữ nào: thử lại sớm
    them(w, "字引", MINCHO(18), khoa ? Color.white() : C.ai);
    w.addSpacer(4);
    them(w, lo.loi, Font.systemFont(12), khoa ? Color.white() : C.mo, { lines: 4, scale: 0.7 });
    w.url = SERVER + "/";
    return w;
  }
  const d = chuHienTai(lo);
  w.refreshAfterDate = d.het_khung;   // xin iOS làm mới đúng lúc sang khung kế tiếp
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
