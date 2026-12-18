# 📚 BOOKzMA – کتابخانه مرجع ربات تلگرام

[![Python 3.12](https://img.shields.io/badge/Python-3.12-blue?logo=python&logoColor=white)](https://www.python.org/)
[![Docker](https://img.shields.io/badge/Docker-Compose-2496ED?logo=docker&logoColor=white)](https://docs.docker.com/compose/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.100+-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-16-4169E1?logo=postgresql&logoColor=white)](https://www.postgresql.org/)
[![Meilisearch](https://img.shields.io/badge/Meilisearch-v1.56-FF5A00?logo=meilisearch&logoColor=white)](https://www.meilisearch.com/)

> **ربات تلگرام برای ثبت مطالعهٔ روزانه، پیگیری استریک، یادآوری و مدیریت کتابخانهٔ شخصی.**

کتاب‌های در حال مطالعه را دستی اضافه کن، چند نوبت صفحه در روز ثبت کن و پیشرفتت را ببین. بخش زیادی از پروژه با **وایب کد** (Vibe Coding) ساخته شده است.

---

## 📋 فهرست مطالب

- [✨ ویژگی‌ها](#-ویژگی‌ها)
- [🛠 تکنولوژی‌ها](#-تکنولوژی‌ها)
- [📦 پیش‌نیازها](#-پیش‌نیازها)
- [🚀 شروع سریع (Docker)](#-شروع-سریع-docker)
- [⚙️ متغیرهای محیطی](#️-متغیرهای-محیطی)
- [🔌 API و مستندات](#-api-و-مستندات)
- [🌐 اتصال وب‌سایت (Telegram Web App)](#-اتصال-وب‌سایت-telegram-web-app)
- [🗄️ داده و Migration](#️-داده-و-migration)
- [💻 توسعهٔ محلی](#-توسعهٔ-محلی)
- [🧪 تست](#-تست)
- [🤝 مشارکت](#-مشارکت)
- [📄 لایسنس](#-لایسنس)

---

## ✨ ویژگی‌ها

- 📖 **کتابخانهٔ شخصی**: افزودن دستی کتاب‌های در حال مطالعه.
- 📅 **ثبت مطالعهٔ روزانه**: ثبت چند نوبت صفحه در روز.
- 🔥 **پیگیری استریک**: مشاهدهٔ روند مطالعه و حفظ انگیزه.
- ⏰ **یادآوری**: تنظیم و مدیریت یادآورهای مطالعه.
- 📊 **خلاصهٔ هفتگی**: گزارش پیشرفت هفتگی.
- 🔍 **جستجوی کتاب**: جستجو در کاتالوگ کتاب‌ها (با Meilisearch).
- 🤖 **ربات تلگرام**: تعامل کامل از طریق ربات.
- 🌐 **API مبتنی بر FastAPI**: قابلیت اتصال وب‌سایت و کلاینت‌های خارجی.

---

## 🛠 تکنولوژی‌ها

| حوزه | تکنولوژی |
|------|----------|
| زبان | Python 3.12 |
| فریمورک API | FastAPI |
| ORM | SQLAlchemy (Async) |
| دیتابیس | PostgreSQL |
| Migration | Alembic |
| جستجو | Meilisearch v1.56.1 |
| ربات | aiogram (Telegram Bot) |
| کانتینر | Docker & Docker Compose |
| تست | pytest |

---

## 📦 پیش‌نیازها

- **Docker** و **Docker Compose** (برای اجرای کانتینری)
- **Python 3.12** (برای توسعهٔ محلی)
- **Git** (برای کلون کردن مخزن)
- یک **ربات تلگرام** و توکن آن (`BOT_TOKEN`)

---

## 🚀 شروع سریع (Docker)

1. مخزن را کلون کنید:

```bash
git clone https://github.com/BIGzCOW/BOOKzMA.git
cd BOOKzMA
```

2. فایل محیطی را از نمونه کپی کنید:

```bash
cp .env.sample .env
```

3. مقادیر `BOT_TOKEN` و `POSTGRES_PASSWORD` را در فایل `.env` قرار دهید.

4. سرویس‌ها را اجرا کنید:

```bash
docker compose up -d --build
```

پس از اجرا، سرویس **FastAPI** روی پورت `8000` در دسترس است و مستند تعاملی API در مسیر `/docs` قرار دارد.

---

## ⚙️ متغیرهای محیطی

| متغیر | توضیح | الزامی |
|--------|--------|--------|
| `BOT_TOKEN` | توکن ربات تلگرام (از @BotFather) | ✅ |
| `POSTGRES_PASSWORD` | رمز عبور دیتابیس PostgreSQL | ✅ |
| `WEB_ORIGINS` | originهای مجاز وب‌سایت (با کاما جدا شوند) | ❌ |
| `MEILI_MASTER_KEY` | کلید اصلی Meilisearch (حداقل ۱۶ بایت) | ❌ (برای جستجو) |
| `MEILI_API_KEY` | کلید API محدود به ایندکس‌های کاتالوگ | ❌ (برای جستجو) |

> 🔐 **نکته امنیتی**: هرگز مقادیر حساس را در Git قرار ندهید. فایل `.env` در `.gitignore` قرار دارد.

---

## 🔌 API و مستندات

### Endpointهای نسخهٔ اول

| متد | مسیر | توضیح |
|------|-------|--------|
| `GET` | `/health` | بررسی سلامت سرویس |
| `GET` | `/api/v1/me` | دریافت اطلاعات کاربر |
| `PUT` | `/api/v1/me/timezone` | تنظیم منطقهٔ زمانی |
| `POST` | `/api/v1/me/read` | ثبت مطالعهٔ روزانه |
| `GET` | `/api/v1/me/weekly-summary` | خلاصهٔ هفتگی |
| `GET`, `POST`, `DELETE` | `/api/v1/me/reminders` | مدیریت یادآورها |

📘 **مستندات تعاملی**: پس از اجرا، به آدرس `http://localhost:8000/docs` مراجعه کنید.

---

## 🌐 اتصال وب‌سایت (Telegram Web App)

برای ورود از وب‌سایت:

1. `initData` دریافتی از Telegram Web App را به `POST /api/v1/auth/telegram` ارسال کنید.
2. پاسخ شامل یک **access token یک‌ساعته** است.
3. در درخواست‌های بعدی، توکن را در هدر زیر قرار دهید:

```http
Authorization: Bearer <ACCESS_TOKEN>
```

> ⚠️ شناسهٔ کاربر از دادهٔ امضاشدهٔ تلگرام استخراج می‌شود و API شناسهٔ دلخواه کاربر را نمی‌پذیرد.

### تنظیمات CORS

اگر وب‌سایت روی origin دیگری اجرا می‌شود، originهای مجاز را با جداکنندهٔ کاما در `WEB_ORIGINS` تنظیم کنید.

> 🔒 در محیط production از **HTTPS** استفاده کنید و `initData` را در مرورگر ذخیره نکنید. پس از دریافت access token، دادهٔ خام را دور بیندازید.

---

## 🗄️ داده و Migration

- migrationهای **Alembic** در شروع سرویس به‌صورت خودکار اجرا می‌شوند.
- پیش از deploy نسخهٔ جدید، از دیتابیس **backup** بگیرید.
- migrationها را روی دیتابیس production به‌صورت جداگانه و دستی اجرا **نکنید**.

---

## 💻 توسعهٔ محلی

برای توسعهٔ محلی (بدون Docker کامل):

1. مطمئن شوید **Python 3.12** نصب است.
2. محیط مجازی بسازید و فعال کنید:

```bash
python3.12 -m venv .venv
source .venv/bin/activate  # Linux/macOS
# .venv\Scripts\activate   # Windows
```

3. وابستگی‌ها را نصب کنید:

```bash
pip install -r requirements-dev.txt
```

4. فقط سرویس‌های داده (PostgreSQL و Meilisearch) را با Docker بالا بیاورید:

```bash
docker compose up -d db meilisearch
```

5. launcher توسعه را اجرا کنید:

```bash
PYTHONPATH=src python dev_run.py
```

📖 جزئیات بیشتر در [docs/LOCAL_DEV.md](docs/LOCAL_DEV.md) آمده است.

---

## 🧪 تست

```bash
ruff check . && pytest
```

> ✅ پیش از ارسال PR، حتماً lint و تست‌ها را اجرا کنید و خروجی واقعی آن‌ها را گزارش دهید.

---

## 🤝 مشارکت

از اینکه می‌خواهید به این پروژه کمک کنید سپاسگزاریم! لطفاً پیش از هر تغییر:

1. [AGENTS.md](AGENTS.md) و مستندات مرتبط در پوشهٔ `docs/` را بخوانید.
2. از [docs/WORKFLOW.md](docs/WORKFLOW.md) برای branch، تست محلی، PR، tag و deploy پیروی کنید.
3. تغییرات را روی یک branch جدا از `main` انجام دهید (هرگز مستقیم روی `main` کار نکنید).

### مراحل ارسال PR

```bash
git checkout main
git pull --ff-only origin main
git checkout -c docs/improve-readme
# ویرایش README.md
git add README.md
git commit -m "docs: improve README structure and add missing sections"
git push origin docs/improve-readme
```

سپس در GitHub یک **Pull Request** باز کنید و توضیح دهید چه تغییراتی اعمال شده است.

---

## 📄 لایسنس

لایسنس این پروژه در فایل `LICENSE` (در صورت وجود) مشخص شده است. در صورت نبود فایل لایسنس، با مالک مخزن تماس بگیرید.

---

## 🙏 تشکر

- از تمام افرادی که در توسعهٔ این پروژه مشارکت داشته‌اند.
- از جامعهٔ متن‌باز برای ابزارهای فوق‌العاده‌ای که استفاده شده است.

---

**ساخته شده با ❤️ برای دوستداران کتاب و مطالعه**
