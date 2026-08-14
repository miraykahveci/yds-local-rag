import sqlite3, json
from sentence_transformers import SentenceTransformer, util

DB = "yds.db"
model = SentenceTransformer("paraphrase-multilingual-MiniLM-L12-v2")

def get_top_chunks(query, k=3):
    # 1) SQLite'taki tüm parçaları ve vektörlerini çek
    conn = sqlite3.connect(DB)
    rows = conn.execute("SELECT source, text, embedding FROM chunks").fetchall()
    conn.close()

    # 2) Soruyu vektöre çevir
    q_vec = model.encode(query)

    # 3) Her parçayla benzerliği hesapla
    scored = []
    for source, text, emb_json in rows:
        vec = json.loads(emb_json)              
        score = util.cos_sim(q_vec, vec)[0][0].item()
        scored.append((score, source, text))

    # 4) En yüksek skordan düşüğe sırala, en iyi k tanesini döndür
    scored.sort(reverse=True)
    return scored[:k]

if __name__ == "__main__":
    query = input("Soru: ").strip()
    for score, source, text in get_top_chunks(query):
        print(f"\n[{score:.3f}] ({source})\n{text}")