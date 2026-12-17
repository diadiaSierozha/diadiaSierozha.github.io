"""Каталог для додатка «Адвентистське відео».

Читає лише ВІДКРИТІ сторінки (без входу в Telegram, без ключів):
  - t.me/s/<канал> — відкриті Telegram-канали зі списку sources.json:
    посилання на YouTube у дописах і власні відео Telegram (лише посилання на допис);
  - пошук YouTube і RSS каналів YouTube (проповідники).
Нічого не завантажує й не перевикладає: у каталозі лише назви, посилання та id відео.

Запуск:  python build_catalog.py <папка-сайту>/adventvideo
Бере <папка>/sources.json, дописує нове в <папка>/catalog.json (старе зберігає, до MAX_ITEMS).
Тільки стандартна бібліотека Python (працює в GitHub Actions).
"""
import html
import json
import re
import sys
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124 Safari/537.36"
MAX_ITEMS = 600
YT_ID = re.compile(r"(?:youtu\.be/|youtube\.com/(?:watch\?(?:[^\"'\s]*&)?v=|live/|shorts/|embed/))([A-Za-z0-9_-]{11})")
errors = []


def get(url, timeout=30):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept-Language": "en;q=0.9,uk;q=0.8"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read().decode("utf-8", "replace")


def strip_tags(s):
    s = re.sub(r"<br\s*/?>", "\n", s)
    s = re.sub(r"<[^>]+>", "", s)
    return html.unescape(s).strip()


def clean_title(text, limit=140):
    lines = [l.strip() for l in text.splitlines() if l.strip() and not YT_ID.search(l) and not l.strip().startswith("http")]
    t = lines[0] if lines else ""
    return (t[: limit - 1] + "…") if len(t) > limit else t


# ---------------- Telegram (відкриті канали) ----------------

def tg_channel(src, since, max_pages=8):
    u, name = src["u"], src.get("name", src["u"])
    items, before = [], None
    for _ in range(max_pages):
        page = get(f"https://t.me/s/{u}" + (f"?before={before}" if before else ""))
        oldest = None
        for block in page.split('class="tgme_widget_message_wrap')[1:]:
            m_post = re.search(r'data-post="([^"]+)"', block)
            m_time = re.search(r'<time[^>]+datetime="([^"]+)"', block)
            if not m_post or not m_time:
                continue
            when = datetime.fromisoformat(m_time.group(1))
            oldest = when if oldest is None or when < oldest else oldest
            if when < since:
                continue
            post = "https://t.me/" + m_post.group(1)
            m_text = re.search(r'class="tgme_widget_message_text[^"]*"[^>]*>(.*?)</div>', block, re.S)
            raw = m_text.group(1) if m_text else ""
            text = strip_tags(raw) if raw else ""
            # Назва з попереднього перегляду посилання (зазвичай це назва відео YouTube).
            m_prev = re.search(r'class="link_preview_title"[^>]*>(.*?)</div>', block, re.S)
            prev_title = strip_tags(m_prev.group(1)) if m_prev else ""
            m_site = re.search(r'class="link_preview_site_name[^"]*"[^>]*>(.*?)</div>', block, re.S)
            prev_site = strip_tags(m_site.group(1)) if m_site else ""
            ids = []
            for vid in YT_ID.findall(html.unescape(block)):
                if vid not in ids:
                    ids.append(vid)
            for i, vid in enumerate(ids):
                items.append({
                    "k": "yt", "id": vid,
                    "t": (prev_title if i == 0 and prev_title else "") or clean_title(text),
                    "desc": text[:600], "src": u, "srcName": name,
                    "date": when.astimezone(timezone.utc).isoformat(timespec="minutes"),
                    "post": post, "ch": prev_site if prev_site.lower() != "youtube" else "",
                })
            has_video = "tgme_widget_message_video_player" in block or "tgme_widget_message_roundvideo" in block
            if has_video and not ids:
                m_thumb = re.search(r"tgme_widget_message_video_thumb[^>]*background-image:url\('([^']+)'", block)
                m_dur = re.search(r'class="message_video_duration[^"]*"[^>]*>([^<]+)<', block)
                items.append({
                    "k": "tg", "id": m_post.group(1).replace("/", "_"),
                    "t": clean_title(text) or f"Відео з каналу «{name}»",
                    "desc": text[:600], "src": u, "srcName": name,
                    "date": when.astimezone(timezone.utc).isoformat(timespec="minutes"),
                    "post": post, "thumb": m_thumb.group(1) if m_thumb else "",
                    "dur": m_dur.group(1).strip() if m_dur else "",
                })
        ids_on_page = [int(x) for x in re.findall(r'data-post="[^"/]+/(\d+)"', page)]
        if not ids_on_page or oldest is None or oldest < since:
            break
        before = min(ids_on_page)
    return items


