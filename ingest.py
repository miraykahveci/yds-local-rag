import sqlite3, json, glob, os
from sentence_transformers import SentenceTransformer

DB = "yds.db"
NOTES_DIR = "notlar"

model = SentenceTransformer("paraphrase-multilingual-MiniLM-L12-v2")

# 1) Veritabanını hazırla (her çalıştırmada tabloyu sıfırlıyoruz)
conn = sqlite3.connect(DB)
conn.execute("DROP TABLE IF EXISTS chunks")
conn.execute("""
    CREATE TABLE chunks (
        id        INTEGER PRIMARY KEY AUTOINCREMENT,
        source    TEXT,
        text      TEXT,
        embedding TEXT
    )
""")

# 2) Her notu oku, parçala, embed'le, kaydet
total = 0
for path in glob.glob(os.path.join(NOTES_DIR, "*.md")):
    source = os.path.basename(path)
    with open(path, encoding="utf-8") as f:
        content = f.read()

    # Boş satırlara göre paragraflara böl; çok kısa olanları (başlık vb.) ele
    chunks = [c.strip() for c in content.split("\n\n") if len(c.strip()) > 30]

    for chunk in chunks:
        vec = model.encode(chunk).tolist()
        conn.execute(
            "INSERT INTO chunks (source, text, embedding) VALUES (?, ?, ?)",
            (source, chunk, json.dumps(vec)),
        )
        total += 1
    print(f"{source}: {len(chunks)} parça")

conn.commit()
conn.close()
print(f"\nToplam {total} parça '{DB}' içine kaydedildi.")