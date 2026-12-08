# Ma'noQidiruv

PDF hujjatlar ichidan o'zbek tilida ma'no bo'yicha qidiruv qiluvchi Django ilovasi. Hujjatlar SQLite'da ro'yxatga olinadi, matn sahifalar kesimida ajratiladi, mahalliy `intfloat/multilingual-e5-base` modeli bilan vektorlashtiriladi va FAISS CPU indeksida saqlanadi. Pullik API kaliti yoki tashqi inference xizmati ishlatilmaydi.

> `sample_documents/` ichidagi PDF'lar faqat dastur namoyishi va qidiruv sinovi uchun yozilgan; ular rasmiy huquqiy manba emas. `sinonim_sinovi.pdf` kalit iboralari ataylab boshqacha yozilgan paraphrase sinovidir.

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

Qidiruv faqat **Tayyor** hujjatlarni ko'radi. Asl so'rov va mehnat mavzulari uchun sinonimlar bilan kengaytirilgan so'rovning E5 cosine ballari o'rtachalanadi. Eng ko'p 10 ta bo'lak shu ball bo'yicha kamayish tartibida qaytadi; BM25 faqat ballari teng natijalarni tartiblaydi. Ko'rsatiladigan foiz aynan shu saralash ballidir. Hujjat nomi PDF'ni tegishli `#page=` sahifasiga ochadi (brauzer PDF ko'ruvchisi qo'llasa).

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
  └── query ── E5 exact + synonym-expanded query ── cosine mean ── BM25 tie-break ── PageChunk
