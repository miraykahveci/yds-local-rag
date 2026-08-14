import glob
import html
import json
import os
import random
import re
import sqlite3
import subprocess
from datetime import date, timedelta

import openai
import streamlit as st
from sentence_transformers import SentenceTransformer, util

# --- Ayarlar ---------------------------------------------------------------
DB = "yds.db"
NOTES_DIR = "notlar"
BASE_URL_FALLBACK = "http://127.0.0.1:49654/v1"   
MODEL_KEY = "qwen3-4b"
EMB_MODEL = "paraphrase-multilingual-MiniLM-L12-v2"
MIN_SCORE = 0.30
HISTORY_TURNS = 2
LETTERS = "ABCDE"

SYSTEM = (
    "Sen bir YDS İngilizce çalışma asistanısın. "
    "SADECE sana verilen BAĞLAM'ı kullanarak cevap ver. "
    "Bağlamda açıkça yazmayan hiçbir kural, fark veya yorum ekleme. "
    "Bağlamda yoksa 'Bu bilgi notlarımda yok.' de. "
    "Cevabını Türkçe ver, kısa ve net tut."
)

st.set_page_config(page_title="YDS Asistanı", page_icon="◆", layout="centered")

# --- Görünüm ---------------------------------------------------------------
st.markdown(
    """
    <style>
      :root {
        --navy:#0E2E52; --navy-2:#17456F; --azure:#2B7FD4; --azure-lt:#5FA8E8;
        --blush:#E8739A; --blush-lt:#F7A8C0;
        --ink:#102E4E; --ink-dim:#5B7B9C;
        --glass:rgba(255,255,255,.60); --glass-2:rgba(255,255,255,.36);
        --glass-edge:rgba(255,255,255,.75);
        --mono:ui-monospace,"SF Mono",Menlo,monospace;
      }

      .stApp {
        background:
          radial-gradient(680px 480px at 84% 2%,  rgba(95,168,232,.50) 0%, transparent 62%),
          radial-gradient(520px 460px at 12% 18%, rgba(232,115,154,.22) 0%, transparent 64%),
          radial-gradient(760px 560px at 46% 98%, rgba(14,46,82,.30)  0%, transparent 66%),
          linear-gradient(168deg, #F2F8FE 0%, #DCEAF9 46%, #C8DDF3 100%);
        background-attachment: fixed;
      }
      .block-container { padding-top:2.6rem; padding-bottom:7rem; max-width:860px; }

      .mast { margin-bottom:1.6rem; }
      .mast-eyebrow {
        display:inline-block; font-family:var(--mono); font-size:10.5px;
        letter-spacing:.3em; text-transform:uppercase; color:var(--navy-2);
        background:var(--glass-2); border:1px solid var(--glass-edge);
        border-radius:100px; padding:.42rem .95rem;
        backdrop-filter:blur(14px); -webkit-backdrop-filter:blur(14px);
      }
      .mast-title {
        font-size:40px; font-weight:680; letter-spacing:-.028em; line-height:1.08;
        margin:.8rem 0 .4rem;
        background:linear-gradient(150deg,#123C6B 0%,#1E5E9E 52%,#3E8FD6 100%);
        -webkit-background-clip:text; -webkit-text-fill-color:transparent;
      }
      .mast-sub { color:var(--ink-dim); font-size:14.5px; }

      @keyframes pulse { 0%,100% { opacity:1; } 50% { opacity:.3; } }
      .status {
        display:flex; align-items:center; gap:.5rem; margin-top:.9rem;
        font-family:var(--mono); font-size:10.5px; letter-spacing:.05em; color:var(--ink-dim);
      }
      .status .dot {
        width:7px; height:7px; border-radius:50%; background:#34C759;
        box-shadow:0 0 8px rgba(52,199,89,.85); animation:pulse 2.4s ease-in-out infinite;
      }

      [data-testid="stChatMessage"] {
        background:var(--glass); border:1px solid var(--glass-edge);
        border-radius:18px; padding:1.05rem 1.25rem; margin-bottom:.9rem;
        backdrop-filter:blur(24px) saturate(170%);
        -webkit-backdrop-filter:blur(24px) saturate(170%);
        box-shadow:0 1px 0 rgba(255,255,255,.9) inset,
                   0 22px 48px -30px rgba(12,44,80,.55);
      }
      [data-testid="stChatMessage"] p { color:var(--ink); line-height:1.75; }
      [data-testid="stChatMessage"] strong { color:var(--navy); font-weight:640; }
      [data-testid="stChatMessage"] blockquote {
        border-left:3px solid var(--azure); padding-left:.9rem;
        color:var(--ink-dim); font-size:14px;
      }

      [data-testid="stChatInput"] {
        background:var(--glass); border:1px solid var(--glass-edge); border-radius:16px;
        backdrop-filter:blur(22px) saturate(160%);
        -webkit-backdrop-filter:blur(22px) saturate(160%);
        box-shadow:0 1px 0 rgba(255,255,255,.85) inset,
                   0 14px 34px -20px rgba(12,44,80,.6);
      }
      [data-testid="stChatInput"] textarea { color:var(--ink) !important; font-size:15px; }

      /* Butonlar her zaman kolon genişliğinde */
      [data-testid="stElementContainer"]:has(.stButton),
      .stButton, [data-testid="stButton"] { width:100% !important; display:block !important; }

      [data-testid="column"] { width:100% !important; }

      .stButton button, [data-testid="stButton"] button {
        width:100% !important;
        background:linear-gradient(160deg,#3B8FDC 0%,var(--azure) 48%,#1C63AC 100%);
        border:1px solid rgba(255,255,255,.42); border-radius:11px;
        color:#fff; font-weight:600; font-size:13.5px; padding:.5rem 1.1rem;
        box-shadow:0 1px 0 rgba(255,255,255,.45) inset, 0 10px 22px -14px rgba(20,70,124,.85);
        transition:transform .16s ease;
      }
      .stButton button:hover { transform:translateY(-1px); }

      /* Değerlendirme butonları renkle ayrışsın */
      .st-key-rate_again button {
        background:linear-gradient(160deg,var(--blush-lt),var(--blush));
        box-shadow:0 1px 0 rgba(255,255,255,.4) inset, 0 10px 22px -14px rgba(200,70,110,.8);
      }
      .st-key-rate_hard button {
        background:linear-gradient(160deg,#F0B45E,#D9880F);
        box-shadow:0 1px 0 rgba(255,255,255,.4) inset, 0 10px 22px -14px rgba(170,110,20,.8);
      }
      .st-key-rate_easy button {
        background:linear-gradient(160deg,#5FC98C,#2A8F5B);
        box-shadow:0 1px 0 rgba(255,255,255,.4) inset, 0 10px 22px -14px rgba(30,110,70,.8);
      }

      /* Sil / Kapat: sessiz ikincil butonlar */
      .st-key-card_del button, .st-key-card_close button, .st-key-deck_done button {
        background:rgba(255,255,255,.55); color:var(--navy-2); font-weight:560;
        border:1px solid var(--glass-edge); box-shadow:none;
      }
      .st-key-card_del button:hover, .st-key-card_close button:hover,
      .st-key-deck_done button:hover { background:rgba(255,255,255,.85); }

      .signal { margin-top:1.1rem; padding-top:.95rem; border-top:1px solid rgba(14,46,82,.10); }
      .signal-row {
        display:flex; align-items:center; gap:.8rem;
        font-family:var(--mono); font-size:11px; color:var(--ink-dim); margin-bottom:.5rem;
      }
      .signal-src { color:var(--navy-2); min-width:118px; }
      .signal-track {
        flex:1; display:block; height:6px; border-radius:4px;
        background:rgba(14,46,82,.10); overflow:hidden;
        box-shadow:0 1px 2px rgba(14,46,82,.14) inset;
      }
      .signal-fill {
        display:block; height:100%; border-radius:4px;
        background:linear-gradient(90deg,#1C63AC 0%,var(--azure) 55%,var(--azure-lt) 100%);
        box-shadow:0 0 10px rgba(43,127,212,.45);
      }
      .signal-num { min-width:44px; text-align:right; color:var(--navy); font-weight:600; }
      .signal-note { font-family:var(--mono); font-size:10px; color:var(--ink-dim); opacity:.8; }

      .quiz-tag {
        display:inline-block; font-family:var(--mono); font-size:10px; font-weight:700;
        letter-spacing:.22em; text-transform:uppercase;
        color:#fff; background:linear-gradient(150deg,var(--blush-lt),var(--blush));
        border-radius:100px; padding:.3rem .8rem; margin-bottom:.65rem;
        box-shadow:0 8px 18px -10px rgba(232,115,154,.9);
      }

      [data-testid="stSidebar"] {
        background:rgba(255,255,255,.52);
        backdrop-filter:blur(26px) saturate(170%);
        -webkit-backdrop-filter:blur(26px) saturate(170%);
        border-right:1px solid var(--glass-edge);
      }
      [data-testid="stSidebar"] h3 {
        font-family:var(--mono); font-size:10.5px !important; letter-spacing:.22em;
        text-transform:uppercase; color:var(--navy-2) !important; font-weight:700 !important;
        margin-top:1.3rem !important;
      }
      .card-item {
        background:rgba(255,255,255,.6); border:1px solid var(--glass-edge);
        border-radius:11px; padding:.6rem .75rem; margin-bottom:.5rem;
        font-size:12.5px; color:var(--ink); line-height:1.5;
      }
      .card-item b { color:var(--azure); }

      .score { display:flex; gap:.4rem; margin:.5rem 0 .7rem; font-family:var(--mono); font-size:11px; }
      .score span {
        border-radius:100px; padding:.28rem .6rem;
        border:1px solid var(--glass-edge); background:rgba(255,255,255,.6);
      }
      .score-ok { color:#1B7F4B; } .score-no { color:var(--blush); }
      .score-pct { color:var(--navy); font-weight:700; }

      .deck { position:relative; margin:.5rem 0 1.2rem; }
      .deck-back {
        position:absolute; left:0; right:0; height:100%;
        background:rgba(255,255,255,.42); border:1px solid var(--glass-edge);
        border-radius:20px;
      }
      .deck-back.b1 { transform:translateY(9px) scale(.975); }
      .deck-back.b2 { transform:translateY(18px) scale(.95); opacity:.7; }

      .flip-toggle { display:none; }
      .flip-card { display:block; perspective:1400px; cursor:pointer; }
      .flip-inner {
        position:relative; min-height:230px;
        transform-style:preserve-3d; transition:transform .65s cubic-bezier(.2,.7,.3,1);
      }
      .flip-toggle:checked + .flip-card .flip-inner { transform:rotateY(180deg); }
      .face {
        position:absolute; inset:0; backface-visibility:hidden; -webkit-backface-visibility:hidden;
        display:flex; flex-direction:column; gap:.7rem;
        padding:1.5rem 1.6rem; border-radius:20px; overflow:auto;
        background:var(--glass); border:1px solid var(--glass-edge);
        backdrop-filter:blur(26px) saturate(170%); -webkit-backdrop-filter:blur(26px) saturate(170%);
        box-shadow:0 1px 0 rgba(255,255,255,.9) inset, 0 26px 56px -30px rgba(12,44,80,.6);
      }
      .face.back { transform:rotateY(180deg); }
      .face-tag {
        align-self:flex-start; font-family:var(--mono); font-size:9.5px; font-weight:700;
        letter-spacing:.24em; text-transform:uppercase; color:#fff;
        border-radius:100px; padding:.28rem .75rem;
        background:linear-gradient(150deg,var(--azure-lt),var(--azure));
      }
      .face.back .face-tag { background:linear-gradient(150deg,var(--blush-lt),var(--blush)); }
      .face-text { color:var(--ink); font-size:15.5px; line-height:1.72; }
      .face-text strong { color:var(--navy); font-weight:650; }
      .face-hint {
        margin-top:auto; font-family:var(--mono); font-size:10px;
        color:var(--ink-dim); opacity:.75;
      }
      .deck-count {
        font-family:var(--mono); font-size:11px; color:var(--ink-dim);
        text-align:center; margin-bottom:.6rem;
      }

      @keyframes rise { from { opacity:0; transform:translateY(10px); } to { opacity:1; transform:none; } }
      [data-testid="stChatMessage"], .deck { animation:rise .4s cubic-bezier(.2,.7,.3,1) both; }

      footer, #MainMenu { visibility:hidden; }
    </style>
    """,
    unsafe_allow_html=True,
)


