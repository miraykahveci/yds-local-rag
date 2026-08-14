import openai

# Foundry Local'ın yerel sunucusunun adresi (sonuna /v1 ekliyoruz)
BASE_URL = "http://127.0.0.1:49683/v1"

# OpenAI istemcisini yerel sunucuya yönlendiriyoruz 
client = openai.OpenAI(base_url=BASE_URL, api_key="not-needed")

# Sunucuda yüklü modelin gerçek kimliğini soruyoruz 
models = client.models.list()
if not models.data:
    raise SystemExit("Serviste yüklü model yok. Çalıştır: foundry model load qwen2.5-0.5b")
model_id = models.data[0].id
print(f"Kullanılan model: {model_id}\n")

# Modele soru sorup cevabı akış halinde yazdırıyoruz
messages = [
    {"role": "user", "content": "What is the difference between 'despite' and 'although'?"}
]
print("Cevap: ", end="", flush=True)
for chunk in client.chat.completions.create(model=model_id, messages=messages, stream=True):
    if chunk.choices and chunk.choices[0].delta.content:
        print(chunk.choices[0].delta.content, end="", flush=True)
print()