```

`config/` Django/Celery sozlamalarini, `documents/services/` PDF, chunk, embedding va indeks xizmatlarini, `documents/templates/` Uzbek sahifalarni saqlaydi. SQLite ma'lumotlar bazasi va yuklangan fayllar loyiha ichida, `vector_store/` FAISS indeksi va ID mosligini saqlaydi. Docker konteynerlar umumiy volume ulashadi. Indeks yangilanishlari atomik fayl almashtirish va jarayonlararo lock bilan himoyalangan; yo'qolgan yoki yaroqsiz indeks bazadagi tayyor bo'laklardan qayta tuziladi. Docker runtime tasvirida compiler vositalari yo'q; Gunicorn bitta worker bilan ishlaydi, chunki har bir web worker E5 modelining alohida nusxasini RAM'ga yuklaydi.

## Algoritmlar va tanlovlar

### E5 embedding

`multilingual-e5-base` ko'p tilli matnlar uchun sentence embedding modeli bo'lib, Uzbek lotin/kirill matnlarini ham vektorga o'tkazadi. Hujjat bo'laklari `passage: {text}` prefiksi, so'rov esa `query: {user_query}` prefiksi bilan yuboriladi. Model `SentenceTransformer` keshi orqali jarayon ichida bir marta yuklanadi. Standart qurilma CPU; `EMBEDDING_DEVICE=cuda` bilan CUDA mavjud bo'lsa tanlash mumkin.

### Matn bo'laklari

Matn E5 tokenizeri bilan sahifa ichida 420 tokenlik oynalar va 60 token ustma-ust qismda bo'linadi. Chegara so'z o'rtasidan kesilmasligi uchun tokenizer offsetlari so'z chegarasiga yoyiladi; `passage:` prefiksi bilan ham modelning 512 token cheklovidan past qoladi. Har sahifa alohida chunklanadi, bo'sh sahifalar tashlab ketiladi va asl sahifa raqami saqlanadi.

Avval yuklangan hujjatlarni yangi token chunker bilan yangilash uchun `python manage.py reprocess_documents` bajaring. Bitta hujjat uchun `python manage.py reprocess_documents --document-id 12` dan foydalaning. Docker Compose'da `docker compose exec web python manage.py reprocess_documents` buyrug'ini bajaring; worker vazifalarni oladi.

### FAISS va ball

Vektorlar birlik uzunligiga normallashtiriladi. FAISS `IndexFlatIP` ichki ko'paytmani aniq hisoblaydi; birlik vektorlar uchun bu kosinus o'xshashligiga teng:

```text
cosine_similarity(q, d) = q · d
display_percentage = clamp(cosine_similarity × 100, 0, 100)
```

Interfeysdagi foiz **o'xshashlik balli** bo'lib, ehtimollik yoki ishonch foizi emas. Sinonim kengaytirish ishlatilganda asl so'rov va kengaytirilgan so'rovning cosine ballari o'rtachalanadi. Tartiblash aynan shu ko'rsatilgan ball bo'yicha kamayish tartibida bajariladi; BM25 faqat teng ballarni tartiblashga yordam beradi.

### O'zbekcha ma'no va atama mosligi

Asl so'rov E5 modeliga yuboriladi. Taniqli mehnat mavzusi bo'lsa, kengaytirilgan sinonim so'rovi ham E5'ga yuborilib, ikki cosine natija o'rtachalanadi. Shu o'rtacha ball natijalarni saralaydi va interfeysda ko'rsatiladi; ballar teng bo'lgandagina BM25 leksik mosligi qo'shimcha tartib beradi. BM25 ham sinonimlarni ishlatadi; kengaytirgich o'zbek lotin/kirill yozuvi va apostrof ko'rinishlarini normallashtiradi. Masalan, `oylik maosh` → `ish haqi`, `mehnat haqi`; `necha kun dam oladi` → `mehnat ta'tili`, `ta'til kunlari`. Ish vaqti, mehnat shartnomasi, huquq va majburiyat iboralari ham qamrab olingan. Lug'atda yo'q so'rovlar asl E5 embeddingi bilan odatdagidek semantik qidiriladi.

Kalit so'zlari farqli bo'lgan holat ham real E5 bilan tekshirildi: `Ish haqi qanday hisoblanadi?` so'rovi uchun `Maoshni hisoblash tartibi lavozim maoshi, ishlangan vaqt va ustamalar asosida belgilanadi` parchasi tegishli deb topildi. Asl va ma'nodosh so'rov embeddinglarining cosine ballari o'rtachalanadi, natijalar shu o'rtacha qiymat bo'yicha kamayib boradi.

BM25 leksik mosligi faqat cosine o'rtachasi teng chiqqan natijalarni tartiblaydi. Topilgan iboralar va semantik sinonimlar natija matnida sariq rang bilan, to'liq so'z chegaralari bo'yicha belgilanadi (masalan, `ish haqi` qidiruvida `maoshni` va `hisoblash`).

## Tekshiruvlar va namoyish so'rovlari

Testlar Django `manage.py test documents.tests` orqali ishga tushadi. Joriy tekshiruv: **28 test o'tdi** (PDF, token chunking, E5, sinonimlar, highlight API va qidiruv). Docker Compose qayta yig'ildi; web va worker ishga tushdi. Quyidagi natijalar ishga tushgan Docker API'dan olindi (HTTP 200). Har bir so'rovda natijalar ballari kamayish tartibida ekanligi ham tekshirildi.

`sample_documents/sinonim_sinovi.pdf` — 4 sahifali o'zbekcha namuna hujjat. Maosh bo'limida `ish haqi` iborasi yo'q, lekin maoshni hisoblash mazmuni bor. Haqiqiy API natijalari:

| So'rov | Eng yuqori natija hujjati | Sahifa | O'xshashlik |
|---|---|---:|---:|
| `Ish haqi qanday hisoblanadi?` | `sinonim_sinovi.pdf` | 2 | 82.68% |
| `Maoshni hisoblash tartibi` | `sinonim_sinovi.pdf` | 2 | 84.91% |
| `Har oy xodim qancha pul oladi?` | `sinonim_sinovi.pdf` | 2 | 83.72% |
| `Xodim yiliga necha kun dam oladi?` | `sinonim_sinovi.pdf` | 3 | 82.94% |
| `Ish vaqti va smena qanday belgilanadi?` | `sinonim_sinovi.pdf` | 4 | 84.97% |
| `Kunlik ish jadvali qaysi vaqtda belgilanadi?` | `sinonim_sinovi.pdf` | 4 | 87.59% |
| `Ta’til qachon olinadi?` | `sinonim_sinovi.pdf` | 3 | 83.88% |

Eng muhim parafraz namunasi: `Ish haqi qanday hisoblanadi?` so'rovi `sinonim_sinovi.pdf` faylidan `Maoshni hisoblash tartibi...` deb nomlangan 2-sahifani birinchi topdi. Ushbu PDF'ning hech bir sahifasida `ish haqi` iborasi yo'q; hujjat matni va sahifa natijasi alohida tekshirildi. Haqiqiy skrinshotlar quyida berilgan.

Foiz normallashtirilgan vektorlarning cosine similarity qiymatiga (sinonim qidiruvida asl va kengaytirilgan so'rov ballarining o'rtachasiga) teng; to'g'ri javob ehtimoli sifatida talqin qilinmaydi. Natijalar ko'rsatilgan foiz bo'yicha kamayish tartibida chiqadi.

### Skrinshotlar

Ikkala tasvir ham ishlayotgan Django saytidan Chrome headless orqali olingan:

![Ma'noQidiruv bosh sahifasi](screenshots/home.png)

![Namuna PDF bo'yicha haqiqiy qidiruv natijalari](screenshots/search-results.png)

![Maoshni hisoblash tartibi bo'yicha qidiruv](screenshots/salary-phrase.png)

![Har oylik to'lovni so'rash bo'yicha qidiruv](screenshots/monthly-payment.png)

![Yillik dam olish bo'yicha qidiruv](screenshots/annual-rest.png)

![Ish vaqti va smena bo'yicha qidiruv](screenshots/work-hours.png)

![Ta'til vaqti bo'yicha qidiruv](screenshots/leave-time.png)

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
sample_documents/        Namoyish PDF va parafraz sinov PDF'i
screenshots/             Haqiqiy UI skrinshotlari
vector_store/            Diskdagi FAISS indeksi va metadata
Dockerfile               Python web/worker tasviri
docker-compose.yml       web + worker + Redis
requirements.txt         Python bog'liqliklari
start.sh                 Docker'siz Linux ishga tushirish
```