# --- Kaynaklar -------------------------------------------------------------
@st.cache_resource(show_spinner="Foundry Local sunucusuna bağlanılıyor…")
def discover_base_url():
    """Sunucuyu başlatır (zaten açıksa dokunmaz) ve çıktısından portu okur."""
    try:
        out = subprocess.run(
            ["foundry", "server", "start"], capture_output=True, text=True, timeout=120
        )
        m = re.search(r"http://127\.0\.0\.1:(\d+)", out.stdout + out.stderr)
        if m:
            return f"http://127.0.0.1:{m.group(1)}/v1"
    except Exception:
        pass
    return BASE_URL_FALLBACK


@st.cache_resource(show_spinner="Embedding modeli yükleniyor…")
def load_embedder():
    return SentenceTransformer(EMB_MODEL)


@st.cache_resource
def load_client():
    return openai.OpenAI(base_url=discover_base_url(), api_key="not-needed")


@st.cache_data
def load_chunks():
    conn = sqlite3.connect(DB)
    conn.execute(
        "CREATE TABLE IF NOT EXISTS chunks (id INTEGER PRIMARY KEY AUTOINCREMENT, "
        "source TEXT, text TEXT, embedding TEXT)"
    )
    rows = conn.execute("SELECT source, text, embedding FROM chunks").fetchall()
    conn.close()
    return [(s, t, json.loads(e)) for s, t, e in rows]


