# Ma'noQidiruv

PDF hujjatlar ichidan o'zbek tilida ma'no bo'yicha qidiruv qiluvchi Django ilovasi. Hujjatlar SQLite'da ro'yxatga olinadi, matn sahifalar kesimida ajratiladi, mahalliy `intfloat/multilingual-e5-base` modeli bilan vektorlashtiriladi va FAISS CPU indeksida saqlanadi. Pullik API kaliti yoki tashqi inference xizmati ishlatilmaydi.

> `sample_documents/namunaviy_mehnat_qollanma.pdf` faqat dastur namoyishi uchun yozilgan; u rasmiy huquqiy manba emas.

## Imkoniyatlar

- PDF yuklash, MIME/signatura va hajm tekshiruvi, SHA-256 bo'yicha dublikatni rad etish.
- PyMuPDF orqali matn ajratish; bo'sh/skan sahifalar jim o'tkazilmaydi, OCR kerakligi ko'rsatiladi.
- Sahifa raqamini saqlaydigan, sahifalarni aralashtirmaydigan ustma-ust matn bo'laklari.
- Mahalliy E5 embedding, normalizatsiyalangan vektorlar va diskka saqlanadigan FAISS `IndexFlatIP`.
- Redis/Celery bilan fon vazifalari. `./start.sh` rejimida Redis bo'lmasa Celery eager rejimida vazifa shu jarayonda bajariladi.
- Hujjat holatini sahifani yangilamasdan kuzatish, qayta urinish, o'chirish va natijadagi PDF sahifasiga o'tish.
- Uzbek Latin interfeysi, qidiruv JSON API va Django admin.

## Texnologiyalar

Python 3.11+, Django 5.2, SQLite, PyMuPDF, Sentence Transformers, `intfloat/multilingual-e5-base`, PyTorch CPU, NumPy, FAISS CPU, Celery, Redis, Gunicorn va WhiteNoise. Interfeys Django Templates, loyihaga joylangan Bootstrap 5 va Bootstrap Icons hamda oddiy JavaScript'dan tuzilgan; sahifa bezaklari ishlashi uchun CDN talab qilinmaydi.

## O'rnatish va ishga tushirish