# ---------------- YouTube ----------------

AGE_RE = re.compile(r"(\d+)\s*(second|minute|hour|day|week|month|year|сек|хв|год|дн|тиж|міс|рок|р\.|mo|y|w|d|h|m|s)", re.I)


def age_hours(txt):
    m = AGE_RE.search(txt or "")
    if not m:
        return None
    n, unit = int(m.group(1)), m.group(2).lower()
    mult = {"second": 0, "minute": 1 / 60, "hour": 1, "day": 24, "week": 168, "month": 720, "year": 8760,
            "сек": 0, "хв": 1 / 60, "год": 1, "дн": 24, "тиж": 168, "міс": 720, "рок": 8760, "р.": 8760,
            "mo": 720, "y": 8760, "w": 168, "d": 24, "h": 1, "m": 1 / 60, "s": 0}
    return n * mult[unit]


def yt_search(src, max_hours):
    q = src["q"]
    url = "https://www.youtube.com/results?hl=en&search_query=" + urllib.parse.quote(q) + "&sp=CAI%253D"
    page = get(url)
    m = re.search(r"var ytInitialData = (\{.*?\});</script>", page, re.S)
    if not m:
        raise RuntimeError("не знайдено ytInitialData")
    data = json.loads(m.group(1))
    out = []
    need = [w.lower() for w in src.get("must", [])]

    def walk(o):
        if isinstance(o, dict):
            if "videoRenderer" in o:
                v = o["videoRenderer"]
                title = "".join(r.get("text", "") for r in v.get("title", {}).get("runs", []))
                ch = "".join(r.get("text", "") for r in v.get("ownerText", {}).get("runs", []))
                pub = v.get("publishedTimeText", {}).get("simpleText", "")
                age = age_hours(pub)
                if age is None or age > max_hours:
                    return
                hay = (title + " " + ch).lower()
                if need and not any(w in hay for w in need):
                    return
                out.append({
                    "k": "yt", "id": v.get("videoId"), "t": title, "ch": ch,
                    "src": "yt:" + src.get("key", q), "srcName": src.get("name", q),
                    "date": (datetime.now(timezone.utc) - timedelta(hours=age)).isoformat(timespec="minutes"),
                    "dur": v.get("lengthText", {}).get("simpleText", ""),
                })
            else:
                for x in o.values():
                    walk(x)
        elif isinstance(o, list):
            for x in o:
                walk(x)

    walk(data)
    return out[:20]