def init_cards_table():
    """Kart tablosunu kurar; eski tabloya aralıklı tekrar sütunlarını ekler."""
    conn = sqlite3.connect(DB)
    conn.execute(
        "CREATE TABLE IF NOT EXISTS cards ("
        "id INTEGER PRIMARY KEY AUTOINCREMENT, question TEXT, answer TEXT)"
    )
    cols = {r[1] for r in conn.execute("PRAGMA table_info(cards)")}
    for name, decl in [("ease", "REAL DEFAULT 2.5"), ("ivl", "INTEGER DEFAULT 0"),
                       ("reps", "INTEGER DEFAULT 0"), ("due", "TEXT")]:
        if name not in cols:
            conn.execute(f"ALTER TABLE cards ADD COLUMN {name} {decl}")
    conn.execute("UPDATE cards SET due = ? WHERE due IS NULL", (date.today().isoformat(),))
    conn.commit()
    conn.close()


# --- Not okuma ve indeksleme ----------------------------------------------
def read_file(path):
    """Markdown, txt ve PDF dosyalarından düz metin çıkarır."""
    if path.lower().endswith(".pdf"):
        from pypdf import PdfReader
        return "\n\n".join((p.extract_text() or "") for p in PdfReader(path).pages)
    with open(path, encoding="utf-8", errors="ignore") as f:
        return f.read()


