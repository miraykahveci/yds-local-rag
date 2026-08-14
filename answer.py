import re
import openai
from retrieve import get_top_chunks

client = openai.OpenAI(base_url="http://127.0.0.1:49683/v1", api_key="not-needed")

# Kullanılacak sohbet modeli (CPU sürümü — GPU sürümleri bu makinede bozuk çıktı veriyor)
chat_model = next(m.id for m in client.models.list().data if "qwen3.5-2b-text" in m.id.lower())

MIN_SCORE = 0.35   

SYSTEM = (
    "Sen bir YDS İngilizce çalışma asistanısın. "
    "SADECE sana verilen BAĞLAM'ı kullanarak cevap ver. "
    "Bağlamda açıkça yazmayan hiçbir kural, fark veya yorum ekleme. "
    "Bağlamda yoksa 'Bu bilgi notlarımda yok.' de. "
    "Cevabını Türkçe ver, kısa ve net tut."
)

def answer(query):
    top = get_top_chunks(query, k=3)

    # 1) Hiçbir parça yeterince alakalı değilse modele hiç sorma
    if not top or top[0][0] < MIN_SCORE:
        print("\nCevap: Bu bilgi notlarımda yok.")
        if top:
            print(f"\n(En yüksek benzerlik: {top[0][0]:.3f} — eşik: {MIN_SCORE})")
        return

    # 2) Sadece eşiği geçen parçaları bağlama koy
    top = [t for t in top if t[0] >= MIN_SCORE]
    context = "\n\n".join(text for _, _, text in top)
    user = f"BAĞLAM:\n{context}\n\nSORU: {query}"

    # 3) Cevabı üret (streaming kapalı, temperature=0 → uydurma en az)
    resp = client.chat.completions.create(
        model=chat_model,
        messages=[{"role": "system", "content": SYSTEM},
                  {"role": "user", "content": user}],
        temperature=0,
        max_tokens=800,
    )

    text = resp.choices[0].message.content
    text = re.sub(r"<think>.*?</think>", "", text, flags=re.DOTALL).strip()

    # 4) Cevabı ve kaynakları göster
    print("\nCevap:", text)
    print("\nKaynaklar:")
    for score, source, _ in top:
        print(f"  - {source} ({score:.3f})")

if __name__ == "__main__":
    answer(input("Soru: ").strip())