Linux'da Python 3.11 yoki yangiroq va `pip` kerak. Model taxminan katta hajmli bo'lgani uchun disk va internet ulanishini ta'minlang. Model faqat birinchi indekslashda Hugging Face'dan yuklanadi; undan keyin `model_cache/` (Docker'da `model_cache` volume) qayta ishlatiladi.

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install --upgrade pip
pip install --index-url https://download.pytorch.org/whl/cpu torch
pip install -r requirements.txt
cp .env.example .env
./start.sh
```

Brauzerda `http://127.0.0.1:8000` manzilini oching. `start.sh` migratsiyalarni qo'llaydi va Django development serverini boshlaydi. Boshqa port/host uchun `PORT=8080 HOST=0.0.0.0 ./start.sh` ishlating. `HOST=0.0.0.0` tarmoqda ochishini unutmang.

Superuser (ixtiyoriy):

```sh
python manage.py createsuperuser
```

### Docker Compose

Docker majburiy emas. Docker Compose bilan web, Celery worker va Redis ishga tushadi; SQLite, PDF'lar, FAISS fayllari va model keshi alohida doimiy volume'lardadir.

```sh
cp .env.example .env
docker compose up --build
```

Sayt `http://localhost:8000` da ochiladi. Docker'da Django migratsiyalari web konteyneri ishga tushishida bajariladi, Gunicorn web-server bo'ladi. Superuser yaratish:

Production muhitida `.env` ichidagi `DJANGO_SECRET_KEY` ni xavfsiz tasodifiy qiymatga almashtiring (masalan, `python -c 'import secrets; print(secrets.token_urlsafe(50))'`). Bo'sh qiymatda Django vaqtinchalik kalit yaratadi; u bilan admin sessionlari qayta ishga tushganda saqlanmaydi.

```sh
docker compose exec web python manage.py createsuperuser
```

Birinchi PDF qayta ishlanishida model yuklanadi; worker tayyor holatga o'tguncha yuklash biroz vaqt olishi mumkin. `docker compose down` ma'lumotlarni o'chirmaydi. Hamma volume'ni o'chiruvchi `docker compose down -v` hujjatlarni va model keshini ham o'chiradi.

## PDF yuklash va qidirish

Asosiy sahifada faylni tashlang yoki **Fayl tanlash** tugmasidan foydalaning. Faqat haqiqiy PDF va 25 MB gacha fayl qabul qilinadi. Bir xil tarkibli fayl SHA-256 orqali aniqlanadi. Skan hujjatda tanlanadigan matn bo'lmasa hujjat **Xatolik** holatiga o'tadi; xabarda OCR kerakligi aytiladi. Hozir Tesseract OCR yoqilmagan.

Qidiruv faqat **Tayyor** hujjatlarni ko'radi. E5 vektor o'xshashligi va sinonimlar bilan kengaytirilgan BM25 atama mosligi RRF usulida birlashtirilib, eng ko'p 10 ta bo'lak qaytariladi. Shu sabab natijalar tartibi ko'rsatilgan xom cosine foizidan farq qilishi mumkin; foiz E5 modelining haqiqiy o'xshashlik ballidir. Hujjat nomi PDF'ni tegishli `#page=` sahifasiga ochadi (brauzer PDF ko'ruvchisi qo'llasa).

API:

| Amal | Yo'l |
|---|---|
| PDF yuklash | `POST /api/documents/upload/` (multipart `file`) |
| Hujjatlar | `GET /api/documents/` |
| Bitta hujjat | `GET /api/documents/{id}/` |
| O'chirish | `DELETE /api/documents/{id}/` |
| Qayta urinish | `POST /api/documents/{id}/retry/` (`action=retry`) |
| Holat | `GET /api/documents/{id}/status/` |
| Qidiruv | `GET /api/search/?q=...` |

Brauzerdan bo'lmagan POST/DELETE API chaqiruvlarda Django CSRF tokeni talab qilinadi. Xato va tekshiruv javoblari JSON'da o'zbek tilida qaytariladi.

## Arxitektura

```text
Browser (Django Templates + JS)
  ├── Django views / JSON API ── SQLite (Document, PageChunk)
  ├── upload ── Celery task ── Redis ── worker
  │                                ├── PyMuPDF → sahifalar → chunker
  │                                ├── E5 local model → normalized vectors
  │                                └── FAISS IndexFlatIP → vector_store/
  └── query ── E5 + FAISS candidates ── BM25 Uzbek synonym terms ── RRF ── PageChunk
```

`config/` Django/Celery sozlamalarini, `documents/services/` PDF, chunk, embedding va indeks xizmatlarini, `documents/templates/` Uzbek sahifalarni saqlaydi. SQLite ma'lumotlar bazasi va yuklangan fayllar loyiha ichida, `vector_store/` FAISS indeksi va ID mosligini saqlaydi. Docker konteynerlar umumiy volume ulashadi. Indeks yangilanishlari atomik fayl almashtirish va jarayonlararo lock bilan himoyalangan; yo'qolgan yoki yaroqsiz indeks bazadagi tayyor bo'laklardan qayta tuziladi. Docker runtime tasvirida compiler vositalari yo'q; Gunicorn bitta worker bilan ishlaydi, chunki har bir web worker E5 modelining alohida nusxasini RAM'ga yuklaydi.

## Algoritmlar va tanlovlar

### E5 embedding

`multilingual-e5-base` ko'p tilli matnlar uchun sentence embedding modeli bo'lib, Uzbek lotin/kirill matnlarini ham vektorga o'tkazadi. Hujjat bo'laklari `passage: {text}` prefiksi, so'rov esa `query: {user_query}` prefiksi bilan yuboriladi. Model `SentenceTransformer` keshi orqali jarayon ichida bir marta yuklanadi. Standart qurilma CPU; `EMBEDDING_DEVICE=cuda` bilan CUDA mavjud bo'lsa tanlash mumkin.

### Matn bo'laklari

Matn sahifa bo'yicha bo'linadi: taxminan 450 so'zlik oynalar va 70 so'z ustma-ust qism (stride 380). Har sahifa alohida chunklanadi, bo'sh sahifalar tashlab ketiladi va chunk yozuvida asl sahifa raqami saqlanadi. So'z oynasi BPE tokenlarining aniq soni emas, ammo so'zlarni kesib yubormaslik uchun ishlatiladi.

### FAISS va ball

Vektorlar birlik uzunligiga normallashtiriladi. FAISS `IndexFlatIP` ichki ko'paytmani aniq hisoblaydi; birlik vektorlar uchun bu kosinus o'xshashligiga teng:

```text
cosine_similarity(q, d) = q · d
display_percentage = clamp(cosine_similarity × 100, 0, 100)
```

Interfeysdagi foiz **o'xshashlik balli** bo'lib, ehtimollik yoki ishonch foizi emas. Xom cosine balli saqlanadi; natija ballari sun'iy oshirilmaydi. Tartiblash esa E5 va BM25 natijalari RRF bilan birlashtirilganiga asoslanadi.

### O'zbekcha ma'no va atama mosligi

So'rovning o'zi o'zgartirilmasdan E5 modeliga yuboriladi. Alohida lokal kengaytirgich mehnat mavzusidagi taniqli iboralar uchun BM25 qidiruviga sinonim va yaqin atamalarni qo'shadi: masalan, `oylik maosh` → `ish haqi`, `mehnat haqi`; `necha kun dam oladi` → `mehnat ta'tili`, `ta'til kunlari`; ish vaqti hamda shartnoma iboralari ham qamrab olingan. O'zbek lotin va kirill yozuvi hamda apostrof ko'rinishlari normallashtiriladi. Noma'lum mavzudagi so'rov leksik kengaytirilmaydi.

FAISS vektor qidiruvi va BM25 leksik qidiruvining tartiblari Reciprocal Rank Fusion (RRF, `k=60`) bilan birlashadi. Bu E5'ning ma'no bo'yicha topgan nomdosh bo'lmagan matnlarini saqlagan holda, sohaga xos atamalarni aniqroq moslaydi. UI/API'dagi foiz faqat original so'rov bilan hisoblangan normallashtirilgan E5 vektor cosine qiymatidir, BM25 yoki RRF balli emas.

## Tekshiruvlar va namoyish so'rovlari

Testlar Django `manage.py test documents.tests` orqali ishga tushadi. Joriy tekshiruv: **21 test o'tdi** (E5 prefikslari, PDF, API, indekslash, Uzbek so'rov kengaytmasi va gibrid qidiruv). Haqiqiy `intfloat/multilingual-e5-base` modeli bilan namuna PDF qayta qidirildi; Django API client orqali `Oylik maosh qanday hisoblanadi?` so'rovi 1-sahifani (80.79%), `Xodim yiliga necha kun dam oladi?` 2-sahifani (80.86%) birinchi qaytardi. Ikkala endpoint javobi HTTP 200 bo'ldi. Avvalgi bosqichda Docker Compose, PDF indekslash va WhiteNoise statik assetlari tekshirilgan; ushbu o'zgarishlarni qayta Docker orqali sinash uchun joriy terminalda Docker socket ruxsati mavjud emas edi. Quyidagi jadvaldagi eski o'lchovlar ham oldingi haqiqiy API chaqiruvlaridan olingan.