def yt_channel(src):
    """RSS каналу YouTube (15 останніх відео) — надійніше за пошук."""
    xml = get("https://www.youtube.com/feeds/videos.xml?channel_id=" + src["channel_id"])
    out = []
    for e in xml.split("<entry>")[1:]:
        vid = re.search(r"<yt:videoId>([^<]+)<", e)
        title = re.search(r"<title>([^<]*)<", e)
        pub = re.search(r"<published>([^<]+)<", e)
        author = re.search(r"<author>\s*<name>([^<]*)<", e)
        if not vid:
            continue
        out.append({
            "k": "yt", "id": vid.group(1), "t": html.unescape(title.group(1)) if title else "",
            "ch": html.unescape(author.group(1)) if author else "",
            "src": "yt:" + src.get("key", src["channel_id"]), "srcName": src.get("name", ""),
            "date": datetime.fromisoformat(pub.group(1)).astimezone(timezone.utc).isoformat(timespec="minutes") if pub else "",
        })
    return out


def oembed(vid):
    """Назва й автор відео YouTube; None — відео не можна вбудувати (або його немає)."""
    try:
        j = json.loads(get("https://www.youtube.com/oembed?format=json&url=" +
                           urllib.parse.quote(f"https://www.youtube.com/watch?v={vid}"), timeout=15))
        return {"t": j.get("title", ""), "ch": j.get("author_name", "")}
    except Exception:
        return None


# ---------------- Збирання ----------------

def main():
    folder = Path(sys.argv[1] if len(sys.argv) > 1 else ".")
    sources = json.loads((folder / "sources.json").read_text(encoding="utf-8"))
    cat_path = folder / "catalog.json"
    old = json.loads(cat_path.read_text(encoding="utf-8")) if cat_path.exists() else {"items": []}
    known = {(i["k"], i["id"]): i for i in old.get("items", [])}
    days = int(sources.get("days", 30))
    since = datetime.now(timezone.utc) - timedelta(days=days if known else int(sources.get("first_days", 90)))

    new = []
    for s in sources.get("telegram", []):
        if s.get("off"):
            continue
        try:
            new += tg_channel(s, since)
        except Exception as e:
            errors.append(f"telegram {s['u']}: {e}")
    for s in sources.get("youtube", []):
        if s.get("off"):
            continue
        try:
            if s.get("channel_id"):
                try:
                    new += yt_channel(s)
                    continue
                except Exception as e:
                    if not s.get("q"):
                        raise
                    errors.append(f"youtube rss {s['channel_id']}: {e} — беру пошук")
            new += yt_search(s, days * 24)
        except Exception as e:
            errors.append(f"youtube {s.get('q') or s.get('channel_id')}: {e}")

    added = 0
    for it in new:
        key = (it["k"], it["id"])
        if key in known:
            # Уже є: лише доповнюємо відсутні поля (напр. допис Telegram до відео з пошуку).
            for f, v in it.items():
                if v and not known[key].get(f):
                    known[key][f] = v
            continue
        if it["k"] == "yt":
            meta = oembed(it["id"])
            if meta is None:
                continue  # вбудовування заборонене — у додатку не відтвориться
            it["t"] = meta["t"] or it.get("t", "")
            if not it.get("ch"):
                it["ch"] = meta["ch"]
        known[key] = it
        added += 1

    items = sorted(known.values(), key=lambda i: i.get("date", ""), reverse=True)[:MAX_ITEMS]
    srcs = [{"id": s["u"], "name": s.get("name", s["u"])} for s in sources.get("telegram", []) if not s.get("off")]
    srcs += [{"id": "yt:" + s.get("key", s.get("q") or s.get("channel_id")), "name": s.get("name", "")}
             for s in sources.get("youtube", []) if not s.get("off")]
    srcs = [s for s in srcs if any(i["src"] == s["id"] for i in items)]
    out = {"updated": datetime.now(timezone.utc).isoformat(timespec="minutes"), "sources": srcs, "items": items}
    if added or not cat_path.exists() or [s["id"] for s in srcs] != [s["id"] for s in old.get("sources", [])]:
        cat_path.write_text(json.dumps(out, ensure_ascii=False, indent=0), encoding="utf-8")
    print(f"додано {added}, усього {len(items)}, помилок {len(errors)}")
    for e in errors:
        print("  !", e)


if __name__ == "__main__":
    main()