def split_chunks(text):
    """Metni yapısına göre anlamlı parçalara böler."""
    text = re.sub(r"[ \t]+", " ", text)
    if re.search(r"^##\s", text, flags=re.M):                    
        parts = re.split(r"\n(?=##\s)", text)
    elif re.search(r"^\s*\d+\.\s+\w", text, flags=re.M):         
        parts = re.split(r"\n(?=\s*\d+\.\s+\w)", text)
    elif re.search(r"\n\s*\n", text):                           
        parts = re.split(r"\n\s*\n", text)
    else:                                                        
        lines = [l.strip() for l in text.splitlines() if l.strip()]
        parts = ["\n".join(lines[i:i + 4]) for i in range(0, len(lines), 4)]
    return [p.strip() for p in parts if len(p.strip()) > 30]


def rebuild_index():
    """notlar/ klasöründeki tüm dosyaları parçalayıp embedding'leriyle DB'ye yazar."""
    embedder = load_embedder()
    conn = sqlite3.connect(DB)
    conn.execute("DROP TABLE IF EXISTS chunks")
    conn.execute(
        "CREATE TABLE chunks (id INTEGER PRIMARY KEY AUTOINCREMENT, "
        "source TEXT, text TEXT, embedding TEXT)"
    )
    total = 0
    for path in sorted(glob.glob(os.path.join(NOTES_DIR, "*"))):
        if not path.lower().endswith((".md", ".txt", ".pdf")):
            continue
        for chunk in split_chunks(read_file(path)):
            vec = embedder.encode(chunk).tolist()
            conn.execute(
                "INSERT INTO chunks (source, text, embedding) VALUES (?, ?, ?)",
                (os.path.basename(path), chunk, json.dumps(vec)),
            )
            total += 1
    conn.commit()
    conn.close()
    load_chunks.clear()
    return total


