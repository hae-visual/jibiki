"""Dữ liệu cho widget iPhone (Scriptable, xem tools/widget-kanji.js): chữ kanji Kanji Look and Learn đang cần ôn
(đến hạn hoặc đang học) hoặc sắp học tới (thẻ mới kế tiếp).

- lo(): một loạt chữ (widget lấy 72) (cần ôn và sắp học xen kẽ) để widget lưu trên iPhone và tự đổi chữ mỗi tiếng, đủ ba ngày
  kể cả khi máy tính tắt. Thứ tự cố định trong ngày để hai lần tải cùng ngày không đảo chữ đang hiện.
- mot_chu(): một chữ ngẫu nhiên (bản widget cũ).

Danh sách chữ lấy từ Anki qua AnkiConnect, làm mới tối đa mỗi 20 phút (đọc ~900 thẻ mất vài giây), và lưu một bản
vào _build/widget.json để Anki đóng thì widget vẫn có chữ (đánh dấu là dữ liệu cũ)."""
import html, json, os, random, re, threading, time, urllib.request

ANKI = "http://127.0.0.1:8765"
MODEL = "Kanji Look and Learn - Kanji (VN)"
SAP_HOC = 120         # số chữ mới kế tiếp (theo thứ tự sách) được đưa vào widget
LAM_MOI = 20 * 60     # giây
HERE = os.path.dirname(os.path.abspath(__file__))
CACHE = os.path.join(HERE, "_build", "widget.json")
_lock = threading.Lock()
_data = {"luc": 0, "on": [], "moi": [], "so_on": 0, "so_moi": 0}


def _ak(action, **params):
    req = urllib.request.Request(ANKI, json.dumps({"action": action, "version": 6, "params": params}).encode("utf-8"),
                                 {"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=30) as r:
        j = json.loads(r.read().decode("utf-8"))
    if j.get("error"):
        raise RuntimeError(j["error"])
    return j["result"]


def _text(s):
    t = re.sub(r"<br\s*/?>", " ", s or "", flags=re.I)
    t = html.unescape(re.sub(r"<[^>]+>", "", t))
    return re.sub(r"\s+", " ", t).strip()  # \s gồm cả khoảng trắng không ngắt (&nbsp;)


def _chu(card):
    f = {k: _text(v["value"]) for k, v in card["fields"].items()}
    bai = card["deckName"].split("::")
    return {"kanji": f.get("Kanji", ""), "hv": f.get("Hán Việt", ""), "nghia": f.get("Nghĩa", ""),
            "on": f.get("Onyomi", ""), "kun": f.get("Kunyomi", ""), "nho": f.get("Cách nhớ", ""),
            "so_net": f.get("Số nét", ""), "bai": bai[-1]}  # "Bài 25", hoặc "Phần 01" với chữ N3–N2


def _lay_tu_anki():
    base = f'"note:{MODEL}" -is:suspended'
    on = _ak("cardsInfo", cards=_ak("findCards", query=base + " (is:due OR is:learn)"))
    moi = _ak("cardsInfo", cards=_ak("findCards", query=base + " is:new"))
    so = lambda c: int(re.sub(r"\D", "", c["fields"].get("Số", {}).get("value", "")) or 0)
    moi.sort(key=lambda c: (c["deckName"], so(c)))      # thứ tự bài trong sách: chữ sắp học tới đứng đầu

    def gom(cards, n=None):
        out, seen = [], set()
        for c in cards:
            x = _chu(c)
            if len(x["kanji"]) == 1 and x["kanji"] not in seen:
                seen.add(x["kanji"])
                out.append(x)
            if n and len(out) >= n:
                break
        return out
    ds_on = gom(on)
    return {"luc": time.time(), "on": ds_on, "moi": gom(moi, SAP_HOC), "so_on": len(ds_on),
            "so_moi": len({c["fields"]["Kanji"]["value"] for c in moi})}


def _doc_cache():
    try:
        with open(CACHE, encoding="utf-8") as fh:
            return json.load(fh)
    except (OSError, ValueError):
        return None


def _danh_sach():
    """(dữ liệu, cu): danh sách chữ, làm mới từ Anki nếu đã quá LAM_MOI; cu=True khi Anki không trả lời."""
    global _data
    cu = False
    with _lock:
        if time.time() - _data["luc"] > LAM_MOI:
            try:
                _data = _lay_tu_anki()
                os.makedirs(os.path.dirname(CACHE), exist_ok=True)
                with open(CACHE, "w", encoding="utf-8") as fh:
                    json.dump(_data, fh, ensure_ascii=False)
            except Exception:  # Anki đóng: dùng bản đã lưu
                cu = True
                if not _data["on"] and not _data["moi"]:
                    _data = _doc_cache() or _data
        return _data, cu


def _them_thong_tin(d, cu):
    return {"so_on": d["so_on"], "so_moi": d["so_moi"], "cu": cu,
            "cap_nhat": time.strftime("%H:%M %d/%m", time.localtime(d["luc"]))}


def lo(n=150):
    """Một loạt tối đa n chữ: cần ôn và sắp học xen kẽ (nhóm nào hết thì lấy tiếp nhóm kia), mỗi chữ có "loai"."""
    d, cu = _danh_sach()
    rng = random.Random(time.strftime("%Y-%m-%d"))  # cùng ngày, cùng danh sách thì cùng thứ tự
    on = [{**x, "loai": "on"} for x in d["on"]]
    moi = [{**x, "loai": "moi"} for x in d["moi"]]
    rng.shuffle(on)
    rng.shuffle(moi)
    chu = []
    while len(chu) < n and (on or moi):
        for nhom in (on, moi):
            if nhom and len(chu) < n:
                chu.append(nhom.pop())
    if not chu:
        return {"loi": "Chưa có chữ nào: mở Anki trên máy tính rồi thử lại."}
    return {"chu": chu, **_them_thong_tin(d, cu)}


def mot_chu():
    """Một chữ ngẫu nhiên, loại "on" (cần ôn) hoặc "moi" (sắp học); dùng cho bản widget cũ."""
    d, cu = _danh_sach()
    # Nửa số lần lấy chữ cần ôn, nửa còn lại lấy chữ sắp học; nhóm nào trống thì lấy nhóm kia.
    loai = random.choice(["on", "moi"])
    if not d[loai]:
        loai = "moi" if loai == "on" else "on"
    if not d[loai]:
        return {"loi": "Chưa có chữ nào: mở Anki trên máy tính rồi thử lại."}
    return {**random.choice(d[loai]), "loai": loai, **_them_thong_tin(d, cu)}
