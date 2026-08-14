# YDS Çalışma Asistanı

Kendi notlarınıza soru sorabildiğiniz, **tamamen çevrimdışı** çalışan bir RAG (Retrieval-Augmented Generation) uygulaması. Dil modeli de, embedding modeli de, veritabanı da cihazınızda çalışır — hiçbir veri makineden dışarı çıkmaz.

Microsoft **Foundry Local** üzerinde geliştirilmiştir.

> Asistan yalnızca yüklediğiniz notlardan cevap verir. Soru notlarda karşılık bulmuyorsa cevap uydurmaz, "Bu bilgi notlarımda yok." der.

---

## Ne yapar?

- **Soru-cevap** — Notlarınıza doğal dilde soru sorarsınız; cevap, hangi kaynaktan ve ne kadar benzerlikle geldiğiyle birlikte gösterilir.
- **Çoktan seçmeli test** — Notlardaki örnek cümlelerden boşluk doldurma soruları üretir; çeldiriciler de aynı nottan gelir.
- **Aralıklı tekrar (SM-2)** — Kaydettiğiniz kartlar Anki mantığıyla programlanır: "Kolay" dediğiniz kart seyrekleşir, "Bilemedim" dediğiniz yarın tekrar gelir.
- **Kaynak şeffaflığı** — Her cevabın altında hangi dosyadan geldiği ve benzerlik skoru görünür.
- **PDF / Markdown yükleme** — Kendi çalışma materyalinizi arayüzden ekleyip indeksleyebilirsiniz.

---

## Nasıl çalışır?

```mermaid
flowchart LR
    subgraph HAZIRLIK["Hazırlık — bir kez"]
        A[Notlar<br/>md / pdf / txt] --> B[Parçalama<br/>split_chunks]
        B --> C[Embedding<br/>MiniLM]
        C --> D[(SQLite<br/>yds.db)]
    end

    subgraph SORGU["Her soruda"]
        E[Soru] --> F[Embedding]
        F --> G[Hibrit arama<br/>kosinüs + kelime]
        D --> G
        G --> H{Skor ><br/>eşik?}
        H -->|hayır| I["Bu bilgi<br/>notlarımda yok"]
        H -->|evet| J[LLM<br/>Foundry Local]
        J --> K[Cevap + kaynaklar]
    end
```

**Hazırlık:** Notlar yapılarına göre parçalara bölünür (markdown başlıkları, numaralı listeler, boş satırlar veya satır grupları). Her parça bir vektöre çevrilip SQLite'a yazılır — bir kez hesaplanır, tekrar tekrar kullanılır.

**Sorgu:** Soru vektöre çevrilir, kayıtlı parçalarla karşılaştırılır. En yüksek skor eşiğin altındaysa model hiç çağrılmaz. Üstündeyse ilgili parçalar bağlam olarak modele verilir ve model yalnızca o bağlamdan cevap üretir.

---

## Gereksinimler