Namuna hujjat bo'yicha bajarilgan haqiqiy so'rovlar:

| So'rov | Eng yuqori natija hujjati | Sahifa | O'xshashlik |
|---|---|---:|---:|
| `Ish haqi qanday hisoblanadi?` | `namunaviy_mehnat_qollanma.pdf` | 1 | 83.44% |
| `Xodim necha kun dam olishi mumkin?` | `namunaviy_mehnat_qollanma.pdf` | 2 | 80.70% |
| `Mehnat shartnomasi qanday tuziladi?` | `namunaviy_mehnat_qollanma.pdf` | 1 | 85.53% |
| `Kunlik ish vaqti qancha?` | `namunaviy_mehnat_qollanma.pdf` | 2 | 81.67% |
| `Ish beruvchi xodimga qanday majburiyatlarga ega?` | `namunaviy_mehnat_qollanma.pdf` | 3 | 84.63% |
| `Oylik maosh qanday hisoblanadi?` | `namunaviy_mehnat_qollanma.pdf` | 1 | 80.79% |
| `Xodim yiliga necha kun dam oladi?` | `namunaviy_mehnat_qollanma.pdf` | 2 | 80.86% |

Bu foizlar FAISS qaytargan normallashtirilgan vektorlarning cosine similarity qiymatidir; to'g'ri javob ehtimoli sifatida talqin qilinmaydi. Gibrid tartiblash sabab natijalar cosine foizi bo'yicha kamayish tartibida bo'lishi shart emas.

