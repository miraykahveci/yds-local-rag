from sentence_transformers import SentenceTransformer, util

# Çok dilli, küçük ve hızlı bir embedding modeli (ilk çalıştırmada iner, sonra çevrimdışı)
model = SentenceTransformer("paraphrase-multilingual-MiniLM-L12-v2")

# 3 küçük "not parçası"
docs = [
    "Despite is followed by a noun or a noun phrase, for example: despite the rain.",
    "Although is followed by a full clause with a subject and a verb.",
    "The present perfect tense links a past action to the present moment.",
]
doc_vecs = model.encode(docs)

# Kullanıcının sorusu
query = "How do I use 'despite' correctly?"
q_vec = model.encode(query)

# Benzerlikleri hesapla ve en yakından en uzağa sırala
scores = util.cos_sim(q_vec, doc_vecs)[0]
ranked = sorted(zip(docs, scores.tolist()), key=lambda x: x[1], reverse=True)

print(f"Soru: {query}\n")
for doc, score in ranked:
    print(f"{score:.3f}  {doc}")