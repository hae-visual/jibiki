# 字引 Jibiki

A local app for looking up kanji by handwriting, viewing cards in the style of Kanji Look and Learn, taking the Minna N5/N4 tests and studying Anki cards. The interface is in Vietnamese, so the button and tab names below are given as they appear in the app.

## Opening the app

1. Open Anki (with the AnkiConnect add-on installed, code `2055492159`).
2. Double-click `start.bat`. Your browser opens `http://localhost:8780`. If the server is already running, this only opens the browser and does not start a second copy.
   To run the server in the background at startup, create a shortcut in the `shell:startup` folder that points to `pyw -3 server.py --no-browser`, with `kanji-app` as the working folder.

Lookup and the Minna tests work while Anki is closed. Studying cards, the review schedule and editing mnemonics need Anki to be open.

## Using it on an iPhone (or any phone)

The phone opens the app from your computer over [Tailscale](https://tailscale.com), a free private network between your own devices. It works at home or away, on Wi-Fi or mobile data. Nobody outside your Tailscale account can reach it, and the server refuses connections from the local Wi-Fi network.

1. Install Tailscale on the computer and on the iPhone (App Store), and sign in to the same account on both.
2. Restart the server (`start.bat`, or the startup shortcut). The console shows the address for the phone, such as `http://100.x.y.z:8780/`. The Tailscale app also shows the computer's address, or you can use its MagicDNS name (`http://<computer-name>:8780/`).
3. The first time, Windows asks whether Python may accept connections: allow it on **private networks**. Tailscale marks its own network as private.
4. On the iPhone, open that address in Safari, then tap Share → **Add to Home Screen**. The app then opens full screen, with its own icon.

Everything works the same as on the computer: handwriting lookup with your finger, the Minna tests (part 3 can take the photo straight from the camera), notes, text scan (press and hold to select) and studying with Anki. The app sends Anki commands through the server's `/api/anki`, so Anki on the computer does the studying. The computer has to be on, with the server running, and Anki open for studying.

Run `server.py --local-only` to accept connections from this computer only.

### Kanji widget

iPhone widgets only come from App Store apps, so the widget runs in [Scriptable](https://scriptable.app) (free). It shows one Kanji Look and Learn character that is due for review or coming up next among your new cards, with its Sino-Vietnamese reading, meaning, readings and mnemonic. Tapping it opens that character's card in Jibiki. Each character stays for one hour (24 a day; `DOI_PHUT` in the script changes it). The slot is set by the clock rather than by each refresh, so iOS can refresh as often as it likes without skipping or repeating a character.

1. On the iPhone, open `http://<computer>:8780/widget.html` and tap "Sao chép code". The server fills in the address the phone used, in the code from [`tools/widget-kanji.js`](tools/widget-kanji.js).
2. In Scriptable, tap ＋, paste, and name the script `Jibiki`.
3. Add a Scriptable widget (small, medium, large or lock screen) and choose the `Jibiki` script in its settings.

The widget downloads a batch of 72 characters from `/api/widget?lo=72` (`widget.py`) at most once an hour and saves it on the iPhone. A batch alternates due or learning characters with the next 120 new ones in book order, and its order stays the same all day. 72 one-hour slots last three days, so the widget keeps changing characters while the computer is off, with a note ("·cũ" on the lock screen) that it is using the saved batch. The server reads the lists from Anki at most every 20 minutes and keeps a copy in `_build/widget.json`, so it still answers while Anki is closed.

## Grammar tests: grading handwritten answers

The translation part of each Minna grammar test is written on paper, photographed and uploaded. The server sends the photos and the questions to Claude (`cham_ngu_phap.py`, model Claude Opus 5.5), which reads each numbered answer, marks it right, nearly right or wrong, explains the mistake in Vietnamese and gives a corrected sentence. This needs:

1. The Python SDK: `py -m pip install anthropic`.
2. Your own API key from console.anthropic.com in the `ANTHROPIC_API_KEY` environment variable (for example `setx ANTHROPIC_API_KEY "sk-ant-..."`), then restart the server. Each grading is billed to your Anthropic account, roughly US$0.10 per test.

Without a key, part 1 (putting sentences in order) still works and part 2 shows how to set the key up.

## Text scan and notes

- **Text scan** (button in the top bar, "Quét chữ"): select Japanese text anywhere (lookup cards, Minna test pages, Anki cards) to see the meaning and Sino-Vietnamese reading of each kanji, the meaning of the word (if it is in Minna/KLL), and katakana converted to hiragana. Selecting a whole sentence (5 characters or more) adds a machine translation from Google Translate through the server's `/api/dich`. Each kanji has a link that opens its card in a new tab. Characters outside the card set use `app/data/tu-dien.js` (built by `tools/build_tudien.py` from KANJIDIC2 and Unihan).
- **Notes** ("Ghi chú" tab): one page per day, saved automatically to `notes/YYYY-MM-DD.md` on your computer (not published to the repo). The sidebar lists every day that has a note, so empty days don't appear. There is a search box, and a "＋ Ghi chú hôm nay" button in the text scan popup. Typing `+ ` or `- ` at the start of a line turns the sign into a `•` bullet (Ctrl+Z brings the sign back). If the server is down, what you type is kept in the browser and saved once the server is back.

## Study log on GitHub

Each finished task adds one contribution to your GitHub graph:

- **Anki:** finishing a whole deck in "Học với Anki" (no new, learning or due cards left, after grading at least one card). Counts once per deck per day.
- **Minna N4/N5:** submitting a test ("Nộp bài" on a `#de-…` page). Practice pages don't count.

The server appends a line such as `- 20:15 Nộp đề Minna N4 bài 26: 38/42` to `YYYY-MM.md` in a private log repo, commits it and pushes in the background. If you're offline, the commit stays on your computer and goes up with the next push. Setup:

```
gh repo create jibiki-log --private
git clone https://github.com/<you>/jibiki-log.git kanji-app/nhat-ky
```

`kanji-app/nhat-ky/` is ignored by this repo; set `JIBIKI_LOG` to use another folder. Commits use your global git name and email, which must be linked to your GitHub account. Contributions from a private repo only show to other people if "Include private contributions on my profile" is on in your GitHub profile settings.

## Reverse study ("Học với Anki")

The **Học ngược** button on the review bar:
- Kanji cards (the Kanji / 漢字 / character field is a single kanji): shows the Sino-Vietnamese reading and meaning (with a button for a mnemonic hint) and a writing board. After writing, press "Kiểm tra" (Enter). The app reads your handwriting with Google's recognition, compares it with the correct character, then shows the back of the card for grading.
- Other cards: shows the back of the card with any text from the front (including in example sentences) hidden as ＿＿. Once you remember it, flip the card to check.

Grades still go to the Anki card under review.

## Syncing with Anki

Anki is the only place data is kept. The app has no card database of its own:

- The deck list and the new, learning and due counts come straight from Anki.
- While you study, the app drives Anki's own reviewer (`guiDeckReview`, `guiCurrentCard`, `guiShowAnswer`, `guiAnswerCard`): Anki picks the card, and the app displays it and sends the button you press. Card order, daily limits, learning steps, FSRS, the interval on each button and answer time are all calculated by Anki, exactly as if you studied in Anki. The Anki window switches to the review screen while you study. Press "Dừng" to return Anki to the deck list.
- Cards can't be graded out of order: since Anki 23.10 (the v3 scheduler) only the card at the top of the queue can be graded, so the button on a kanji card opens the KLL lesson containing that character.
- Editing "Cách nhớ" (mnemonic) on a kanji card writes directly to the Anki note. Edits made in Anki appear the next time you open the card in the app.
- The "Đồng bộ AnkiWeb" button runs Anki's sync so your changes reach your phone.

The app reaches AnkiConnect through the server (`/api/anki`), which forwards each command to `127.0.0.1:8765`. AnkiConnect itself stays reachable only from this computer.

## Updating the lookup data

Kanji card content (meanings, Sino-Vietnamese readings, examples, compounds, sentences) is extracted from your Anki collection into `app/data/app-data.js`. After adding or editing many notes in Anki, run this again:

```
py tools/build_data.py "<path to a copy of collection.anki2>" _dl/kanjivg/kanjivg.xml.gz _dl/kanjicanvas/kanjicanvas-master/docs/resources/javascript/ref-patterns.js
```

## Component pictures and additional kanji

- `tools/cat_tranh_sach.py` crops the illustrations of 512 characters from your own PDF of Kanji Look and Learn (`kll_book_<code>.png` in `_build/sach`, not published to the repo). Numbers follow the number strip printed at the top of each page, and `_xem.html` is for checking the result. Then run `py tools/anki_update.py media_sach fill`.
- `tools/doc_n3n2.py` reads the PDF "Kanji Look and Learn N3 N2 (tiếng Việt)" (322 characters: Sino-Vietnamese readings, meanings, mnemonic sentences, readings, compounds, pictures) into `_build/n3n2` (not published to the repo). Then run `py tools/make_images.py <new characters> _build/media_n3` and `py tools/anki_update.py media_n3 media_n3_hinh n3n2 fill`. New characters go into the deck `Kanji Look and Learn::4. N3–N2 (sách tiếng Việt)` (numbered `N3·1`…), and additional Minna characters that overlap receive the book's mnemonic sentence and picture.
- `tools/make_tranh.py` draws book-style pictures: an OpenMoji line drawing → the kanji (`kll_pic_<code>.svg`). The picture for each character is chosen in `tools/tranh.txt` (`character|emoji…`).
- `tools/make_images.py` draws two SVG images per character from KanjiVG: the component breakdown (`kll_comp_<code>.svg`, for example 彳 + 夋 → 後) and the stroke order strip (`kll_stroke_<code>.svg`).
- `tools/anki_update.py` adds the images to Anki: it adds the "Hình" and "Nét viết" fields, uploads images to the media folder, changes the back of the card to a book-like layout, and adds 392 kanji found in the Minna vocabulary but not in Kanji Look and Learn (deck `Kanji Look and Learn::3. Bổ sung từ Minna`, numbered `+1`, `+2`…).
- `tools/toeic_bang_viet.py` adds a handwriting board to the back of every card of the "TOEIC EZ Vocab" note type: a strip with the word and its meaning, a lined board for writing (pen pressure, undo, clear) and nothing else changed. The original template is saved to `_build/toeic-template-backup.json` first; run it again to update the board, or with `--remove` to take it out.
- `tools/tu_ghep_han_viet.py` redesigns the back of the compound-word card ("Từ → Đọc/Nghĩa"): reading and audio on one line, the Sino-Vietnamese reading of each kanji (今 KIM · 月 NGUYỆT, taken from your kanji notes) instead of the "Kanji:" line, then the meaning and the example. No field is added, so AnkiWeb doesn't ask for a full sync; `--remove` restores the original from `_build/tu-ghep-template-backup.json`.
- Meanings, Sino-Vietnamese readings and mnemonics for the additional characters are in `tools/extra_vi_*.txt` (`character|SINO-VIETNAMESE|meaning|mnemonic`), written in the Look and Learn style from the components and not copied from the book.

## Sources and licenses

- Handwriting recognition: Google Input Tools (through the server's `/api/viet`; stroke order and stroke count don't matter, and connected strokes are still read), with [KanjiCanvas](https://github.com/asdfjkl/kanjicanvas) — MIT (`app/lib/kanjicanvas/LICENSE.txt`) as the offline fallback.
- Mnemonic pictures: [OpenMoji](https://openmoji.org) — CC BY-SA 4.0.
- Stroke order and component pictures: [KanjiVG](http://kanjivg.tagaini.net) — Ulrich Apel, CC BY-SA 3.0.
- On/kun readings and stroke counts for additional characters: [KANJIDIC2](https://www.edrdg.org/wiki/index.php/KANJIDIC_Project) — EDRDG, CC BY-SA 4.0.
- Kanji content, compounds, example sentences and vocabulary: your own Anki decks.