# --- Arama ve üretim -------------------------------------------------------
def keyword_bonus(query, text):
    words = [w for w in re.findall(r"[a-zA-ZçğıöşüÇĞİÖŞÜ]+", query.lower()) if len(w) > 3]
    if not words:
        return 0.0
    hits = sum(1 for w in words if w in text.lower())
    return 0.20 * (hits / len(words))


def get_top_chunks(query, k=3):
    """Hibrit arama: anlam benzerliği (embedding) + kelime eşleşmesi."""
    embedder = load_embedder()
    q_vec = embedder.encode(query)
    scored = [
        (util.cos_sim(q_vec, vec)[0][0].item() + keyword_bonus(query, text), source, text)
        for source, text, vec in load_chunks()
    ]
    scored.sort(reverse=True)
    return scored[:k]


def ask_model(messages, max_tokens=800):
    client = load_client()
    model = next((m.id for m in client.models.list().data if MODEL_KEY in m.id.lower()), None)
    if model is None:
        st.error(
            f"'{MODEL_KEY}' modeli yüklü değil. Terminalde çalıştır:\n\n"
            f"`foundry model load {MODEL_KEY}-generic-cpu`"
        )
        st.stop()

    # Qwen3'ün "düşünme" modunu kapat: çok daha hızlı, <think> bloğu üretmez
    messages = [dict(m) for m in messages]
    messages[-1]["content"] += " /no_think"

    resp = client.chat.completions.create(
        model=model, messages=messages, temperature=0, max_tokens=max_tokens
    )
    text = resp.choices[0].message.content or ""
    text = re.sub(r"<think>.*?</think>", "", text, flags=re.DOTALL)
    text = re.sub(r"<think>.*", "", text, flags=re.DOTALL)
    return text.replace("</think>", "").strip()


def recent_history():
    return [
        {"role": m["role"], "content": m["content"]}
        for m in st.session_state.messages[-HISTORY_TURNS * 2:]
    ]


def answer_question(query):
    top = get_top_chunks(query)
    if not top or top[0][0] < MIN_SCORE:
        return "Bu bilgi notlarımda yok.", top
    kept = [t for t in top if t[0] >= MIN_SCORE]
    context = "\n\n".join(text for _, _, text in kept)
    messages = (
        [{"role": "system", "content": SYSTEM}]
        + recent_history()
        + [{"role": "user", "content": f"BAĞLAM:\n{context}\n\nSORU: {query}"}]
    )
    return ask_model(messages), kept


# --- Test modu (model kullanmaz: doğru cevap kesin bilinir) ----------------
def heading_terms(text):
    """Bir parçanın başlığındaki terimleri döndürür."""
    m = (re.search(r"^##\s*(.+)$", text, flags=re.M)                       
         or re.search(r"^\s*\d+\.\s*([A-Za-z][\w\s]+)", text, flags=re.M))  
    if not m:
        return []
    clean = re.sub(r"\(.*?\)", "", m.group(1))
    return [t.strip() for t in re.split(r"[/,]", clean) if t.strip()]


def make_quiz():
    """Nottaki örnek cümleden kelimeyi siler, çeldiricileri diğer notlardan çeker."""
    chunks = list(load_chunks())

    # Çeldirici havuzu: aynı dosyadaki diğer başlık terimleri
    pool = {}
    for source, text, _ in chunks:
        pool.setdefault(source, []).extend(heading_terms(text))

    random.shuffle(chunks)
    for source, text, _ in chunks:
        terms = heading_terms(text)
        if not terms:
            continue

        cands = re.findall(r'"([^"]{15,140})"', text)            
        cands += [s.strip() for s in re.split(r"(?<=[.!?])\s+", text)
                  if 15 < len(s.strip()) < 140]                  
        for sent in cands:
            if re.match(r"^\s*(##|\d+\.)", sent) or "Explanation" in sent:
                continue
            for term in terms:
                if not re.search(rf"\b{re.escape(term)}\b", sent, flags=re.I):
                    continue
                q = re.sub(rf"\b{re.escape(term)}\b", "___", sent, count=1, flags=re.I)

                # Şıklar: doğru cevap + aynı dosyadan 4 farklı terim
                others = {t for t in pool.get(source, []) if t.lower() != term.lower()}
                others = [t for t in others if len(t) < 24]
                random.shuffle(others)
                options = [term] + others[:4]
                random.shuffle(options)
                return q, {"answer": term, "source": source, "note": text, "options": options}
    return None, None


