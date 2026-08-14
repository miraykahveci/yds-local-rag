import openai

client = openai.OpenAI(base_url="http://127.0.0.1:49683/v1", api_key="not-needed")
model = next(m.id for m in client.models.list().data if "embedding" in m.id.lower())

emb = client.embeddings.create(model=model, input="despite the rain").data[0].embedding
print("uzunluk:", len(emb))
print("ilk 8 değer:", emb[:8])
print("nan var mı:", any(x != x for x in emb))
print("hepsi sıfır mı:", all(x == 0 for x in emb))