### Skrinshotlar

Ikkala tasvir ham ishlayotgan Django saytidan Chrome headless orqali olingan:

![Ma'noQidiruv bosh sahifasi](screenshots/home.png)

![Namuna PDF bo'yicha haqiqiy qidiruv natijalari](screenshots/search-results.png)

## Ma'lum cheklovlar

- Skanlangan PDF uchun OCR yo'q; unda matn tanib bo'lmasa indekslanmaydi.
- PDF'dagi noto'g'ri kodlash, ustunlar va murakkab sahifa tartibi matn sifatini pasaytirishi mumkin.
- Juda qisqa/noaniq so'rov, maxsus soha atamalari yoki Uzbek terminologiyasining modelda kam uchrashi natijani yomonlashtiradi.
- O'xshashlik semantik yaqinlikni o'lchaydi; u faktning to'g'riligini tekshirmaydi.
- CPU'dagi birinchi model yuklanishi va embedding sekin, RAM sarfi esa sezilarli bo'lishi mumkin.
- Dastur autentifikatsiyasiz mo'ljallangan; ishonchsiz tarmoqqa joylashdan avval autentifikatsiya, HTTPS va production secret sozlang.

Keyingi yaxshilashlar sifatida OCR, cross-encoder reranker, kengroq o'zbek sinonim lug'ati va hujjat metadata filtrlari qo'shilishi mumkin.

## Muammolarni bartaraf etish

- **Model yuklanmadi:** internet ulanishini va `HF_HOME`/`model_cache/` yozish ruxsatini tekshiring. Birinchi model yuklanishida Hugging Face repozitoriyasidan fayllar olinadi.
- **FAISS/PyMuPDF topilmadi:** faol virtual muhitda `pip install -r requirements.txt` bajaring.
- **PDF Xatolik holatida:** hujjat parolsiz, buzilmagan va matni tanlanadigan PDF ekanini tekshiring; skan uchun OCR talab etiladi.
- **Worker vazifani olmayapti:** `docker compose ps`, `docker compose logs redis worker` ni tekshiring. Docker Compose'da Redis va worker majburiy.
- **Qidiruv bo'sh:** hujjat **Tayyor** holatiga o'tganini tekshiring; faqat tayyor bo'laklar qidiriladi.
- **8080 band:** `PORT=8081 ./start.sh` bilan boshqa portdan foydalaning.

## Papkalar tuzilishi

```text
config/                  Django, URL, WSGI va Celery sozlamalari
documents/               Modellar, view, API, admin, task va testlar
documents/services/      PDF, chunking, embedding, FAISS xizmatlari
documents/templates/     Uzbek Django shablonlari
documents/static/        CSS va JavaScript
media/                   Yuklangan PDF'lar (gitga kiritilmaydi)
sample_documents/        Namoyish PDF
screenshots/             Haqiqiy UI skrinshotlari
vector_store/            Diskdagi FAISS indeksi va metadata
Dockerfile               Python web/worker tasviri
docker-compose.yml       web + worker + Redis
requirements.txt         Python bog'liqliklari
start.sh                 Docker'siz Linux ishga tushirish
```