def quiz_text(question, options):
    lines = [question, ""]
    lines += [f"**{LETTERS[i]})** {o}" for i, o in enumerate(options)]
    return "\n\n".join(lines)


def check_quiz(quiz, user_answer):
    """Doğru cevap zaten elimizde; model tahmin etmiyor."""
    correct = quiz["answer"]
    ans = user_answer.strip().strip('".').lower()
    opts = quiz.get("options") or []
    if len(ans) == 1 and ans.upper() in LETTERS and opts:     
        i = LETTERS.index(ans.upper())
        if i < len(opts):
            ans = opts[i].lower()
    ok = ans == correct.lower()
    if ok:
        return f"**Doğru!** Cevap: **{correct}**", True
    return (
        f"**Yanlış.** Doğru cevap: **{correct}**\n\n"
        f"İlgili not:\n\n> {quiz['note'].strip()}"
    ), False


# --- Aralıklı tekrar (SM-2) ------------------------------------------------
def add_card(question, answer):
    conn = sqlite3.connect(DB)
    conn.execute(
        "INSERT INTO cards (question, answer, ease, ivl, reps, due) VALUES (?, ?, 2.5, 0, 0, ?)",
        (question, answer, date.today().isoformat()),
    )
    conn.commit()
    conn.close()


def due_cards():
    conn = sqlite3.connect(DB)
    rows = conn.execute(
        "SELECT id, question, answer FROM cards WHERE due <= ? ORDER BY due, id",
        (date.today().isoformat(),),
    ).fetchall()
    conn.close()
    return rows


def card_counts():
    conn = sqlite3.connect(DB)
    total = conn.execute("SELECT COUNT(*) FROM cards").fetchone()[0]
    due = conn.execute(
        "SELECT COUNT(*) FROM cards WHERE due <= ?", (date.today().isoformat(),)
    ).fetchone()[0]
    conn.close()
    return total, due


def schedule_card(cid, quality):
    """SM-2: quality 0=bilemedim, 3=zor, 5=kolay → sonraki tekrar tarihini hesaplar."""
    conn = sqlite3.connect(DB)
    row = conn.execute("SELECT ease, ivl, reps FROM cards WHERE id = ?", (cid,)).fetchone()
    ease, ivl, reps = (row or (2.5, 0, 0))
    ease, ivl, reps = (ease or 2.5), (ivl or 0), (reps or 0)

    if quality < 3:                       # bilemedim → yarın tekrar
        reps, ivl = 0, 1
    else:
        reps += 1
        ivl = 1 if reps == 1 else 6 if reps == 2 else max(1, round(ivl * ease))

    ease = max(1.3, ease + (0.1 - (5 - quality) * (0.08 + (5 - quality) * 0.02)))
    due = (date.today() + timedelta(days=ivl)).isoformat()

    conn.execute(
        "UPDATE cards SET ease=?, ivl=?, reps=?, due=? WHERE id=?", (ease, ivl, reps, due, cid)
    )
    conn.commit()
    conn.close()
    return ivl


# --- Görsel yardımcılar ----------------------------------------------------
def signal_bars(rows):
    if not rows:
        return ""
    out = '<div class="signal">'
    for score, source, _ in rows:
        pct = min(max(score, 0.0), 1.0) * 100
        out += (
            f'<div class="signal-row"><span class="signal-src">{source}</span>'
            f'<span class="signal-track"><span class="signal-fill" style="width:{pct:.0f}%"></span></span>'
            f'<span class="signal-num">{score:.3f}</span></div>'
        )
    out += f'<div class="signal-note">eşleşme eşiği {MIN_SCORE:.2f}</div></div>'
    return out