- macOS (Apple Silicon), Windows veya Linux
- Python 3.11+
- [Foundry Local](https://github.com/microsoft/Foundry-Local/releases) 0.10+
- ~4 GB disk (modeller için)

---

## Kurulum

**1. Foundry Local'ı kurun**

macOS (Apple Silicon) için [releases sayfasından](https://github.com/microsoft/Foundry-Local/releases) `foundry-*-osx-arm64.pkg` dosyasını indirip çalıştırın. Doğrulayın:

```bash
foundry --version
```

**2. Sohbet modelini indirin**

```bash
foundry model download qwen3-4b-generic-cpu
foundry model load qwen3-4b-generic-cpu
```

> **Apple Silicon notu:** Modellerin `-generic-cpu` sürümlerini kullanın. Bu makinede WebGPU sürümleri bozuk çıktı üretti (ayrıntı için aşağıdaki *Karşılaşılan sorunlar* bölümüne bakın).

**3. Projeyi kurun**

```bash
git clone <repo-url>
cd yds-asistan

python3 -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate

pip install -r requirements.txt
```

**4. Çalıştırın**

```bash
streamlit run app.py
```

Tarayıcıda `http://localhost:8501` açılır. Foundry Local sunucusu otomatik başlatılır ve portu koddan bulunur — elle ayar gerekmez.

---

## Kullanım

1. Yan panelden **not ekleyin** (PDF, Markdown veya metin), ardından **Notları işle**'ye basın.
2. Alttaki kutuya sorunuzu yazın.
3. **Beni test et** ile çoktan seçmeli soru çözün; cevabı harf ("C") ya da kelime olarak yazabilirsiniz.
4. Beğendiğiniz cevapları veya yanlış yaptığınız soruları **karta kaydedin**.
5. **Bugünü çalış** ile o gün tekrarı gelen kartları çalışın.

Depoda `notlar/` klasöründe örnek notlar bulunur (bağlaçlar, kelimeler, gramer). Kendi materyalinizle değiştirebilirsiniz.

---

## Proje yapısı

```
yds-asistan/
├── app.py                  # Streamlit arayüzü + RAG mantığı
├── ingest.py               # Komut satırından indeksleme (opsiyonel)
├── retrieve.py             # Retrieval fonksiyonu (opsiyonel, CLI)
├── answer.py               # CLI soru-cevap (opsiyonel)
├── notlar/                 # Kaynak notlar
├── yds.db                  # SQLite: parçalar, vektörler, kartlar
├── .streamlit/config.toml  # Tema
└── requirements.txt
```

---

## Tasarım kararları

Projede birkaç yerde "kolay" yolun yerine daha güvenilir olanı tercih ettim:

**Embedding'ler Foundry Local yerine sentence-transformers ile.** Foundry'nin embedding modelinin GPU sürümü bu makinede `NaN` vektörler döndürdü, dolayısıyla benzerlik hesabı çalışmadı. Embedding için `paraphrase-multilingual-MiniLM-L12-v2` kullanıldı — çok dilli olduğu için Türkçe soruyla İngilizce not eşleşebiliyor. Cevap üretimi Foundry Local üzerinde kaldı.

**Hibrit arama.** Yalnızca anlamsal benzerlik, kısa sorularda ("despite nedir") yanlış dosyaları getiriyordu. Skora, sorudaki kelimelerin parçada geçme oranına bağlı küçük bir bonus eklendi. Kısa sorularda isabet belirgin şekilde arttı.

**Halüsinasyon prompt'ta değil, kodda engellendi.** Prompt'a "uydurma" demek yetmiyordu; model alakasız parçalar önüne konduğunda yine cevap üretiyordu. Onun yerine bir benzerlik eşiği kondu: en iyi eşleşme eşiğin altındaysa model hiç çağrılmıyor. Eşik, gerçek ve alakasız sorularla ölçülerek belirlendi (gerçek sorular 0.4–0.8, alakasız sorular 0.1–0.2 aralığında skor üretiyordu).

**Test soruları deterministik üretiliyor.** Soruları modele ürettirdiğimde cevabı da metne sızdırıyor, değerlendirmede ise doğru cevabı uyduruyordu. Şimdi soru koddan üretiliyor: nottaki başlıktan terim, tırnak içindeki örnek cümleden soru alınıyor, terim `___` ile değiştiriliyor. Doğru cevap kesin biliniyor, çeldiriciler aynı dosyanın diğer terimlerinden geliyor. Sonuç: hem doğru hem anında.

**Reasoning modu kapalı.** Qwen3 varsayılan olarak `<think>` blokları üretiyor; CPU'da bu ciddi gecikme demek. İsteklere `/no_think` ekleniyor.

---

## Karşılaşılan sorunlar

| Sorun | Çözüm |
|---|---|
| `brew tap microsoft/foundrylocal` hata verdi (Homebrew 6.x uyumsuzluğu) | GitHub releases'ten `.pkg` ile kurulum |
| SDK'nın katalog çağrısı `400 Bad Request` döndü | SDK yerine `openai` istemcisiyle yerel sunucuya bağlanma |
| Embedding modeli `NaN` döndürdü | GPU yerine sentence-transformers |
| Sohbet modelleri anlamsız karakterler üretti | `-generic-cpu` model sürümleri |
| Foundry sunucu portu her başlatmada değişiyor | `foundry server start` çıktısından port otomatik okunuyor |
| Küçük modeller (0.5B–2B) notu yanlış okuyor | 4B modele geçiş; kritik yerlerde model yerine kod |

---

## Teknoloji

Python · Streamlit · Microsoft Foundry Local (Qwen3-4B) · sentence-transformers · SQLite · pypdf

---

## Lisans

MIT — bkz. `LICENSE`.

Depodaki örnek notlar bu proje için yazılmıştır. Kendi çalışma materyalinizi eklerken telif haklarına dikkat edin; `notlar/` klasörü `.gitignore` ile takip dışı bırakılmıştır.