def card_html(question, answer, idx):
    def fmt(t):
        t = html.escape(t)
        return re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", t).replace("\n", "<br>")
    return f"""
    <div class="deck">
      <div class="deck-back b2"></div>
      <div class="deck-back b1"></div>
      <input type="checkbox" id="flip{idx}" class="flip-toggle">
      <label for="flip{idx}" class="flip-card">
        <div class="flip-inner">
          <div class="face front">
            <span class="face-tag">Soru</span>
            <div class="face-text">{fmt(question)}</div>
            <span class="face-hint">çevirmek için karta tıkla</span>
          </div>
          <div class="face back">
            <span class="face-tag">Cevap</span>
            <div class="face-text">{fmt(answer)}</div>
          </div>
        </div>
      </label>
    </div>
    """


# --- Durum -----------------------------------------------------------------
init_cards_table()
st.session_state.setdefault("messages", [])
st.session_state.setdefault("quiz", None)
st.session_state.setdefault("deck_open", False)
st.session_state.setdefault("deck_idx", 0)
st.session_state.setdefault("quiz_right", 0)
st.session_state.setdefault("quiz_wrong", 0)

# --- Yan panel -------------------------------------------------------------
with st.sidebar:
    st.markdown("### Kaynaklar")
    sources = sorted({s for s, _, _ in load_chunks()})
    st.markdown(
        "".join(f'<div class="card-item">{s}</div>' for s in sources)
        or '<div class="card-item">Henüz not yok.</div>',
        unsafe_allow_html=True,
    )

    st.markdown("### Not ekle")
    uploads = st.file_uploader(
        "PDF, Markdown veya metin", type=["pdf", "md", "txt"],
        accept_multiple_files=True, label_visibility="collapsed",
    )
    if uploads:
        os.makedirs(NOTES_DIR, exist_ok=True)
        for up in uploads:
            with open(os.path.join(NOTES_DIR, up.name), "wb") as f:
                f.write(up.getbuffer())
        st.success(f"{len(uploads)} dosya eklendi.")
    if st.button("Notları işle"):
        with st.spinner("Notlar parçalanıp indeksleniyor…"):
            n = rebuild_index()
        st.success(f"{n} parça indekslendi.")
        st.rerun()

    st.markdown("### Test")
    if st.button("Beni test et"):
        question, quiz = make_quiz()
        if question:
            st.session_state.quiz = {**quiz, "question": question}
            st.session_state.messages.append(
                {"role": "assistant", "content": quiz_text(question, quiz["options"]),
                 "quiz": True, "sources": [(1.0, quiz["source"], "")]}
            )
            st.rerun()
        else:
            st.warning("Notlarda uygun örnek cümle bulunamadı.")

    r, w = st.session_state.quiz_right, st.session_state.quiz_wrong
    if r or w:
        st.markdown(
            f'<div class="score"><span class="score-ok">{r} doğru</span>'
            f'<span class="score-no">{w} yanlış</span>'
            f'<span class="score-pct">%{100 * r // (r + w)}</span></div>',
            unsafe_allow_html=True,
        )
        if st.button("Skoru sıfırla"):
            st.session_state.quiz_right = st.session_state.quiz_wrong = 0
            st.rerun()

    st.markdown("### Çalışma kartları")
    total_cards, due_count = card_counts()
    if total_cards:
        st.markdown(
            f'<div class="card-item"><b>{due_count}</b> kart bugün tekrar için hazır<br>'
            f'toplam {total_cards} kart</div>',
            unsafe_allow_html=True,
        )
        if due_count and not st.session_state.deck_open:
            if st.button("Bugünü çalış"):
                st.session_state.deck_open = True
                st.session_state.deck_idx = 0
                st.rerun()
    else:
        st.markdown('<div class="card-item">Henüz kart yok.</div>', unsafe_allow_html=True)

    st.markdown("### Oturum")
    if st.button("Sohbeti temizle"):
        st.session_state.messages = []
        st.session_state.quiz = None
        st.rerun()

# --- Başlık ----------------------------------------------------------------
_chunks = load_chunks()
_status = (f"{len({s for s, _, _ in _chunks})} kaynak · {len(_chunks)} parça "
           f"· {MODEL_KEY} · çevrimdışı")

st.markdown(
    f"""
    <div class="mast">
      <div class="mast-eyebrow">Yerel · Çevrimdışı · Foundry Local</div>
      <div class="mast-title">YDS Çalışma Asistanı</div>
      <div class="mast-sub">Sorularını kendi notlarından yanıtlar. Notlarda yoksa uydurmaz.</div>
      <div class="status"><span class="dot"></span>{_status}</div>
    </div>
    """,
    unsafe_allow_html=True,
)

# --- Kelime kartı destesi (aralıklı tekrar) --------------------------------
if st.session_state.deck_open:
    deck = due_cards()

    if not deck:
        st.success("Bugünlük tekrar bitti. Yarın yeni kartlar hazır olacak.")
        if st.button("Kapat", key="deck_done"):
            st.session_state.deck_open = False
            st.rerun()
        st.stop()

    idx = st.session_state.deck_idx % len(deck)
    cid, q, a = deck[idx]

    st.markdown(
        f'<div class="deck-count">{idx + 1} / {len(deck)} · bugünün tekrarı</div>',
        unsafe_allow_html=True,
    )
    st.markdown(card_html(q, a, cid), unsafe_allow_html=True)

    c1, c2, c3 = st.columns(3, gap="small")
    rating = None
    if c1.button("Bilemedim", key="rate_again"):
        rating = 0
    if c2.button("Zor", key="rate_hard"):
        rating = 3
    if c3.button("Kolay", key="rate_easy"):
        rating = 5

    if rating is not None:
        ivl = schedule_card(cid, rating)
        st.session_state.deck_idx = 0 if rating < 3 else st.session_state.deck_idx
        st.toast(f"Sonraki tekrar: {ivl} gün sonra")
        st.rerun()

    st.markdown("<div style='height:.4rem'></div>", unsafe_allow_html=True)

    d1, d2 = st.columns(2, gap="small")
    if d1.button("Kartı sil", key="card_del"):
        conn = sqlite3.connect(DB)
        conn.execute("DELETE FROM cards WHERE id = ?", (cid,))
        conn.commit()
        conn.close()
        st.rerun()
    if d2.button("Kapat", key="card_close"):
        st.session_state.deck_open = False
        st.rerun()

    st.stop()          # deste açıkken sohbeti çizme

# --- Sohbet akışı ----------------------------------------------------------
for i, msg in enumerate(st.session_state.messages):
    with st.chat_message(msg["role"]):
        if msg.get("quiz"):
            st.markdown('<span class="quiz-tag">Test sorusu</span>', unsafe_allow_html=True)
        st.markdown(msg["content"])
        if msg.get("sources"):
            st.markdown(signal_bars(msg["sources"]), unsafe_allow_html=True)

        if msg.get("card"):
            if st.button("Yanlışı karta ekle", key=f"wrong_{i}"):
                add_card(msg["card"]["question"], msg["card"]["answer"])
                st.rerun()
        elif msg["role"] == "assistant" and not msg.get("quiz"):
            if st.button("Karta kaydet", key=f"card_{i}"):
                question = next(
                    (m["content"] for m in reversed(st.session_state.messages[:i])
                     if m["role"] == "user"), "Soru"
                )
                add_card(question, msg["content"])
                st.rerun()

prompt = st.chat_input("Bir şey sor ya da test sorusunu cevapla (harf de yazabilirsin)…")

if prompt:
    st.session_state.messages.append({"role": "user", "content": prompt})
    with st.chat_message("user"):
        st.markdown(prompt)

    with st.chat_message("assistant"):
        if st.session_state.quiz:
            quiz = st.session_state.quiz
            verdict, ok = check_quiz(quiz, prompt)      # anında, model çağrısı yok
            st.markdown(verdict)
            msg = {"role": "assistant", "content": verdict,
                   "sources": [(1.0, quiz["source"], "")]}
            if ok:
                st.session_state.quiz_right += 1
            else:
                st.session_state.quiz_wrong += 1
                msg["card"] = {"question": quiz["question"], "answer": quiz["answer"]}
            st.session_state.messages.append(msg)
            st.session_state.quiz = None
        else:
            with st.spinner("Notlar taranıyor, cevap hazırlanıyor…"):
                reply, srcs = answer_question(prompt)
            st.markdown(reply)
            if srcs:
                st.markdown(signal_bars(srcs), unsafe_allow_html=True)
            st.session_state.messages.append(
                {"role": "assistant", "content": reply, "sources": srcs}
            )

    st.rerun()