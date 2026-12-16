from html import escape

from BOOKzMA.constants import (
    MAX_BOOK_NOTE_LENGTH,
    MAX_BOOK_PAGES,
    MAX_REMINDERS,
    MILESTONES,
    STREAK_LEADERBOARD_LIMIT,
)
from BOOKzMA.services.backup import BackupInfo
from BOOKzMA.services.badges import badge_label
from BOOKzMA.services.books import progress_percent
from BOOKzMA.services.catalog_text import strip_channel_handles
from BOOKzMA.utils import fa

MAX_STREAK_FREEZES = 3
MAX_MESBAK_FREEZES = 3
JOIN_GATE = (
    "برای استفاده از ربات باید عضو کانال‌های زیر باشی. "
    "این چنل‌ها <b>چنل‌های رسمی خودمون</b> هستن (نه اسپانسر یا تبلیغات). "
    "عضو که شدی دکمه «عضو شدم» رو بزن:"
)
JOIN_FIRST = "اول باید عضو کانال‌ها بشی 🙂"
NOT_JOINED = "هنوز عضو همه کانال‌ها نیستی 🙂"
JOINED = "عضویتت تایید شد ✅"

# --- New label system (action-first, max 20 chars, Persian-first) ---
# Per plan §6: all user-facing labels stored here as single source of truth
# Rules: verb+noun format, ≤20 chars incl emoji, no English developer terms, RTL

LOG_READING = "ثبت مطالعه"  # 📖
LIBRARY = "کتاب‌های من"  # 📚
SEARCH = "پیدا کردن کتاب"  # 🔎
INSIGHTS = "بینش‌ها"  # 📊
HOME_LABEL = "خانه"  # 🏠
BACK_LABEL = "بازگشت"  # 🔙
SETTINGS = "تنظیمات"  # ⚙️
BUDDY_INVITE = "دعوت رفیق"  # 👥
REMINDER_SET = "تذکیر تنظیم شد"  # ⏰
DELETE_LABEL = "حذف"  # ❌
EDIT_LABEL = "ویرایش"  # ✏️
SAVE_LABEL = "ذخیره"  # 💾
CANCEL_LABEL = "انصراف"  # ❌ or ❌ depending context
MORE_LABEL = "بیشتر"  # •••
TUTORIALS_LABEL = "آموزش‌ها"  # 📚
FREEZE_LABEL = "FREEZE"  # 🛡️  # when freeze applicable

# Legacy / existing labels kept for backward compatibility
# (updated to comply with new length/format rules where needed)

ADD_RESULT = {
    "ok": "یادآور اضافه شد ✅",
    "dup": "این ساعت رو قبلاً گذاشتی 🙂",
    "limit": "به سقف تعداد یادآورها رسیدی، اول یکی رو حذف کن.",
}
REMINDER_DELETED = "حذف شد 🗑"
BAD_TIME = "فرمت ساعت درست نیست 🤔 مثلاً <code>21:30</code> بفرست."
ALREADY_READ = "امروز رو قبلاً ثبت کردی ✅"
BOOK_ASK_TITLE = "📚 اسم کتاب رو بفرست."
BOOK_BAD_TITLE = "اسم کتاب معتبر نیست؛ یک نام کوتاه‌تر و غیرخالی بفرست."
BOOK_ASK_AUTHOR = "اسم نویسنده رو بفرست یا دکمهٔ «رد کردن» رو بزن."
BOOK_BAD_AUTHOR = "اسم نویسنده معتبر نیست؛ یک نام کوتاه‌تر بفرست یا از دکمهٔ رد کردن استفاده کن."
BOOK_ASK_TOTAL_PAGES = "کتاب در مجموع چند صفحه داره؟ فقط یک عدد مثبت بفرست."
BOOK_BAD_TOTAL_PAGES = f"تعداد کل صفحات باید عددی بین ۱ تا {fa(MAX_BOOK_PAGES)} باشه."
BOOK_BAD_PAGES = f"تعداد صفحات باید عددی بین ۱ تا {fa(MAX_BOOK_PAGES)} باشه."
BOOK_FLOW_LOST = "این مرحله با راه‌اندازی دوبارهٔ ربات بسته شده؛ از کتابخانه دوباره شروع کن."
BOOK_NOT_FOUND = "این کتاب پیدا نشد یا به کتابخانه تو تعلق نداره."
BOOK_NOT_READABLE = "برای این کتاب نمی‌شه مطالعهٔ جدید ثبت کرد."
BOOK_PAGE_COUNT_MISSING = "اول تعداد کل صفحه‌های این کتاب رو مشخص کن."
BOOK_PAGES_DUPLICATE = "این پیام قبلاً ثبت شده و دوباره شمرده نشد."
BOOK_STREAK_ALREADY_RECORDED = "مطالعهٔ امروزت قبلاً برای استریک ثبت شده بود."
BOOK_ARCHIVED = "کتاب آرشیو شد و سابقه‌اش محفوظ موند."
BOOK_RESTORED = "کتاب به کتابخانه برگشت."
BOOK_PRIVATE_ONLY = (
    "برای حفظ حریم خصوصی، کتابخانه و جست‌وجوی کتاب رو در گفت‌وگوی خصوصی با ربات باز کن."
)
CATALOG_ASK_QUERY = "اسم کتاب یا بخشی از توضیحش رو بفرست تا در کتاب‌های کانال بگردم."
CATALOG_BAD_QUERY = "عبارت جست‌وجو معتبر نیست؛ دست‌کم دو حرف بفرست."
CATALOG_NOT_CONFIGURED = "جست‌وجوی کتاب‌های کانال فعلاً در دسترس نیست."
CATALOG_NO_RESULTS = "کتابی با این عبارت پیدا نکردم."
CATALOG_SEARCH_FAILED = "الان جست‌وجو انجام نشد؛ کمی بعد دوباره امتحان کن."
CATALOG_BOOK_MISSING = "این فایل دیگه در فهرست کتاب‌ها نیست."
CATALOG_BOOK_ADDED = "کتاب به کتابخانه‌ات اضافه شد. هر وقت خواستی تعداد صفحه‌هاش رو تعیین کن."
CATALOG_BOOK_EXISTS = "این کتاب از قبل در کتابخانه‌ات هست."
CATALOG_BOOK_ADD_FAILED = "افزودن کتاب انجام نشد؛ دوباره امتحان کن."
CATALOG_FILE_FAILED = "فعلاً نتونستم فایل رو از کانال کپی کنم؛ پست کانال رو ببین."
BOOK_ASK_PAGE_COUNT_LATER = "هر وقت آماده‌ای، تعداد کل صفحه‌های کتاب رو بفرست."
BOOK_PAGE_COUNT_UNDER_PROGRESS = "تعداد کل صفحه‌ها نمی‌تونه از صفحه‌هایی که قبلاً خوندی کمتر باشه."
BOOK_PAGE_COUNT_ALREADY_SET = "تعداد صفحه‌های این کتاب قبلاً ثبت شده."
BOOK_ASK_NOTE = "یادداشت یا توضیحت رو در یک پیام بفرست؛ حداکثر ۳۵۰۰ نویسه."
BOOK_BAD_NOTE = f"یادداشت باید بین ۱ تا {fa(MAX_BOOK_NOTE_LENGTH)} نویسه باشه."
BOOK_NOTE_SAVED = "یادداشت کتاب ذخیره شد."
BOOK_NOTE_CLEARED = "یادداشت پاک شد؛ خود کتاب و سابقه‌اش دست‌نخورده موند."

ACCOUNT_DELETE_WARN = (
    "🗑 <b>حذف حساب</b>\n\n"
    "با حذف حساب، همه‌چیز برای همیشه پاک می‌شه:\n"
    "• استریک و رکوردت\n"
    "• فریزها و روزهای مطالعه\n"
    "• یادآورها و حضورت در لیدربورد\n"
    "• کتاب‌ها و سابقهٔ صفحات مطالعه‌شده\n\n"
    "این کار برگشت‌پذیر نیست. فقط این نکته رو بدون که اطلاعات ممکنه تا وقتی بکاپ‌های قدیمی "
    "پاک بشن، توی همون بکاپ‌ها بمونن.\n\n"
    "مطمئنی ادامه بدی؟"
)
ACCOUNT_DELETE_WHY = "قبل از حذف، بگو چرا می‌خوای بری؟ راستش برای بهتر شدن ربات بهش نیاز داریم 🌱"
ACCOUNT_DELETE_TYPE = (
    "قراره همه‌چیز پاک بشه. اگه هنوز مطمئنی، برای تأیید کلمهٔ <code>حذف</code> رو بنویس و بفرست."
)
ACCOUNT_DELETE_BAD_WORD = (
    "کلمهٔ تأیید درست نیست. فقط کافیه <code>حذف</code> رو بنویسی، یا با دکمهٔ پایین منصرف شو."
)
ACCOUNT_DELETE_FINAL = "آخرین قدم! با زدن دکمهٔ زیر، حسابت و تمام داده‌هات بدون راه برگشت پاک می‌شه."
ACCOUNT_DELETED_DONE = (
    "حسابت همراه با همهٔ داده‌هاش پاک شد. 🌙\nامیدواریم دوباره ببینیمت؛ هر وقت خواستی برگرد."
)
ACCOUNT_DELETE_CANCELLED = "باشه، حذف لغو شد. خوشحالیم که هنوز اینجایی 🙂"
# پیام خنثی برای کاربر سنگ‌قبری؛ نباید به وجود حساب قبلی اشاره کند
ACCOUNT_DELETED_NOTICE = "برای شروع، دکمهٔ زیر رو بزن 👋"
ACCOUNT_RESTORED = "شروع شد! 📚"
INVALID_ACTION = "این دکمه دیگه معتبر نیست. دوباره امتحان کن 🙏"
RATE_LIMITED = "آروم‌تر 🙂 چند لحظه صبر کن و بعد دوباره امتحان کن."

BACKUP_NONE = "هنوز هیچ بکاپی ثبت نشده. با دکمهٔ «بکاپ جدید» یکی بگیر."
BACKUP_MENU_TITLE = "💾 <b>بکاپ دیتابیس</b>\n"
RESTORE_WORD = "بازیابی"


def _fa_size(size_bytes: int) -> str:
    if size_bytes >= 1024 * 1024:
        return f"{fa(round(size_bytes / 1024 / 1024))} مگابایت"
    return f"{fa(max(1, round(size_bytes / 1024)))} کیلوبایت"


def backup_status(backups: list[BackupInfo]) -> str:
    if not backups:
        return BACKUP_MENU_TITLE + "\n" + BACKUP_NONE
    newest = backups[0]
    lines = [
        BACKUP_MENU_TITLE,
        f"آخرین بکاپ: <code>{newest.name}</code>",
        f"حجم: {_fa_size(newest.size_bytes)}",
        f"تعداد بکاپ‌های محلی: {fa(len(backups))}",
    ]
    return "\n".join(lines)


def backup_list(backups: list[BackupInfo]) -> str:
    lines = [BACKUP_MENU_TITLE, "بکاپ‌های موجود:", ""]
    for info in backups:
        lines.append(f"• <code>{info.name}</code> ({_fa_size(info.size_bytes)})")
    lines.append("")
    lines.append("برای بازگردانی، یکی رو انتخاب کن.")
    return "\n".join(lines)


def restore_warn(name: str) -> str:
    return (
        f"♻️ <b>بازگردانی از بکاپ</b>\n\n"
        f"فایل: <code>{name}</code>\n\n"
        "⚠️ با این کار <b>همهٔ داده‌های فعلی</b> (استریک‌ها، مطالعه‌ها، یادآورها و حساب‌های جدید) "
        "با محتوای همین بکاپ جایگزین می‌شن و برنمی‌گردن.\n\n"
        "اگه مطمئنی، اول با «بکاپ جدید» از وضعیت الان نسخه بگیر، بعد ادامه بده."
    )


RESTORE_CONFIRM = (
    "برای تأیید بازگردانی، کلمهٔ <code>بازیابی</code> رو بنویس و بفرست.\n"
    "با دکمهٔ پایین می‌تونی منصرف شی."
)
RESTORE_BAD_WORD = "کلمهٔ تأیید درست نبود. فقط کافیه <code>بازیابی</code> رو بنویسی، یا منصرف شی."
RESTORE_RUNNING = "⏳ در حال بازگردانی… ممکنه چند ثانیه طول بکشه."
RESTORE_DONE = (
    "✅ بازگردانی انجام شد.\n\n"
    "برای اعمال کامل، روی سرور <code>docker compose restart bot</code> رو اجرا کن."
)
BACKUP_RUNNING = "⏳ در حال گرفتن بکاپ…"
BACKUP_FAILED = "❌ گرفتن بکاپ ناموفق بود. جزئیات در لاگ سرور."
RESTORE_FAILED = "❌ بازگردانی ناموفق بود. جزئیات در لاگ سرور."


def backup_done(name: str, size_bytes: int, path: str) -> str:
    return (
        f"✅ بکاپ گرفته شد: <code>{escape(name)}</code>\n"
        f"حجم: {_fa_size(size_bytes)}\n"
        f"مسیر برنامه: <code>{escape(path)}</code>"
    )


def admin_backup_hint() -> str:
    return "بکاپ روزانهٔ خودکار ساعت ۳:۳۰ با cron سرور انجام می‌شه؛ این بخش برای کار دستیه."


ONBOARDING_WELCOME = (
    "سلام! 👋 به BOOKzMA خوش اومدی.\n\n"
    "۱. روزی که خوندی، با یک دکمه ثبت کن.\n"
    "۲. پیشرفت و استریکت رو ببین.\n"
    "۳. می‌خوای کتاب جدید پیدا کنی؟ «پیدا کردن کتاب» رو بزن.\n\n"
    "برای شروع، اولین یادآور رو انتخاب کن یا رد کن:"
)
MAIN_MENU_HINT = "از پایین، کار موردنظرت رو انتخاب کن."
MORE_MENU = "از اینجا به خلاصه، لیدربورد و راه‌های ارتباطی می‌رسی."
PROFILE_SETTINGS_MENU = "تنظیمات پروفایل و برنامهٔ روزانه‌ات رو از اینجا مدیریت کن."
ONBOARDING_DONE = "یادآورت فعاله ⏰ حالا هر روز سر وقت بهت یادآوری می‌کنم."
ONBOARDING_SKIPPED = "باشه! هر وقت خواستی از «پروفایل» و «تنظیمات» یادآور بذار ⏰"
WELCOME_BACK = "چه خوب که برگشتی! 👋\nهر چقدر هم غیبت شد، مهم نیست؛ از همین امروز دوباره شروع کنیم."
COMEBACK_BROKEN = (
    "😌 استریک {days} روزه‌ات تموم شد؛ اتفاق می‌افده. ولی از دست نرفته:\n"
    "۳ روز پشت‌سرهم بخون تا نصفش پس بگیری 💪"
)
COMEBACK_PROGRESS = "🔁 روز {done} از ۳ برای پس‌گرفتن استریک. ادامه بده!"
COMEBACK_RESTORED = "🎉 آفرین! {added} روز به استریکت برگشت؛ الان {total} روزه‌ای."
RISK_ALERT = (
    "⚠️ <b>استریکت در خطره!</b>\nامروز هنوز نخوندی. همین یه مطالعهٔ کوچیک هم روزت رو نجات می‌ده."
)
BUDDY_INTRO = (
    "🤝 <b>رفیق مطالعه</b>\n\n"
    "می‌تونی دوست خودت رو دعوت کنی یا برای پیدا کردن رفیق ناشناس وارد صف بشی.\n"
    "با هم به همدیگه تلنگر ملایم می‌زنید که امروز بخونید.\n\n"
    "• رفیقت نام نمایشی، وضعیت مطالعهٔ امروز و استریکت رو می‌بینه\n"
    "• هر وقت بخوای می‌تونی هم‌یاری رو تمام کنی\n"
    "• تلنگر حداکثر روزی یک‌باره\n\n"
    "آماده‌ای؟"
)
BUDDY_INVITE_READY = (
    "لینک یک‌بارمصرفت آماده است؛ تا ۷ روز اعتبار دارد:\n<code>{link}</code>\n\n"
    "فقط کسی که این لینک را برایش می‌فرستی می‌تواند رفیقت شود."
)
BUDDY_INVITE_ACCEPTED = "🤝 دعوت {name} رو پذیرفتی؛ از «رفیق مطالعه» می‌تونی وضعیتش رو ببینی."
BUDDY_INVITE_PEER_ACCEPTED = "🤝 {name} دعوتت رو پذیرفت و رفیق مطالعه‌ات شد."
BUDDY_INVITE_ALREADY_FRIENDS = "شما از قبل رفیق مطالعهٔ هم هستین 🤝"
BUDDY_INVITE_BUSY = (
    "برای پذیرفتن دعوت، هیچ‌کدام نباید توی صف ناشناس باشین. "
    "لینک هنوز مصرف نشده و بعداً می‌تونی دوباره امتحان کنی."
)
BUDDY_INVITE_UNAVAILABLE = "این لینک معتبر نیست، منقضی شده یا قبلاً استفاده شده."
BUDDY_ALREADY_QUEUED = "اول از صف ناشناس خارج شو، بعد می‌تونی لینک دعوت بسازی."
BUDDY_WAITING = (
    "دنبال رفیق می‌گردیم... 🔍\nبه‌محض پیدا شدن، خبرت می‌کنم. این صفحه رو می‌تونی هر وقت ببینی."
)
BUDDY_LEFT_QUEUE = "انتظار لغو شد."
BUDDY_MATCHED_SELF = "🤝 رفیقت پیدا شد: <b>{name}</b>! از «🤝 رفیق مطالعه» وضعیتش رو دنبال کن."
BUDDY_MATCHED_PEER = "🤝 رفیق جدید پیدا شد: <b>{name}</b>! از «🤝 رفیق مطالعه» شروع کن."
NUDGE_PUSH = "🔔 <b>{name}</b> بهت تلنگر زد: یه گوشه بشین و یه کم بخون!"
BUDDY_NUDGE_SENT = "تلنگر رفت 🔔"
BUDDY_NUDGE_LIMIT = "امروز یه تلنگر زدی؛ فردا دوباره 🙂"
BUDDY_ALREADY_READ = "رفیقت امروز مطالعه‌ش رو ثبت کرده؛ تلنگر براش نفرستادم ✅"
BUDDY_NUDGE_PROMPT = "امروز خوندی 👏 دوست داری به رفیق‌هایی که هنوز نخوندن تلنگر بزنی؟"
MESBAK_BUDDY_NUDGE_PROMPT = (
    "آفرین، سهمیهٔ امروز مسباکت کامل شد 👏 "
    "دوست داری به رفیق‌های مسباکت که هنوز کامل نکردن تلنگر بزنی؟"
)
MESBAK_BUDDY_NUDGE_DISMISSED = "باشه؛ هر وقت خواستی از فهرست رفیق‌های مسباک تلنگر بزن."
MESBAK_MENU_HINT = "بخش‌های اصلی مسباک از منوی پایین در دسترس‌اند."
MESBAK_SETTINGS_TITLE = (
    "⚙️ <b>تنظیمات مسباک</b>\n\nهدف و زمان‌های یادآوری را از دکمه‌های همین صفحه تغییر بده."
)
BUDDY_ENDED = "هم‌یاری تمام شد. بدون دلخوری؛ هر وقت خواستی دوباره می‌تونی رفیق پیدا کنی 👋"


def buddy_screen(name: str, streak: int, read_today: bool) -> str:
    if read_today:
        status = "✅ امروز ثبت کرده؛ برای ادامه، کتابت را انتخاب کن."
    elif streak:
        status = f"⏳ ثبت امروز باقی مانده؛ استریکت {fa(streak)} روزه است."
    else:
        status = "⏳ هنوز امروز نخونده؛ اولین ثبت را همین حالا انجام بده."
    return (
        f"🤝 <b>رفیقت: {name}</b>\n\n"
        f"🔥 استریک: {fa(streak)} روز\n"
        f"{status}\n\n"
        "اگه دیر کرد، یه تلنگر دوستانه بزن."
    )


def buddy_overview(names: list[str], queued: bool) -> str:
    if names:
        friends = "\n".join(
            f"{fa(index)}. <b>{buddy_name(name)}</b>" for index, name in enumerate(names, 1)
        )
        text = f"🤝 <b>رفیق‌های مطالعه‌ات</b>\n\n{friends}"
    else:
        text = "🤝 هنوز رفیق مطالعه‌ای نداری."
    if queued:
        text += "\n\n🔍 توی صف پیدا کردن رفیق ناشناس هستی."
    return text


def buddy_name(display_name: str | None) -> str:
    from html import escape

    return escape((display_name or "کتاب‌خوان").replace("\n", " ").strip() or "کتاب‌خوان")


def buddy_button_name(display_name: str | None) -> str:
    name = (display_name or "کتاب‌خوان").replace("\n", " ").strip() or "کتاب‌خوان"
    return name[:40]


def buddy_nudge_summary(sent: int, already_read: int, already_nudged: int, failed: int) -> str:
    if not sent and not already_read and not already_nudged and not failed:
        return "امروز موردی برای تلنگر نبود."
    parts = []
    if sent:
        parts.append(f"به {fa(sent)} نفر تلنگر رفت")
    if already_read:
        parts.append(f"{fa(already_read)} نفر امروز خوانده بودند")
    if already_nudged:
        parts.append(f"به {fa(already_nudged)} نفر امروز قبلاً تلنگر زده بودی")
    if failed:
        parts.append(f"ارسال به {fa(failed)} نفر انجام نشد")
    return "؛ ".join(parts) + "."


def home(
    streak: int,
    best: int,
    strip: str,
    read_today: bool,
    freeze_balance: int,
    mesbak_streak: int | None = None,
    mesbak_freeze_balance: int = 0,
    reading_books: tuple[tuple[str, int, int], ...] | None = None,
) -> str:
    if streak:
        streak_line = f"🔥 <b>{fa(streak)}</b> روز پشت‌سرهم"
    else:
        streak_line = "🔥 هنوز استریکی نداری"

    if read_today:
        status = "✅ امروز ثبت کرده؛ برای ادامه، کتابت را انتخاب کن."
    elif streak:
        status = f"⏳ ثبت امروز باقی مانده؛ استریکت {fa(streak)} روزه است."
    else:
        status = "⏳ امروز هنوز نخوندی؛ اولین ثبت را همین حالا انجام بده."

    result = (
        "🏠 <b>خانه</b>\n\n"
        f"{streak_line}\n"
        f"🏆 رکورد: {fa(best)} روز\n\n"
        f"🛡️ فریز استریک: {fa(freeze_balance)} از {fa(MAX_STREAK_FREEZES)}\n\n"
        "۷ روز اخیر (آخری = امروز):\n"
        f"{strip}\n\n"
        f"{status}"
    )
    if reading_books is not None:
        if reading_books:
            result += "\n\n📖 <b>کتاب‌های در حال خواندن</b>"
            result += "\n" + "\n".join(
                f"• {escape(title[:56])}: {fa(pages)} از {fa(total)} صفحه"
                for title, pages, total in reading_books[:3]
            )
            if len(reading_books) > 3:
                result += "\nبرای دیدن بقیه، کتاب‌های من رو باز کن."
        else:
            result += "\n\nبرای ثبت پیشرفت، از «کتاب‌های من» یک کتاب را شروع کن."
    if mesbak_streak is not None:
        result += (
            f"\n\n🪥 استریک مسباک: {fa(mesbak_streak)} روز"
            f"\n🛡️ فریز مسباک: {fa(mesbak_freeze_balance)}/{fa(MAX_MESBAK_FREEZES)}"
        )
    return result


def bookshelf(
    active: int,
    visible: int,
    *,
    archived: bool = False,
    finished: int = 0,
    planned: int = 0,
    unstarted: int = 0,
    archived_count: int = 0,
    total_count: int | None = None,
    reading_titles: tuple[str, ...] = (),
    page: int = 1,
    page_count: int = 1,
) -> str:
    if visible == 0:
        body = "هنوز کتابی آرشیو نکردی." if archived else "هنوز کتابی به کتابخانه‌ات اضافه نکردی."
    else:
        body = "برای دیدن جزئیات یا ثبت مطالعه، یک کتاب رو انتخاب کن."
    title = "🗄 <b>آرشیو کتاب‌ها</b>" if archived else "📚 <b>کتابخانه من</b>"
    total_count = visible + archived_count if total_count is None else total_count
    lines = [title, ""]
    if archived:
        lines.extend([f"کتاب‌های آرشیوشده: {fa(visible)}", f"کل کتاب‌ها: {fa(total_count)}"])
    else:
        lines.extend(
            [
                f"در حال مطالعه (حداقل ۱ صفحه): {fa(active)}",
                f"تمام‌شده: {fa(finished)}",
                f"برنامه‌ریزی‌شده: {fa(planned)}",
                f"شروع‌نشده: {fa(unstarted)}",
                f"آرشیوشده: {fa(archived_count)}",
                f"کل کتاب‌ها: {fa(total_count)}",
            ]
        )
        if reading_titles:
            lines.extend(["", "📖 کتاب‌های شروع‌شده:"])
            lines.extend(f"• {escape(name[:48])}" for name in reading_titles)
            remaining = active - len(reading_titles)
            if remaining > 0:
                lines.append(f"و {fa(remaining)} کتاب دیگر")
    if page_count > 1:
        lines.extend(["", f"صفحه {fa(page)} از {fa(page_count)}"])
    lines.extend(["", body])
    return "\n".join(lines)


def catalog_results(
    query: str,
    first: int,
    last: int,
    items: list[tuple[str, str | None, str | None, str | None, int | None]] | None = None,
    *,
    separator: str | None = None,
) -> str:
    lines = [
        f"🔎 نتایج جست‌وجو برای <b>{escape(query)}</b>",
        f"نتیجه‌های {fa(first)} تا {fa(last)} · برای جزئیات، عنوان را انتخاب کن.",
    ]
    blocks: list[str] = []
    for index, (file_name, caption, _media_type, mime_type, file_size) in enumerate(
        items or [], first
    ):
        clean_name = strip_channel_handles(file_name or "فایل بدون نام")
        title = clean_name[:96].rstrip()
        if len(clean_name) > 96:
            title += "…"
        details = []
        mime_label = _format_mime_label(mime_type)
        if mime_label:
            details.append(mime_label)
        size_label = _format_file_size(file_size)
        if size_label:
            details.append(size_label)
        detail_line = f" · {' · '.join(details)}" if details else ""
        preview = " ".join(strip_channel_handles(caption).split()) if caption else ""
        preview_line = f"\n  {escape(preview[:96])}" if preview else ""
        if preview and len(preview) > 96:
            preview_line = f"\n  {escape(preview[:96])}…"
        blocks.append(
            f"<b>{fa(index)}. {escape(title or 'فایل بدون نام')}</b>{detail_line}{preview_line}"
        )
    if not blocks:
        return "\n\n".join(lines)
    joiner = f"\n{separator}\n" if separator else "\n\n"
    return "\n\n".join(lines) + "\n\n" + joiner.join(blocks)


def book_added(title: str, total_pages: int) -> str:
    return f"کتاب اضافه شد ✅\n\n📖 <b>{escape(title)}</b>\nتعداد صفحات: {fa(total_pages)}"


def _format_file_size(size_bytes: int | None) -> str:
    if size_bytes is None:
        return ""
    if size_bytes >= 1024 * 1024:
        size_mb = size_bytes / (1024 * 1024)
        readable_size = f"{size_mb:.1f}".rstrip("0").rstrip(".")
        return f"حجم: {fa(readable_size)} مگابایت"
    return f"حجم: {fa(max(1, round(size_bytes / 1024)))} کیلوبایت"


def _format_mime_label(mime_type: str | None) -> str:
    if not mime_type:
        return ""
    normalized = mime_type.strip().lower()
    if "/" in normalized:
        _, ext = normalized.split("/", 1)
    else:
        ext = normalized
    label = ext.strip() or "file"
    return f"فرمت: {escape(label)}"


def catalog_result(
    file_name: str,
    caption_preview: str | None,
    file_size: int | None,
    mime_type: str | None,
) -> str:
    details: list[str] = []
    mime_label = _format_mime_label(mime_type)
    if mime_label:
        details.append(mime_label)
    size_label = _format_file_size(file_size)
    if size_label:
        details.append(size_label)
    detail_line = f"\n{' · '.join(details)}" if details else ""
    clean_name = strip_channel_handles(file_name or "فایل بدون نام")
    clean_caption = strip_channel_handles(caption_preview)
    caption_line = f"\n\n{escape(clean_caption)}" if clean_caption else ""
    return f"📚 <b>{escape(clean_name or 'فایل بدون نام')}</b>{detail_line}{caption_line}"


def book_detail(
    title: str,
    author: str | None,
    pages_read: int,
    total_pages: int | None,
    status: str,
) -> str:
    title = strip_channel_handles(title)
    author_line = f"✍️ {escape(author)}\n" if author else ""
    status_label = {
        "planned": "می‌خواهم بخوانم",
        "reading": "در حال مطالعه",
        "finished": "تمام‌شده",
        "archived": "آرشیوشده",
    }.get(status, "در حال مطالعه")
    if total_pages is None:
        return (
            f"📖 <b>{escape(title)}</b>\n"
            f"{author_line}"
            f"وضعیت: {status_label}\n\n"
            "تعداد صفحه‌ها هنوز ثبت نشده. برای شروع مطالعه، تعداد کل صفحه‌ها را تعیین کن."
        )
    remaining = max(0, total_pages - pages_read)
    return (
        f"📖 <b>{escape(title)}</b>\n"
        f"{author_line}"
        f"وضعیت: {status_label}\n\n"
        f"پیشرفت: {fa(pages_read)} از {fa(total_pages)} صفحه "
        f"({fa(progress_percent(pages_read, total_pages))}٪)\n"
        f"باقی‌مانده: {fa(remaining)} صفحه"
    )


def book_note(title: str, note: str | None) -> str:
    clean_title = strip_channel_handles(title)
    content = f"\n\n{escape(note)}" if note else "\n\nهنوز یادداشتی برای این کتاب ننوشتی."
    return f"📝 <b>یادداشت {escape(clean_title)}</b>{content}"


def book_ask_pages(title: str, remaining: int) -> str:
    title = strip_channel_handles(title)
    return f"امروز چند صفحه از <b>{escape(title)}</b> خوندی؟\nصفحات باقی‌مانده: {fa(remaining)}"


def book_pages_over(remaining: int) -> str:
    return f"این تعداد از صفحات باقی‌مانده بیشتره؛ حداکثر {fa(remaining)} صفحه وارد کن."


def pages_logged(
    title: str,
    added: int,
    pages_read: int,
    total_pages: int,
    finished: bool,
    reading_message: str,
) -> str:
    title = strip_channel_handles(title)
    finish_line = "\n🎉 کتاب رو تموم کردی!" if finished else ""
    return (
        f"برای <b>{escape(title)}</b>، {fa(added)} صفحه ثبت شد ✅\n"
        f"پیشرفت: {fa(pages_read)} از {fa(total_pages)} صفحه "
        f"({fa(progress_percent(pages_read, total_pages))}٪)"
        f"{finish_line}\n\n{reading_message}"
    )


def book_archive_confirm(title: str) -> str:
    title = strip_channel_handles(title)
    return f"کتاب <b>{escape(title)}</b> آرشیو بشه؟\n\n"


def comeback_line(change, total_streak: int) -> str | None:
    if change is None:
        return None
    if change.bonus_added:
        return COMEBACK_RESTORED.format(added=fa(change.bonus_added), total=fa(total_streak))
    if change.broken_days:
        return COMEBACK_BROKEN.format(days=fa(change.broken_days))
    if change.progress_done:
        return COMEBACK_PROGRESS.format(done=fa(change.progress_done))
    return None


def badge_toast(codes: list[str]) -> str | None:
    if not codes:
        return None
    labels = " · ".join(badge_label(code) for code in codes)
    return f"🏅 نشان جدید گرفتی: {labels}"


def read_toast(
    streak: int,
    created: bool,
    freeze_used: bool = False,
    freeze_earned: bool = False,
    freeze_balance: int = 0,
    comeback: str | None = None,
    badges: list[str] | None = None,
) -> str:
    if not created:
        return ALREADY_READ
    if streak in MILESTONES:
        message = f"🎉 {fa(streak)} روز پشت‌سرهم! عالیه 🔥"
    elif streak == 1:
        message = "شروع خوبیه! استریک ۱ روزه 🔥"
    else:
        message = f"🔥 {fa(streak)} روز پشت‌سرهم، ادامه بده"
    if freeze_used:
        message += "\n🛡️ فریزت دیروز رو پوشش داد و استریکت حفظ شد."
    if freeze_earned:
        message += (
            f"\n🎁 یک فریز جایزه گرفتی؛ موجودی: {fa(freeze_balance)}/{fa(MAX_STREAK_FREEZES)}"
        )
    if comeback:
        message += f"\n{comeback}"
    badge_line = badge_toast(badges or [])
    if badge_line:
        message += f"\n{badge_line}"
    return message


def reminders(times: list[str], tz_label: str) -> str:
    listing = "\n".join(f"• {t}" for t in times) if times else "هنوز یادآوری نداری."
    return (
        "⏰ <b>یادآورها</b>\n\n"
        f"هر روز سر این ساعت‌ها بهت پیام می‌دم (به وقت {tz_label}):\n\n"
        f"{listing}\n\n"
        f"حداکثر {fa(MAX_REMINDERS)} تا یادآور می‌تونی داشته باشی."
    )


def custom_time() -> str:
    return (
        "ساعت دلخواهت رو بفرست، مثلاً <code>21:30</code> یا <code>۷:۴۵</code>.\n"
        "(ساعت ۲۴ ساعته و به وقت منطقه زمانی خودت)"
    )


def timezone(tz_label: str) -> str:
    return f"🌍 <b>منطقه زمانی</b>\n\nالان: {tz_label}\nیادآورها و «امروز» بر اساس همین حساب می‌شن."


def weekly_summary(days_read: int, streak: int, best: int, freeze_balance: int) -> str:
    return (
        "📊 <b>خلاصهٔ ۷ روز اخیر</b>\n\n"
        f"📚 روزهای مطالعه: {fa(days_read)} از ۷\n"
        f"🔥 استریک فعلی: {fa(streak)} روز\n"
        f"🏆 بهترین استریک: {fa(best)} روز\n"
        f"🛡️ فریزهای موجود: {fa(freeze_balance)}/{fa(MAX_STREAK_FREEZES)}"
    )


def profile(
    streak: int,
    best: int,
    freeze_balance: int,
    opted_out: bool,
    badges: list[str],
    mesbak_streak: int | None = None,
    mesbak_freeze_balance: int = 0,
) -> str:
    participation = "خاموش" if opted_out else "روشن"
    if badges:
        badges_line = " · ".join(badge_label(code) for code in badges)
    else:
        badges_line = "هنوز نشانی نداری؛ اولین مطالعه اولین نشانته ⭐"
    result = (
        "👤 <b>پروفایل من</b>\n\n"
        f"🔥 استریک فعلی: {fa(streak)} روز\n"
        f"🏆 بهترین استریک: {fa(best)} روز\n"
        f"🛡️ فریزهای موجود: {fa(freeze_balance)}/{fa(MAX_STREAK_FREEZES)}\n"
        f"🏅 حضور در لیدربورد: {participation}\n\n"
        f"🎖 نشان‌ها: {badges_line}"
    )
    if mesbak_streak is not None:
        result += (
            f"\n🪥 استریک مسباک: {fa(mesbak_streak)} روز"
            f"\n🛡️ فریز مسباک: {fa(mesbak_freeze_balance)}/{fa(MAX_MESBAK_FREEZES)}"
        )
    return result


def streak_leaderboard(scores: list[tuple[int, str]]) -> str:
    if not scores:
        return "🏅 <b>لیدربورد استریک</b>\n\nهنوز استریکی برای نمایش نیست."
    lines = ["🏅 <b>لیدربورد استریک</b>"]
    for rank, (streak, display_name) in enumerate(scores[:STREAK_LEADERBOARD_LIMIT], 1):
        lines.append(f"{fa(rank)}. {escape(display_name)} · {fa(streak)} روز")
    return "\n".join(lines)


def insights_menu(displayed_streak: int, longest_streak: int, freeze_balance: int) -> str:
    return (
        "📊 <b>بینش مطالعه</b>\n\n"
        f"🔥 استریک فعلی: {fa(displayed_streak)} روز\n"
        f"🏆 بهترین استریک: {fa(longest_streak)} روز\n"
        f"🛡️ فریزهای موجود: {fa(freeze_balance)}\n\n"
        "کارت این هفته رو به‌صورت عکس ببین یا ارسال خودکارش رو تنظیم کن."
    )


def insights_weekly_caption() -> str:
    return "📊 خلاصه هفتگی مطالعه."


def insights_fallback_weekly() -> str:
    return (
        "⚠️ نتونستم عکس بسازم (شاید سقف روزانه تکمیل شده یا خطایی پیش اومده).\n"
        "خلاصهٔ متنی هفته رو می‌تونی از منوی «خلاصهٔ هفتگی» ببینی."
    )


def insights_heatmap_coming_soon() -> str:
    return "🔥 نقشه حرارتی سال در حال توسعه‌ست. به‌زودی اضافه می‌شه!"


def insights_wrapped_coming_soon() -> str:
    return "🎁 خلاصه سال (Wrapped) در حال توسعه‌ست. به‌زودی اضافه می‌شه!"


def insights_invalid_week() -> str:
    return "تاریخ هفته معتبر نیست؛ فقط هفته‌های گذشته تا یک سال اخیر رو انتخاب کن."


def weekly_summary_prompt() -> str:
    return (
        "📊 <b>خلاصه هفتگی</b>\n\n"
        "هفته که گذشت تموم شد؛ خلاصه‌ی مطالعه‌ت این هفته اینجاست. "
        "روی دکمه زیر بزن تا کارت رو ببینی:"
    )


def weekly_summary_opt_out_confirm(opt_out: bool) -> str:
    if opt_out:
        return "✅ خلاصه هفتگی غیرفعال شد. دیگه هر شنبه پیام نمی‌گیری."
    return "✅ خلاصه هفتگی فعال شد. هر شنبه ساعت ۹ صبح کارت هفته برات میاد."


def support() -> str:
    return (
        "💬 <b>پشتیبانی و ارتباط</b>\n\nبرای گزارش مشکل، پیشنهاد یا انتقاد، پیام پشتیبانی بفرست. "
    )


SUPPORT_ASK_MESSAGE = "پیام یا فایل موردنظرت رو بفرست؛ به مدیران پشتیبانی می‌رسه."
SUPPORT_ASK_REPLY = "پاسخت رو بفرست؛ متن، عکس یا فایل هم می‌تونی ارسال کنی."
SUPPORT_RECEIVED = "پیامت به پشتیبانی رسید؛ اگر لازم باشه همین‌جا جواب می‌دیم."
SUPPORT_NOT_CONFIGURED = "پشتیبانی هنوز راه‌اندازی نشده؛ لطفاً کمی بعد دوباره تلاش کن."
SUPPORT_DELIVERY_FAILED = "ارسال پیام انجام نشد؛ کمی بعد دوباره امتحان کن."
SUPPORT_REPLY_SENT = "پاسخ برای کاربر فرستاده شد."
SUPPORT_REPLY_FAILED = "ارسال پاسخ به کاربر انجام نشد."
SUPPORT_REPLY_UNAUTHORIZED = "این دکمه فقط برای مدیران پشتیبانیه."
SUPPORT_TICKET_MISSING = "این تیکت پیدا نشد یا بسته شده."
SUPPORT_USER_BLOCKED = "امکان ارسال پیام به پشتیبانی برای حسابت غیرفعال شده."
SUPPORT_BLOCKED = "کاربر از پشتیبانی مسدود شد."
SUPPORT_UNBLOCKED = "مسدودی کاربر برداشته شد."


SUPPORT_CATEGORIES = {
    "bug": "🐛 گزارش باگ",
    "idea": "💡 ایده یا پیشنهاد",
    "question": "❓ سوال",
    "feedback": "📝 بازخورد",
    "other": "🔶 دیگر",
}


SUPPORT_ASK_CATEGORY = "دستهٔ تیکت را انتخاب کن تا به تیم مربوطه برسد:"
SUPPORT_TICKET_OPENED = (
    "تیکت جدید #{ticket_id} · {category}\n"
    "پیام‌ها به همین تیکت می‌رسند؛ برای درخواست جدا، دوباره از منوی پشتیبانی شروع کن."
)
SUPPORT_TICKET_CLOSED = "تیکت #{ticket_id} بسته شد."
SUPPORT_TICKET_CLOSED_NOTICE = (
    "تیکت #{ticket_id} · {category} بسته شد. اگر هنوز نیاز به پیگیری داری، می‌توانی آن را باز کنی."
)
SUPPORT_TICKET_RESOLVED_NOTICE = (
    "تیکت #{ticket_id} · {category} به‌دلیل بی‌فعالیتی حل‌شده شد. اگر هنوز پیگیری لازم است، بازش کن."
)
SUPPORT_TICKET_REOPENED = "تیکت #{ticket_id} دوباره باز شد؛ می‌توانی پیام بفرستی."
SUPPORT_TICKET_ALREADY_CLOSED = "این تیکت قبلاً بسته شده."
SUPPORT_TICKET_ALREADY_OPEN = "این تیکت از قبل باز است."
SUPPORT_TICKET_NOT_OPEN = "برای ادامه، اول تیکت را باز کن."
SUPPORT_ADMIN_TICKETS = (
    "🎫 صف {filter_label} · باز {open_count} · حل‌شده {resolved_count} · بسته {closed_count}\n"
    "صفحهٔ {page} از {page_count}"
)
SUPPORT_ADMIN_TICKETS_EMPTY = "در این وضعیت تیکتی نیست."
SUPPORT_ADMIN_TICKET_DETAIL = (
    "تیکت #{ticket_id} · {category}\nکاربر <b>{name}</b>{username}\n"
    "شناسه تلگرام: <code>{user_id}</code> · وضعیت: {status}"
)
SUPPORT_ADMIN_HISTORY = (
    "🧾 تاریخچهٔ تیکت #{ticket_id} · پیام‌های {start} تا {end} از {total}\n"
    "صفحهٔ {page} از {page_count}"
)
SUPPORT_ADMIN_HISTORY_EMPTY = (
    "پیامی برای نمایش نیست؛ پیام‌های قبل از فعال‌شدن تاریخچه قابل‌بازیابی نیستند."
)
SUPPORT_HISTORY_USER_HEADER = "👤 پیام کاربر · تیکت #{ticket_id}"
SUPPORT_HISTORY_ADMIN_HEADER = "↩️ پاسخ پشتیبانی · تیکت #{ticket_id}"
SUPPORT_HISTORY_UNAVAILABLE = "پیام اصلی در تلگرام دیگر در دسترس نیست."
SUPPORT_CLOSE_CONFIRM = "آیا مایل به بستن تیکت #{ticket_id} هستی؟"
SUPPORT_REOPEN_CONFIRM = "آیا مایل به باز کردن تیکت #{ticket_id} هستی؟"
SUPPORT_CLOSE_COMMENT_PROMPT = (
    "اگر می‌خواهی، کامنت پایانی را بفرست تا همراه بسته‌شدن برای کاربر ارسال شود."
)
SUPPORT_CLOSE_COMMENT_SENT = "کامنت پایانی ارسال و تیکت بسته شد."
SUPPORT_CLOSE_CANCELLED = "بستن تیکت #{ticket_id} لغو شد؛ تیکت همچنان باز است."
SUPPORT_ADMIN_TICKET = (
    "✉️ تیکت #{ticket_id} · {category}\nاز <b>{name}</b>{username}\n"
    "شناسه تلگرام: <code>{user_id}</code>"
)

FREEZE_GIFT_SELECT = "فریز موردنظر برای هدیه را انتخاب کن:"
FREEZE_GIFT_ASK_AMOUNT = "تعداد فریز موردنظر برای هر کاربر را بفرست؛ عددی بین ۱ تا ۱۰۰۰."
FREEZE_GIFT_BAD_AMOUNT = "یک عدد صحیح بین ۱ تا ۱۰۰۰ بفرست."
FREEZE_GIFT_CANCELLED = "عملیات هدیه لغو شد؛ هیچ فریزی تغییر نکرد."


def freeze_gift_preview(
    habit: str,
    amount: int,
    recipients: int,
    units: int,
    capped: int,
    skipped: int = 0,
    *,
    changed: bool = False,
) -> str:
    habit_label = "مطالعه" if habit == "reading" else "مسباک"
    audience = "کاربران ثبت‌شده" if habit == "reading" else "اعضای فعال مسباک"
    prefix = "پیش‌نمایش تغییر کرد؛ دوباره بررسی کن.\n\n" if changed else ""
    return (
        f"{prefix}🎁 <b>هدیهٔ فریز {habit_label}</b>\n\n"
        f"گیرندگان: {fa(recipients)} · {audience}\n"
        f"درخواست برای هر نفر: {fa(amount)}\n"
        f"اعتبار واقعی با سقف {fa(3)}: {fa(units)} فریز\n"
        f"بدون اعتبار به‌علت سقف: {fa(capped)} نفر\n\n"
        f"خارج‌شده از مخاطب بعد از پیش‌نمایش: {fa(skipped)} نفر\n\n"
        "اعلان برای کاربران ارسال نمی‌شود. تأیید می‌کنی؟"
    )


def freeze_gift_result(
    habit: str, recipients: int, units: int, capped: int, skipped: int = 0
) -> str:
    habit_label = "مطالعه" if habit == "reading" else "مسباک"
    return (
        f"✅ هدیهٔ فریز {habit_label} انجام شد.\n"
        f"اعتبار ثبت‌شده: {fa(units)} برای {fa(recipients)} نفر\n"
        f"در سقف بودند: {fa(capped)} نفر · از مخاطب خارج: {fa(skipped)} نفر"
    )


def admin_dashboard(
    stats: dict[str, int],
    series: list[tuple[object, int]],
    group_top: list[tuple[str | None, int]] | None = None,
) -> str:
    maximum = max((count for _, count in series), default=0)
    chart = []
    for day, count in series:
        width = round(count / maximum * 10) if maximum else 0
        chart.append(f"{day:%m/%d} {'█' * width or '·'} {fa(count)}")
    lines = [
        "📊 <b>گزارش بات (UTC)</b>\n",
        "━━━ <b>کاربران</b> ━━━",
        f"👤 ثبت‌شده: {fa(stats['users'])}",
        f"🚀 شروع‌کننده: {fa(stats['starters'])}",
        f"🎓 آنبردینگ کامل: {fa(stats['onboarded'])}",
        f"🆕 شروع ۷/۳۰ روزه: {fa(stats['starts_7d'])} / {fa(stats['starts_30d'])}",
        f"⚪ غیرفعال ۳۰ روزه: {fa(stats['inactive_30d'])}",
        "",
        "━━━ <b>فعالیت</b> ━━━",
        f"🟢 روزانه/هفتگی/ماهانه: {fa(stats['dau'])} / {fa(stats['wau'])} / {fa(stats['mau'])}",
        f"📚 مطالعه‌کننده ۷/۳۰ روزه: {fa(stats['readers_7d'])} / {fa(stats['readers_30d'])}",
        f"📖 روز ثبت مطالعه ۷/۳۰ روزه: {fa(stats['reading_days_7d'])} / "
        f"{fa(stats['reading_days_30d'])}",
        f"📄 نشست/صفحه مطالعه ۷ روزه: {fa(stats['page_sessions_7d'])} / {fa(stats['pages_7d'])}",
        f"📑 تنظیم تعداد صفحات ۷ روزه: {fa(stats['page_counts_set_7d'])}",
        "",
        "━━━ <b>کتابخانه</b> ━━━",
        f"📚 فعال/تمام‌شده: {fa(stats['active_books'])} / {fa(stats['finished_books'])}",
        f"🗄 آرشیوشده: {fa(stats['archived_books'])}",
        f"➕ افزوده ۷ روزه: {fa(stats['books_added_7d'])}",
        f"🗃 آرشیو/بازگردانی ۷ روزه: {fa(stats['books_archived_7d'])} / "
        f"{fa(stats['books_restored_7d'])}",
        "",
        "━━━ <b>جست‌وجوی کاتالوگ</b> ━━━",
        f"🔎 خصوصی ۷/۳۰ روزه: {fa(stats['catalog_searches_7d'])} / "
        f"{fa(stats['catalog_searches_30d'])}",
        f"📄 صفحه/نتیجه/بی‌نتیجهٔ ۷روزه: "
        f"{fa(stats['catalog_result_pages_7d'])} / "
        f"{fa(stats['catalog_results_shown_7d'])} / "
        f"{fa(stats['catalog_empty_searches_7d'])}",
        f"📚 افزوده به کتابخانه: {fa(stats['catalog_books_added_7d'])}",
        "",
        "━━━ <b>کتابدار گروه‌ها</b> ━━━",
        f"📚 گروه فعال / کاربران یکتا ۷روزه: {fa(stats.get('librarian_groups_enabled', 0))} / "
        f"{fa(stats.get('librarian_unique_users_7d', 0))}",
        f"🔎 جست‌وجو ۷/۳۰ روزه: {fa(stats.get('librarian_searches_7d', 0))} / "
        f"{fa(stats.get('librarian_searches_30d', 0))}",
        f"📄 با نتیجه/بی‌نتیجه/خطا ۷روزه: "
        f"{fa(stats.get('librarian_with_results_7d', 0))} / "
        f"{fa(stats.get('librarian_empty_7d', 0))} / {fa(stats.get('librarian_errors_7d', 0))}",
        f"📖 انتخاب کتاب/مسدودشده ۷روزه: {fa(stats.get('librarian_book_selections_7d', 0))} / "
        f"{fa(stats.get('librarian_blocked_7d', 0))}",
        "",
        "━━━ <b>جست‌وجوی این‌لاین</b> ━━━",
        f"🔍 ۷/۳۰ روزه: {fa(stats['catalog_inline_searches_7d'])} / "
        f"{fa(stats['catalog_inline_searches_30d'])}",
        f"📊 نتیجه/بی‌نتیجهٔ ۷روزه: "
        f"{fa(stats['catalog_inline_results_shown_7d'])} / "
        f"{fa(stats['catalog_inline_empty_searches_7d'])}",
        f"📤 فایل ارسال شده ۷ روزه: "
        f"{fa(stats['catalog_downloads_succeeded_7d'])} / "
        f"ناموفق: {fa(stats['catalog_downloads_failed_7d'])}",
        "",
        "━━━ <b>پشتیبانی</b> ━━━",
        f"💬 تیکت باز/جدید: {fa(stats['support_tickets_open'])} / "
        f"{fa(stats['support_tickets_7d'])}",
        f"💬 پیام/پاسخ ۷روزه: {fa(stats['support_messages_7d'])} / "
        f"{fa(stats['support_replies_7d'])}",
        f"🚫 مسدود: {fa(stats['support_blocked_users'])}",
        "",
        "━━━ <b>استریک و دوباره‌بازگشت</b> ━━━",
        f"🔁 بازگشت D1/D7/D30: {fa(stats['retention_d1'])}% / "
        f"{fa(stats['retention_d7'])}% / {fa(stats['retention_d30'])}%",
        f"🔥 دارای استریک: {fa(stats['users_with_streak'])}",
        f"🏆 جاری/رکورد: {fa(stats['max_current_streak'])} / {fa(stats['max_record_streak'])} روز",
        f"⏰ یادآورها: {fa(stats['reminders'])}",
        f"⚠️ هشدار «استریک در خطر» ۷ روزه: {fa(stats['streak_alerts_7d'])}",
        f"🔁 کاربران با پاداش comeback: {fa(stats['comeback_users'])}",
        "",
        "━━━ <b>مسباک</b> ━━━",
        f"🪥 عضو فعال: {fa(stats['mesbak_members'])}",
        f"📊 فعال ۷/۳۰ روزه: {fa(stats['mesbak_active_7d'])} / {fa(stats['mesbak_active_30d'])}",
        f"✅ تکمیل هدف ۷روزه: {fa(stats['mesbak_completed_days_7d'])} روز "
        f"({fa(stats['mesbak_completion_rate_7d'])}%)",
        f"🛡️ فریز مطالعه/مسباک: {fa(stats['freezes_used'])} / {fa(stats['mesbak_freezes_used'])}",
        "",
        "━━━ <b>رفیق و نشان</b> ━━━",
        f"🤝 جفت‌های رفیق مطالعه: {fa(stats['buddy_pairs_active'])} فعال / "
        f"{fa(stats['buddy_pairs_total'])} کل",
        f"🤝 جفت‌های مسباک: {fa(stats['mesbak_buddy_pairs'])} فعال "
        f"(ناشناس: {fa(stats['mesbak_random_pairs'])})",
        f"⏳ منتظر در صف رفیق مسباک: {fa(stats['mesbak_random_waiting'])}",
        f"🎖 نشان‌ها: {fa(stats['badges_total'])} اهدا به {fa(stats['badge_holders'])} نفر",
        f"🗑 حساب حذف‌شده: {fa(stats['accounts_deleted'])} / ۷ روز اخیر: {fa(stats['deletions_7d'])}",
        "",
        "━━━ <b>فعالیت ۷ روز اخیر</b> ━━━",
    ]
    lines.extend(chart)
    if group_top:
        lines.extend(["", "━━━ <b>پرکاربردترین گروه‌ها (۷ روزه)</b> ━━━"])
        for title, searches in group_top:
            label = escape(title) if title else "گروه بدون نام"
            lines.append(f"• {label}: {fa(searches)} جست‌وجو")
    return "\n".join(lines)


def reminder_push(streak: int) -> str:
    if streak:
        return (
            f"⏰ <b>وقت مطالعه‌ست!</b>\n🔥 استریک {fa(streak)} روزه‌ات منتظرته، امروز هم ادامه بده."
        )
    return "⏰ <b>وقت مطالعه‌ست!</b>\nامروز یه استریک جدید شروع کن 🔥"


mesbak_INTRO = (
    "🪥 <b>بخش مسباک</b>\n\n"
    "هدفت رو از ۱ تا ۵ نوبت در روز انتخاب کن؛ برای هر نوبت یک یادآور داری و فقط با کامل‌کردن "
    "هدفت استریک می‌گیری.\n\n"
    "با عضویت در این بخش، آموزش‌های ادمین هم برایت ارسال می‌شود. برای توقف یادآورها و آموزش‌ها "
    "هر وقت خواستی از بخش خارج شو.\n\n"
    "این بخش کاملاً جدا از استریک مطالعه است."
)
mesbak_BAD_TIME = "ساعت درست نیست؛ مثلاً <code>06:30</code> یا <code>۷:۴۵</code> بفرست."
mesbak_JOINED = "بخش مسباک برایت فعال شد ✅"
mesbak_EXITED = "از بخش مسباک خارج شدی؛ یادآورها و آموزش‌های بعدی متوقف شدند. سابقه‌ات محفوظ است."
mesbak_DUPLICATE = "این نوبت امروز قبلاً ثبت شده ✅"
mesbak_INACTIVE = "برای ثبت نوبت، اول به بخش مسباک بپیوند."
mesbak_STALE_ACTION = "این دکمه برای روز دیگری است؛ صفحه را دوباره باز کن."
mesbak_REMINDER = "⏰ وقت نوبت {slot} مسباکه؛ بعد از انجام، اینجا ثبتش کن."


def mesbak_screen(
    goal: int,
    completed: int,
    streak: int,
    best: int,
    times: list[str],
    pending_goal: int | None,
    pending_date: str | None,
    badges: list[str] | None = None,
    freeze_balance: int = 0,
) -> str:
    lines = [
        "🪥 <b>استریک مسباک</b>",
        "",
        f"امروز: {fa(completed)} از {fa(goal)} نوبت",
        f"🔥 استریک فعلی: {fa(streak)} روز",
        f"🏆 بهترین رکورد: {fa(best)} روز",
        f"🛡️ فریز موجود: {fa(freeze_balance)}/{fa(MAX_MESBAK_FREEZES)}",
        "",
        "⏰ ساعت‌های یادآوری:",
    ]
    lines.extend(f"نوبت {fa(index)} · {value}" for index, value in enumerate(times, 1))
    if pending_goal is not None and pending_date is not None:
        lines.extend(["", f"هدف {fa(pending_goal)} نوبتی از {pending_date} اعمال می‌شود."])
    if completed >= goal:
        lines.extend(["", "🎉 سهمیهٔ امروزت کامل شد!"])
    badge_labels = {"streak_7": "۷ روز", "streak_30": "۳۰ روز", "streak_100": "۱۰۰ روز"}
    earned = [badge_labels[code] for code in badges or [] if code in badge_labels]
    lines.extend(["", "🏅 دستاوردها: " + (" · ".join(earned) if earned else "هنوز نشانی نداری")])
    return "\n".join(lines)


def mesbak_recorded(
    completed: int,
    goal: int,
    streak: int,
    new_badges: list[str] | None = None,
    *,
    freeze_used: bool = False,
    freeze_earned: bool = False,
    freeze_balance: int = 0,
) -> str:
    if completed >= goal:
        message = f"🎉 هدف امروز کامل شد؛ استریک مسباکت {fa(streak)} روزه شد!"
    else:
        message = f"این نوبت ثبت شد ✅ · {fa(completed)} از {fa(goal)}"
    badge_labels = {"streak_7": "هفت روز", "streak_30": "سی روز", "streak_100": "صد روز"}
    if new_badges:
        message += "\n🏅 نشان جدید: " + "، ".join(badge_labels[code] for code in new_badges)
    if freeze_used:
        message += "\n🛡️ یک فریز مسباک برای روز ازدست‌رفته مصرف شد."
    if freeze_earned:
        message += "\n🎁 یک فریز مسباک گرفتی!"
    message += f"\n🛡️ فریز مسباک: {fa(freeze_balance)}/{fa(MAX_MESBAK_FREEZES)}"
    return message


def mesbak_reminder(slot: int) -> str:
    return mesbak_REMINDER.format(slot=fa(slot))


def mesbak_weekly(
    completed_days: int,
    streak: int,
    best: int,
    days: list[str],
    freeze_balance: int = 0,
) -> str:
    return (
        "📊 <b>گزارش مسباک · ۷ روز اخیر</b>\n\n"
        f"روزهای کامل: {fa(completed_days)} از ۷\n"
        f"درصد تکمیل: {fa(round(completed_days * 100 / 7))}%\n"
        f"استریک فعلی: {fa(streak)} روز\n"
        f"بهترین رکورد: {fa(best)} روز\n\n"
        f"فریز موجود: {fa(freeze_balance)}/{fa(MAX_MESBAK_FREEZES)}\n\n" + "\n".join(days)
    )


def mesbak_monthly(completed_days: int, streak: int, best: int, freeze_balance: int = 0) -> str:
    return (
        "📅 <b>گزارش مسباک · ۳۰ روز اخیر</b>\n\n"
        f"روزهای کامل: {fa(completed_days)} از ۳۰\n"
        f"درصد تکمیل: {fa(round(completed_days * 100 / 30))}%\n"
        f"استریک فعلی: {fa(streak)} روز\n"
        f"بهترین رکورد: {fa(best)} روز\n"
        f"فریز موجود: {fa(freeze_balance)}/{fa(MAX_MESBAK_FREEZES)}"
    )


def mesbak_challenge(duration: int, progress: int, ends_on: str) -> str:
    from datetime import date

    from BOOKzMA.utils import fa

    if progress >= duration:
        status = "🎉 چالش رو کامل کردی!"
    else:
        status = f"روزهای کامل و پشت‌سرهم: {fa(progress)} از {fa(duration)}"
    return (
        f"🏁 <b>چالش {fa(duration)} روزهٔ مسباک</b>\n\n"
        f"{status}\n"
        f"پایان: {date.fromisoformat(ends_on).strftime('%Y/%m/%d')}"
    )


def mesbak_league(rows: list[tuple[int, str, int]], opted_in: bool) -> str:
    from html import escape

    if not rows:
        return "🏆 <b>لیگ مسباک</b>\n\nهنوز کسی در لیگ نیست؛ اولین نفر تو باش!"
    lines = ["🏆 <b>لیگ هفتگی مسباک</b>"]
    for rank, (_user_id, name, completed) in enumerate(rows[:STREAK_LEADERBOARD_LIMIT], 1):
        safe_name = escape(name.replace("\n", " ")[:48])
        lines.append(f"{fa(rank)}. {safe_name} · {fa(completed)} روز کامل")
    if not opted_in:
        lines.append("\nبرای نمایش نام و رتبه‌ات، عضویت در لیگ رو فعال کن.")
    return "\n".join(lines)


def mesbak_buddies(rows: list[tuple[int, str]], queued: bool = False) -> str:
    if not rows and queued:
        return (
            "🤝 <b>رفیق‌های مسباک</b>\n\n"
            "در صف پیدا کردن رفیق ناشناس هستی؛ به‌محض match شدن خبرت می‌کنیم."
        )
    if not rows:
        return (
            "🤝 <b>رفیق‌های مسباک</b>\n\nهنوز رفیقی نداری؛ دوستت رو دعوت کن یا رفیق ناشناس پیدا کن."
        )
    friends = "\n".join(
        f"{fa(index)}. <b>{mesbak_buddy_name(name)}</b>"
        for index, (_pid, name) in enumerate(rows, 1)
    )
    waiting = "\n\n🔍 در صف پیدا کردن رفیق ناشناس هم هستی." if queued else ""
    return f"🤝 <b>رفیق‌های مسباک</b>\n\n{friends}{waiting}\n\nبرای دیدن هر رفیق، روی اسمش بزن."


MESBAK_RANDOM_WAITING = "🔍 در صف پیدا کردن رفیق ناشناس قرار گرفتی؛ به‌محض match شدن خبرت می‌کنیم."
MESBAK_RANDOM_MATCHED_SELF = (
    "🤝 رفیقت پیدا شد: <b>{name}</b>! از «🤝 رفیق‌های مسباک» وضعیتش رو دنبال کن."
)
MESBAK_RANDOM_MATCHED_PEER = (
    "🤝 رفیق جدید مسباک پیدا شد: <b>{name}</b>! از «🤝 رفیق‌های مسباک» شروع کن."
)
MESBAK_RANDOM_QUEUE_BUSY = "اول از صف پیدا کردن رفیق ناشناس خارج شو، بعد لینک دعوت بساز."
MESBAK_RANDOM_LEFT_QUEUE = "از صف پیدا کردن رفیق ناشناس خارج شدی."
MESBAK_RANDOM_INACTIVE = "برای پیدا کردن رفیق، اول باید عضو فعال مسباک باشی."
MESBAK_BUDDY_ENDED = "رفاقت مسباک تمام شد. بدون دلخوری؛ هر وقت خواستی دوباره رفیق پیدا کن 👋"


def mesbak_buddy_nudge_summary(
    sent: int, already_done: int, already_nudged: int, failed: int
) -> str:
    if not sent and not already_done and not already_nudged and not failed:
        return "امروز موردی برای تلنگر نبود."
    parts = []
    if sent:
        parts.append(f"به {fa(sent)} نفر تلنگر رفت")
    if already_done:
        parts.append(f"{fa(already_done)} نفر امروز مسباکشون رو کامل کرده بودند")
    if already_nudged:
        parts.append(f"به {fa(already_nudged)} نفر امروز قبلاً تلنگر زده بودی")
    if failed:
        parts.append(f"ارسال به {fa(failed)} نفر انجام نشد")
    return "؛ ".join(parts) + "."


def mesbak_buddy_name(display_name: str | None) -> str:
    from html import escape

    return escape((display_name or "کاربر").replace("\n", " ").strip() or "کاربر")


def mesbak_buddy_screen(name: str, completed_days: int, done_today: bool) -> str:
    if done_today:
        status = "✅ امروز مسباکش رو کامل کرده"
    else:
        status = "⏳ امروز هنوز کامل نکرده"
    return (
        f"🤝 <b>رفیقت: {name}</b>\n\n"
        f"🔥 روزهای کامل: {fa(completed_days)}\n"
        f"{status}\n\n"
        "اگه دیر کرد، یه تلنگر دوستانه بزن."
    )


def mesbak_buddy_invite_ready(link: str) -> str:
    return f"لینک دعوت یک‌بارمصرفت تا ۷ روز معتبره:\n<code>{link}</code>"


def mesbak_buddy_nudge(name: str) -> str:
    from html import escape

    return f"🔔 <b>{escape(name)}</b> برات یک تلنگر مسباک فرستاد."


mesbak_BUDDY_ACCEPTED = "رفاقت مسباک برقرار شد 🤝"
mesbak_BUDDY_ALREADY = "شما از قبل رفیق مسباک هم هستین."
mesbak_BUDDY_INACTIVE = "برای پذیرش دعوت، هر دو نفر باید عضو فعال بخش مسباک باشید."
mesbak_BUDDY_UNAVAILABLE = "این دعوت معتبر نیست، منقضی شده یا قبلاً استفاده شده."
mesbak_BUDDY_SELF = "نمی‌تونی دعوت خودت رو بپذیری."

SOCIAL_PROFILE_MENU = "تنظیمات هم‌خوانی: پیش‌فرض همه‌چیز خصوصی است."
SOCIAL_DISCOVERY_OFF = "هم‌خوانی خاموش است؛ هیچ‌کس نمی‌تواند این حساب را در کشف کتاب مشترک ببیند."
SOCIAL_DISCOVERY_ON = "هم‌خوانی روشن است؛ فقط اطلاعاتی که در تنظیمات اجازه داده‌ای نمایش می‌یابد."
SOCIAL_NO_READERS = "فعلاً هم‌خوانی برای این کتاب پیدا نشد."
SOCIAL_ASK_NOTE = (
    "یادداشت اجتماعی را بنویس (حداکثر ۱۵۰۰ نویسه). "
    "برای spoiler می‌توانی ابتدای پیام بنویسی: ۱۴۲|متن یادداشت"
)
SOCIAL_NOTE_SAVED = "یادداشت اجتماعی ذخیره شد."
SOCIAL_REPORT_SAVED = "گزارش ثبت شد؛ به بررسی محتوا رسیدگی می‌شود."
SOCIAL_BLOCKED = "کاربر مسدود شد و در کشف هم‌خوان دیده نمی‌شود."


def social_readers(title: str, readers: list[str]) -> str:
    body = [f"👥 هم‌خوان‌های «{escape(title)}»"]
    body.extend(readers)
    return "\n".join(body)


def social_reader_name(name: str | None, pages_read: int, today: bool) -> str:
    display = escape((name or "کتاب‌خوان").replace("\n", " ").strip()) or "کتاب‌خوان"
    activity = "امروز خوانده" if today else "این هفته فعال بوده"
    progress = f" — {pages_read} صفحه" if pages_read else ""
    return f"📖 {display}\n{activity}{progress}"

GL_DISABLED = "📚 کتابدار در این گروه فعال نیست. ادمین گروه با /bookzma می‌تونه فعالش کنه."
GL_TOPIC_DISABLED = "📚 کتابدار در این تاپیک فعال نیست."
GL_OWNER_ONLY = "فقط کسی که این جست‌وجو را شروع کرده می‌تونه از این دکمه‌ها استفاده کنه."
GL_OWNER_HINT = "🔒 دکمه‌ها فقط برای کسی فعالن که این جست‌وجو را شروع کرده."
GL_MESSAGE_GONE = "این پیام دیگه در دسترس نیست؛ یک جست‌وجوی تازه انجام بده."
GL_SESSION_EXPIRED = "⏰ این نتیجه‌ها منقضی شده‌اند. یک جست‌وجوی تازه انجام بده."
GL_RATE_LIMITED = "کمی آروم‌تر 🙂 چند لحظهٔ دیگه دوباره امتحان کن."
GL_DUPE_HINT = "همین عبارت را تازه جست‌وجو کردم؛ کمی صبر کن."
GL_NOT_ADMIN = "⚙️ فقط ادمین‌های گروه می‌تونن کتابدار را تنظیم کنن."
GL_CONFIG_LINK_EXPIRED = (
    "🔗 این لینک تنظیمات منقضی یا قبلاً استفاده شده. از داخل گروه با /bookzma لینک تازه بگیر."
)
GL_CAPTURE_OK = "✅ این تاپیک فعال شد و به فهرست کتابدار اضافه شد."
GL_CAPTURE_HINT = "برای ثبت تاپیک، /bookzma capture را داخل همان تاپیک اجرا کن."
GL_WELCOME = (
    "📚 سلام! من کتابدار این گروه‌ام و می‌تونم بین کتاب‌های کانال جست‌وجو کنم.\n"
    "\n"
    "کتابدار این گروه غیرفعاله؛ فقط ادمین گروه می‌تونه با <code>/bookzma</code> فعالش کنه.\n"
    "\n"
    "🔎 چهار حالت جست‌وجو:\n"
    "• «فقط /search»: فقط دستور /search جواب می‌ده.\n"
    "• «دستور + عبارت آماده»: دستور و جملهٔ آماده مثل «کتاب هزار و یک شب».\n"
    "• «فقط عبارت آماده»: جست‌وجو با جملهٔ طبیعی (پیش‌فرض گروه‌های جدید).\n"
    "• «همه پیام‌ها»: هر پیام کوتاه یک جست‌وجوست.\n"
    "\n"
    "📖 راهنمای گروه: <code>/help</code> یا بنویس «کمک»."
)
GL_WELCOME_BACK_ACTIVE = (
    "📚 سلام دوباره! کتابدار این گروه برگشت و تنظیمات قبلی حفظ شد.\n"
    "کتابدار فعال است.\n"
    "📖 راهنمای گروه: <code>/help</code> یا بنویس «کمک»."
)
GL_WELCOME_BACK_DISABLED = (
    "📚 سلام دوباره! کتابدار این گروه برگشت و تنظیمات قبلی حفظ شد.\n"
    "کتابدار غیرفعال است. ادمین گروه با <code>/bookzma</code> می‌تونه فعالش کنه.\n"
    "📖 راهنمای گروه: <code>/help</code> یا بنویس «کمک»."
)

GL_SEARCH_EMPTY_GUIDE = (
    "برای جست‌وجوی کتاب، اسم کتاب رو بعد از دستور بنویس:\n"
    "<code>/search هزار و یک شب</code>"
)

GL_SEARCH_DISABLED_GUIDE = (
    "در این گروه جست‌وجو با دستور /search انجام نمی‌شه.\n"
    "برای جست‌وجو، بنویس:\n"
    "• <code>کتاب هزار و یک شب</code>\n"
    "• <code>کسی کتاب هزار و یک شب رو داره؟</code>\n"
    "یا به پیام ربات ریپلای کنید."
)

GL_MANY_RESULTS_HINT = (
    "نتایج جست‌وجوی این عبارت خیلی زیاده.\n"
    "برای اینکه راحت‌تر به کتاب موردنظرت برسی، بهتره عنوان دقیق‌تر کتاب یا "
    "نام نویسنده رو هم وارد کنی.\n"
    "مثلاً به‌جای «تاریخ»، نام کامل کتاب یا نویسنده رو بنویس."
)

GL_WELCOME_FORUM_CAPTURE = (
    "🧵 این گروه تاپیک‌بندی شده. برای فعال‌کردن کتابدار در هر تاپیک، "
    "داخل همین تاپیک دستور <code>/bookzma capture</code> رو یک بار بفرستید."
)
GL_HELP_SECTION = (
    "📖 <b>راهنمای فرمان‌ها</b>\n"
    "• <code>/search &lt;نام کتاب&gt;</code> — جست‌وجو در گروه\n"
    "• <code>/bookzma</code> — نمایش وضعیت و لینک تنظیمات (فقط ادمین)\n"
    "• <code>/bookzma capture</code> — فعال‌کردن همین تاپیک (فقط ادمین)\n"
    "\n"
    "• «فقط با دستور /search»: فقط پیام /search جواب می‌گیره؛ جملهٔ عادی نه.\n"
    "• «دستور + عبارت‌های آماده»: /search + جملهٔ آماده مثل «کتاب بوف کور رو دارید؟» و "
    "«کسی بوف کور رو داره؟»؛ پیام عادی جواب نمی‌گیره.\n"
    "• «هر پیام یک جست‌وجو»: هر پیام کوتاه (حداکثر ۸۰ نویسه) یک جست‌وجوست؛ "
    "در فروم فقط در تاپیک فعال، در گروه ساده در همهٔ گروه.\n"
    "• تاپیک جنرال هم مثل بقیه با capture فعال و از تنظیمات تاپیک‌ها خاموش می‌شه."
)
GL_PRIVACY_WARNING = (
    "⚠️ حالت‌های عبارت آماده و هرپیام: بدون خاموش‌کردن Privacy Mode در بات‌فادر "
    "یا ادمین‌کردن ربات در گروه، بیشتر پیام‌های عادی به دست ربات نمی‌رسن."
)
GL_DETECTION_LABELS = {
    "command": "فقط /search",
    "all_messages": "دستور + عبارت آماده",
    "ready_only": "فقط عبارت آماده",
    "every_message": "همه پیام‌ها",
}
GL_TOPIC_MODE_LABELS = {
    "all": "همهٔ تاپیک‌ها",
    "selected": "فقط تاپیک‌های انتخابی",
    "excluding": "همه جز استثناها",
}
GL_RATE_PROFILE_LABELS = {"calm": "آرام", "standard": "معمولی", "open": "باز"}
GL_RESULTS_FORMAT_LABELS = {"full": "کامل", "summary": "خلاصه"}
GL_BOT_ROLE_LABELS = {
    "creator": "سازندهٔ گروه",
    "administrator": "ادمین",
    "member": "عضو عادی",
    "restricted": "محدود",
}


def group_librarian_status(
    *,
    title: str | None,
    enabled: bool,
    lifecycle_status: str,
    detection_mode: str,
    topic_mode: str,
    rate_profile: str,
    results_format: str = "full",
    bot_role: str | None,
    is_forum: bool,
    known_topics: int,
) -> str:
    state = "فعال" if enabled and lifecycle_status == "present" else "غیرفعال"
    lines = ["📚 <b>کتابدار گروه</b>"]
    if title:
        lines.append(f"گروه: <b>{escape(title)}</b>")
    lines.append(f"وضعیت: {state}")
    lines.append(f"حالت تشخیص: {GL_DETECTION_LABELS.get(detection_mode, detection_mode)}")
    if is_forum:
        lines.append(
            f"تاپیک‌ها: {GL_TOPIC_MODE_LABELS.get(topic_mode, topic_mode)} · "
            f"{fa(known_topics)} تاپیک شناخته‌شده"
        )
    lines.append(f"سرعت مجاز: {GL_RATE_PROFILE_LABELS.get(rate_profile, rate_profile)}")
    lines.append(
        f"فرمت نتایج: {GL_RESULTS_FORMAT_LABELS.get(results_format, results_format)}"
    )
    lines.append("سرعت مجاز: آرام = محدودتر، معمولی = معمولی، باز = کمتر محدود.")
    lines.append("فرمت نتایج: کامل = با کپشن و توضیحات، خلاصه = فقط لیست کتاب‌ها.")
    if detection_mode != "command" and bot_role not in ("administrator", "creator"):
        lines.append(GL_PRIVACY_WARNING)
    return "\n".join(lines)


def group_librarian_config(
    *,
    title: str | None,
    enabled: bool,
    lifecycle_status: str,
    detection_mode: str,
    topic_mode: str,
    rate_profile: str,
    results_format: str = "full",
    bot_role: str | None,
    is_forum: bool,
    known_topics: int,
) -> str:
    body = group_librarian_status(
        title=title,
        enabled=enabled,
        lifecycle_status=lifecycle_status,
        detection_mode=detection_mode,
        topic_mode=topic_mode,
        rate_profile=rate_profile,
        results_format=results_format,
        bot_role=bot_role,
        is_forum=is_forum,
        known_topics=known_topics,
    )
    role = GL_BOT_ROLE_LABELS.get(bot_role or "", "نامشخص")
    lines = [
        "⚙️ <b>تنظیمات کتابدار گروه</b>",
        "",
        body,
        f"نقش ربات در گروه: {role}",
        "فایل‌ها در گروه ارسال نمی‌شوند؛ لینک پست کانال نمایش داده می‌شود.",
        "",
        GL_HELP_SECTION,
    ]
    return "\n".join(lines)


def group_librarian_help(
    *,
    detection_mode: str,
    enabled: bool,
) -> str:
    """Mode-specific group help text for /help and the standalone «کمک»."""
    if not enabled:
        return (
            "📚 کتابدار در این گروه فعال نیست. ادمین گروه با <code>/bookzma</code> "
            "می‌تونه فعالش کنه.\n"
            "بعد از فعال‌سازی، <code>/help</code> یا «کمک» راهنمای جست‌وجو را نمایش می‌ده."
        )
    lines = ["🔎 <b>چطور در این گروه کتاب جست‌وجو کنیم؟</b>", ""]
    if detection_mode == "command":
        lines.extend(
            [
                "جست‌وجو فقط با دستور <code>/search</code> در این گروه فعال است.",
                "برای جست‌وجو، دستور <code>/search</code> واسم کتاب رو بنویس:",
                "",
                "📚 <code>/search هزار و یک شب</code>",
                "",
                "جملهٔ عادی بدون دستور جست‌وجو نمی‌شه.",
            ]
        )
    elif detection_mode == "all_messages":
        lines.extend(
            [
                "جست‌وجو با دستور <code>/search</code> و جملهٔ آماده در این گروه فعال است.",
                "برای جست‌وجو، کافیه عبارت <b>کتاب + اسم کتاب</b> رو بنویسی، یا سوال بپرسی:",
                "",
                "📚 <code>کتاب هزار و یک شب</code>",
                "💬 <code>کسی کتاب ۱۹۸۴ رو داره؟</code>",
                "همین‌طور می‌تونی دستور <code>/search هزار و یک شب</code> هم بزنی.",
            ]
        )
    elif detection_mode == "ready_only":
        lines.extend(
            [
                "جست‌وجو با دستور <code>/search</code> در این گروه فعال نیست.",
                "برای جست‌وجو، کافیه عبارت <b>کتاب + اسم کتاب</b> رو بنویسی:",
                "",
                "📚 <code>کتاب هزار و یک شب</code>",
                "",
                "البته می‌تونی درخواستت رو به شکل یک سؤال هم مطرح کنی:",
                "💬 <code>کسی کتاب هزار و یک شب رو داره؟</code>",
            ]
        )
    else:  # every_message
        lines.extend(
            [
                "هر پیام متنی کوتاه در این گروه یک جست‌وجوست.",
                "فقط بنویس و ربات جست‌وجو می‌کنه:",
                "",
                "📚 <code>هزار و یک شب</code>",
                "📚 <code>کتاب داستایفسکی</code>",
            ]
        )
    lines.extend(
        [
            "",
            "یا به یکی از پیام‌های ربات ریپلای کن و درخواستت رو بنویس.",
            "",
            "<b>ربات پیام‌هات رو بررسی می‌کنه و کتاب موردنظرت رو جست‌وجو می‌کنه.</b>",
        ]
    )
    return "\n".join(lines)


def group_librarian_topics(
    topics: list[tuple[int, str | None, bool | None, bool]],
) -> str:
    lines = ["🧵 <b>تاپیک‌های شناخته‌شده</b>", ""]
    if not topics:
        lines.append("هنوز تاپیکی شناخته نشده. داخل یک تاپیک /bookzma capture را اجرا کن.")
        return "\n".join(lines)
    for thread_id, name, override, is_closed in topics:
        if name:
            label = escape(name)
        elif thread_id == 1:
            label = "جنرال"
        else:
            label = f"تاپیک {fa(thread_id)}"
        state = "فعال" if override is True else "غیرفعال" if override is False else "پیش‌فرض گروه"
        closed = " · بسته" if is_closed else ""
        lines.append(f"• {label}: {state}{closed}")
    lines.append("")
    lines.append("با دکمه‌ها وضعیت هر تاپیک بین فعال/غیرفعال/پیش‌فرض گروه می‌چرخد.")
    lines.append("")
    lines.append("اگر تاپیکی در این فهرست نیست، داخل همان تاپیک /bookzma capture را اجرا کن.")
    lines.append("نام تاپیک‌هایی که قبل از Join ربات ساخته شده‌اند، در دسترس ربات نیست؛ برای آن‌ها شماره تاپیک نمایش داده می‌شود.")
    return "\n".join(lines)


def group_librarian_stats(stats: dict[str, int], top_books: list[tuple[str, int]]) -> str:
    lines = [
        "📊 <b>آمار کتابدار این گروه</b>",
        "",
        f"جست‌وجو در ۷/۳۰ روز اخیر: {fa(stats.get('searches_7d', 0))} / "
        f"{fa(stats.get('searches_30d', 0))}",
        f"با نتیجه/بی‌نتیجه/خطا (۷ روزه): {fa(stats.get('searches_with_results_7d', 0))} / "
        f"{fa(stats.get('empty_searches_7d', 0))} / {fa(stats.get('errors_7d', 0))}",
        f"صفحه‌های نتیجه و انتخاب کتاب (۷ روزه): {fa(stats.get('result_pages_7d', 0))} / "
        f"{fa(stats.get('book_selections_7d', 0))}",
        f"درخواست مسدودشده (۷ روزه): {fa(stats.get('blocked_requests_7d', 0))}",
        f"کاربران یکتای فعال ۷/۳۰ روزه: {fa(stats.get('unique_users_7d', 0))} / "
        f"{fa(stats.get('unique_users_30d', 0))}",
    ]
    if top_books:
        lines.extend(["", "پرتکرارترین کتاب‌های انتخاب‌شده:"])
        for title, selections in top_books:
            lines.append(f"• {escape(title[:60])} — {fa(selections)} انتخاب")
    return "\n".join(lines)


# --- Tutorials / Educational Content ---
TUTORIALS_MENU_TITLE = "📚 <b>آموزش‌ها و راهنماها</b>\n\nدسته‌بندی مورد نظر را انتخاب کن:"

TUTORIALS_CATEGORIES = [
    ("finding_books", "🔍 چطور کتاب پیدا کنم؟"),
    ("file_issues", "📂 مشکلات دریافت کتاب"),
    ("bot_usage", "🤖 کار با ربات"),
    ("library_intro", "📖 آشنایی با کتابخانه"),
    ("important_links", "🔗 لینک‌های مهم مجموعه"),
]

# Category 1: چطور کتاب پیدا کنم؟ - Submenu texts
TUTORIAL_FINDING_BOOKS_MENU = (
    "🔍 <b>چطور کتاب پیدا کنم؟</b>\n\n"
    "روش جستجو را انتخاب کنید:"
)

TUTORIAL_GROUP_SEARCH = (
    "👥 <b>جستجو در گروه (کتابدار گروه)</b>\n\n"
    "اگر ربات را به گروه خود اضافه کرده‌اید و آن را ادمین کرده‌اید:\n\n"
    "<b>حالت ۱ - دستور /search:</b>\n"
    "<code>/search نام کتاب</code> — فقط با دستور جستجو می‌کند.\n\n"
    "<b>حالت ۲ - دستور + عبارت‌های آماده (پیش‌فرض):</b>\n"
    "هم /search کار می‌کند و هم جملات طبیعی مثل:\n"
    "• «کتاب ۱۹۸۴ رو کسی داره؟»\n"
    "• «کسی بوف کور رو داره؟»\n"
    "• «رمان‌های دوستیوفسکی رو دارید?»\n\n"
    "<b>حالت ۳ - هر پیام یک جستجو:</b>\n"
    "هر پیام کوتاه (حداکثر ۸۰ نویسه) در تاپیک فعال به عنوان جستجو پردازش می‌شود.\n\n"
    "⚙️ <b>تنظیم حالت:</b> ادمین گروه با /bookzma → تنظیمات → حالت تشخیص.\n\n"
    "💡 <b>نکته:</b> در گروه‌های فروم (Forum)، فقط در تاپیک‌های فعال جستجو کار می‌کند. "
    "تاپیک جنرال (thread 1) هرگز جستجو نمی‌دهد."
)

# Category 2: مشکلات دریافت کتاب - Submenu texts
TUTORIAL_FILE_ISSUES_MENU = (
    "📂 <b>مشکلات دریافت کتاب</b>\n\n"
    "موضوع مورد نظر را انتخاب کنید:"
)

# Category 3: کار با ربات - Submenu texts
TUTORIAL_BOT_USAGE_MENU = (
    "🤖 <b>کار با ربات</b>\n\n"
    "موضوع مورد نظر را انتخاب کنید:"
)

# Category 4: آشنایی با کتابخانه - Submenu texts
TUTORIAL_LIBRARY_INTRO_MENU = (
    "📖 <b>آشنایی با کتابخانه</b>\n\n"
    "موضوع مورد نظر را انتخاب کنید:"
)

# ruff: noqa: E501  # Tutorial texts are long user-facing content

TUTORIAL_IMPORTANT_LINKS = (
    "🔗 <b>لینک‌های مهم کل مجموعه</b>\n\n"
    "☀️ معرفی چنل: https://t.me/BOOKzMA/38\n"
    "📥 چنل پست‌های کتابخانه مرجع: https://t.me/ReferenceLibrary\n"
    "🗂 آرشیو کتب مرجع: https://t.me/BOOKzMA\n"
    "👥 گروه کتابخانه مرجع: https://t.me/+H5go6m7nvNNhNjVk\n"
    "🤖 بات مرجع: https://t.me/BOOKzMAbot\n"
    "📚 فولدر چنل‌های مرجع: https://t.me/addlist/FxS-4YY6IDZjNDhk\n\n"
    "🔍 راهنمای پیدا کردن کتاب‌ها: https://t.me/BOOKzMA/39\n"
    "❌ باز نشدن فایل‌ها: https://t.me/BOOKzMA/41\n"
    "🔐 فایل دانلود کردم پسوورد می‌خواد: https://t.me/BOOKzMA/42\n"
    "⚡️ بوست کردن چنل (کاربران پرمیوم): https://t.me/boost/ReferenceLibrary\n\n"
    "••• برای تجربه کاربری بهتر در چنل و استفاده "
    "حداکثری از محتوا، لطفا تمام پیام‌های لینک شده رو کامل بخونید.\n"
    "اگر چنل رو دوست دارید، لطفا مارو به دوستان خود معرفی کنید. 💕\n\n"
    "❕این پیام و پیام‌های لینک شده به مرور آپدیت می‌شوند.\n\n"
    "@BOOKzMA"
)

TUTORIAL_CHANNEL_INTRO = (
    "📖 <b>معرفی کتابخانه مرجع</b>\n\n"
    "کتابخانه مرجع، مرجع تخصصی کتاب\n\n"
    "«توانا بود هر که دانا بود»\n\n"
    "هدف این کانال‌، گردآوری بیشترین کتاب‌ها و راحت پیدا کردن "
    "کتاب‌هایی ست که در جستجوی آنیم.\n\n"
    "<b>تاریخچه کوتاه:</b>\n"
    "کتابخانه مرجع از سال ۲۰۲۲ شروع به فعالیت کرد. این چنل در راه "
    "دسترسی آزاد و رایگان به کتب فارسی و زبان اصلی تلاش می‌کند. "
    "پس از آپلود ۱ میلیون فایل و محدودیت از سوی تلگرام، فایل‌ها "
    "به این چنل منتقل شدند و هر روزه کتب بیشتری آپلود می‌شود.\n\n"
    "<b>تاریخچه دراز:</b>\n"
    "این چنل در سال ۲۰۲۲ توسط گاو بزرگ و سگ بزرگ ساخته شد. ما "
    "شروع به گردآوری تمامی کتبی که در اختیار داشتیم کردیم. در "
    "چنل @ReferenceLibrary بیش از ۱ میلیون فایل آپلود کردیم. در این "
    "مسیر سعی کردیم تا حد توان محتوای ارزشمندی هم تولید کنیم. با "
    "گذشت روز‌ها که باز هم در حال بزرگ‌تر کردن آرشیو بودیم، "
    "متوجه شدیم با هر فایلی که آپلود می‌کنیم، تلگرام چندین هزار "
    "فایل از فایل‌های اول چنل پاک می‌کنه. سعی کردیم فایل‌های "
    "تکراری، فیرقابل استفاده، مخرب و... چنل رو پاک کنیم تا شاید "
    "این محدودیت از بین بره. در نتیجه تعداد فایل‌ها در چنل "
    "@ReferenceLibrary به کمتر از ۴۰۰ هزار فایل رسید. باز هم "
    "مشکل داشتیم. انگاری چنل یه مهره سوخته شده بود. هیچ فایلی "
    "نمی‌تونستیم آپلود کنیم چون فایل‌های قبلی پاک می‌شد.\n"
    "ما همیشه دنبال این بودیم آرشیو رو کامل‌تر کنیم. اون موقع "
    "نمی‌تونستیم به این هدفمون برسیم. در نتیجه یک چنل جدید ساختیم "
    "(یعنی همین چنل). تمامی اون ۴۰۰ هزار فایل رو از چنل قبلی یا "
    "@ReferenceLibrary به این چنل منتقل کردیم. در نتیجه تمام "
    "فایل‌های اون چنل رو توی یک چنل جدید داریم. حالا می‌تونیم هر "
    "روز این آرشیو رو بزرگ‌تر کنیم و به آپلود ادامه بدیم. البته "
    "تا قبل اینکه دوباره به ۱ میلیون فایل برسیم.\n"
    "امروزه در چنل فایل‌های جدیدی آپلود می‌شه (یعنی در همین چنل "
    "@BOOKzMA) تا کم‌کم آرشیو رو کامل‌تر کنیم. همچنین با کمک تیم "
    "بزرگ و خفن باغ وحش مرجع (ادمین‌های مجموعه) در حال تولید محتوای "
    "در خصوص کتب هستیم. ولی نه در این چنل،‌ چرا که با کتب قاطی "
    "نشه. در چنل @ReferenceLibrary می‌تونید به این محتوا دسترسی "
    "داشته باشید. لازم به ذکر هست که تمامی ادمین‌های این چنل، همگی "
    "با علاقه، اشتیاق شخصی و بدون دریافت هزینه در این مجموعه "
    "فعالیت می‌کنند. چرا که ما هیچ درآمدی از این چنل‌ها نداشتیم و "
    "نخواهیم داشت.\n\n"
    "<b>هدف‌ها:</b>\n"
    "هدف این کانال‌، گردآوری بیشترین کتاب‌ها و راحت پیدا کردن "
    "کتاب‌هایی ست که در جستجوی آنیم.\n"
    "درکل ما اینجاییم تا در کنار هم بتونیم بیشتر و بیشتر مطالعه "
    "کنیم تا در نتیجه اون، بهتر فکر کنیم.\n"
    "شاید هم فقط برای تفریح کتاب خوندیم :)\n\n"
    "<b>نوع محتوا:</b>\n"
    "ما در حال حاضر ۲ نوع محتوا داریم:\n"
    "۱. آرشیو کتب (چنل اصلی). دسترسی از طریق چنل: @BOOKzMA\n"
    "۲. پست‌ها و محتوا درباره کتب: دسترسی از طریق چنل‌: "
    "@ReferenceLibrary\n\n"
    "<b>جامعه هدف:</b>\n"
    "هرکسی یک بار تو زندگیش کتاب خونده باشه،‌ این چنل به دردش "
    "می‌خوره! اگر دوست داشتین مارو به دوستان خودتون معرفی کنید "
    "تا اونا هم بیشتر و راحت‌تر کتاب بخونن.\n\n"
    "<b>قواعد کانال:</b>\n"
    "در اینجا به مرور فایل آپلود می‌شود. در نتیجه لطفا این چنل رو "
    "میوت کنید.\n"
    "متاسفانه خیلی نمی‌تونیم به درخواست‌های کتاب جوابی بدیم. "
    "چرا که ما هر چی فایل در اختیارمون داشته باشیم رو توی چنل "
    "آپلود می‌کنیم و شما هم با سرچ کردن می‌تونین دانلود کنین. در "
    "نتیجه درخواست کتاب بی‌معنی میشه. چون اگه اون کتاب رو داشتیم "
    "توی چنل می‌فرستادیم! برای همین گروه مرجع "
    "(https://t.me/TALKzMA) بیشتر برای حرف زدن درباره کتب هست، و "
    "نه درخواست کتاب.\n"
    "در چنل هیچ تبلیغاتی نداریم. لطفا برای تبلیغات پیام ندهید.\n\n"
    "<b>راه ارتباطی (پیشنهادات و انتقادات):</b>\n"
    "از طریق گروه با همه ادمین‌ها: @TALKzMA (برای سریع‌تر دیدن "
    "پیام شما لطفا توی پیام ارسالی در گروه @admin هم تگ کنید تا "
    "سریع‌تر ببنیم)\n\n"
    "@BOOKzMA"
)

TUTORIAL_FINDING_BOOKS = (
    "🔍 <b>پیدا کردن کتب</b>\n\n"
    "امروزه اینترنت به یک منبع بزرگ و جامع برای دسترسی به کتاب‌ها تبدیل شده است. در این پیام خواهیم گفت کتاب خود را چگونه پیدا کنید.\n"
    "➖➖➖➖➖➖➖➖\n"
    "<b>پیدا کردن کتب فارسی</b> 🇮🇷\n"
    "برای پیدا کردن کتب فارسی به صورت رایگان، بهترین فضای موجود تلگرام می‌باشد. کتابخانه مرجع سعی می‌کند تمام نیاز‌های کتب فارسی شما رو رفع کند. همچنین چنل‌های کتب زیادی در سراسر تلگرام فعالیت می‌کنند که می‌توانید از آنها هم استفاده کنید. در حالی که هدف ما گردآوری تمامی آن فایل‌ها در یک چنل به نام کتابخانه مرجع است.\n"
    "داخل چنل کتابخانه مرجع، نام فایل خود را جستجو کنید:\n"
    "@BOOKzMA\n"
    "چگونه در چنل بهینه جستجو کنم: https://t.me/c/1837298717/40\n"
    "➖➖➖➖➖➖➖➖\n"
    "<b>پیدا کردن کتب زبان اصلی</b> 🌐\n"
    "برای دسترسی به کتاب‌های زبان‌های دیگر، فضای اینترنت بهترین گزینه است. مانند آنچه ما در اینجا انجام می‌دهیم، افرادی در کشور خودشان نیز چنین تلاش‌هایی کرده‌اند؛ نمونه‌ای بارز از این افراد، آرون شوارتز (https://fa.wikipedia.org/wiki/آرون_سوارچ?wprov=sfla1) است.\n\n"
    "<b>مراحل اولیه، کتب بدون کپی‌رایت</b>\n"
    "1. فعال‌سازی VPN: پیش از شروع جستجو، مطمئن شوید که VPN شما فعال است.\n"
    "2. جستجوی مستقیم در گوگل: در ساده‌ترین حالت، نام کتاب و نویسنده را به انگلیسی در گوگل جستجو کنید. در انتهای جستجو، عبارت \"free download\" را اضافه کنید تا نتایج مرتبط با دانلود رایگان برایتان نمایش داده شود.\n"
    "3. استفاده از فیلترهای جستجو: یکی از روش‌های کارآمد در جستجو، استفاده از فیلترها است. به عنوان مثال، با وارد کردن عبارت Filetype:pdf 1984 در گوگل، تنها فایل‌های PDF کتاب \"1984\" نمایش داده می‌شوند. این کار به شما کمک می‌کند تا سریع‌تر به نتیجه دلخواه برسید.\n\n"
    "<b>روش اصلی (تقریبا همه کتب زبان اصلی)</b>\n"
    "خیلی از کتب کپی‌رایت دارن. پس داخل گوگل نمی‌تونید چیز خاصی پیدا کنید. اینجاست که میریم به سراغ Shadow Libraries (https://en.wikipedia.org/wiki/Shadow_library).\n"
    "به داخل سایت‌های زیر برید. نام کتابی که نیاز دارین رو سرچ و دانلود کنید.\n"
    "در ادامه بهترین سایت‌های Shadow Library رو خدمتتون معرفی خواهیم کرد:\n\n"
    "<b>• Direct Downloads / دانلود مستقیم:</b>\n\n"
    "<b>- Library Genesis:</b>\n"
    "libgen.li\n"
    "libgen.is\n"
    "libgen.st\n"
    "libgen.rs\n"
    "libgen.im\n\n"
    "<b>- Anna's Archive:</b>\n"
    "annas-archive.se\n"
    "annas-archive.org\n"
    "annas-archive.li\n\n"
    "<b>- Sci-Hub:</b>\n"
    "sci-hub.se\n"
    "sci-hub.st\n"
    "sci-hub.ru\n\n"
    "<b>- Z-Library:</b>\n"
    "z-lib.nl\n"
    "z-library.sk\n"
    "z-library.ec\n"
    "go-to-library.sk\n"
    "⭕️ Dark web (Z-Library in Dark web: http://bookszlibb74ugqojhzhg2a63w5i2atv5bqarulgczawnbmsb6s6qead.onion/) (Open with tor browser)\n\n"
    "<b>- Pdf coffee:</b>\n"
    "pdfcoffee.com\n\n"
    "<b>- Pdf drive:</b>\n"
    "pdfdrive.com\n\n"
    "<b>- Liber3</b>\n"
    "https://liber3.eth.limo/\n\n"
    "<b>- Internet Archive:</b>\n"
    "Archive.org\n\n"
    "<b>- Memory of the world:</b>\n"
    "library.memoryoftheworld.org\n\n"
    "<b>- Trantor:</b>\n"
    "trantor.is\n"
    "⭕️ Dark web (Trantor in Dark web: http://xfmro77i3lixucja.onion.sh/) (Open with tor browser)\n\n"
    "<b>- Ebooksz:</b>\n"
    "ebooksz.net\n\n"
    "<b>- Manybooks:</b>\n"
    "Manybooks.net\n\n"
    "<b>- Openlibrary:</b>\n"
    "openlibrary.org\n\n"
    "<b>- For coder (books about programming) (Just English 🇬🇧):</b>\n"
    "forcoder.su\n\n"
    "<b>- Lectulandia : (Just Spanish 🇪🇸)</b>\n"
    "ww3.lectulandia.co\n\n"
    "<b>- Ebiblioteca: (Just Spanish 🇪🇸)</b>\n"
    "ebiblioteca.org\n\n"
    "<b>- Lapirateca: (Just Spanish 🇪🇸)</b>\n"
    "lapirateca.com\n"
    "⭕️ Dark web (Lapirateca in Dark web: http://6upyqoz4kgpmteheo5w6paysqmz3wfo5s6jvknkwfsn5zwuzz3wbnhqd.onion/) (Open with tor browser)\n\n"
    "<b>- Ebookelo: (Just Spanish 🇪🇸)</b>\n"
    "ebookelo.com\n\n"
    "<b>- Rave Book Search:</b>\n"
    "ravebooksearch.com/#gsc.tab=0\n\n"
    "<b>- Mobilism: (Just English 🇬🇧)</b>\n"
    "Link (https://forum.mobilism.org/viewforum.php?f=120&sid=686b0720ef91c8d7a0e720fdcd66738a)\n\n"
    "<b>- Ebook hunter:</b>\n"
    "ebook-hunter.org\n\n"
    "<b>- Ocean of pdf:</b>\n"
    "oceanofpdf.com\n\n"
    "<b>- Flibusta: (Most Russian 🇷🇺)</b>\n"
    "flibusta.is\n\n"
    "<b>- The Anarchist Library:</b>\n"
    "theanarchistlibrary.org\n\n"
    "<b>- Librusec:</b>\n"
    "lib.rus.ec\n\n"
    "<b>• Torrent Downloads / دانلود تورنت:</b>\n\n"
    "<b>- Academic Torrents:</b>\n"
    "academictorrents.com\n\n"
    "<b>- Epublibre: (Just Spanish 🇪🇸)</b>\n"
    "epublibre.org\n\n"
    "<b>لینک مفید (لیست کامل‌تری از Shadow Library‌ها):</b>\n"
    "https://shadowlibraries.github.io/\n"
    "https://shadowlibraries.neocities.org/\n\n"
    "<b>روش باحال (کتب از داخل تلگرام)</b>\n"
    "وصل شدن به Zlib با ربات\n\n"
    "۱. یک ربات در @BotFather بسازید.\n"
    "۱.۱ وارد چت با @BotFather شوید و /start را بزنید.\n"
    "۱.۲ دستور /newbot را ارسال کنید.\n"
    "۱.۳ یک نام برای ربات بدهید.\n"
    "۱.۴ یک username که به bot ختم شود بدهید. مثلا @BOOKzMAbot\n"
    "۱.۵ ربات BotFather بعد از ساخت ربات به شما یک پیام میدهد که حاوی توکن (API Token) می‌باشد. کل آن پیام را کپی کنید. (این توکن رو به هیچکس ندهید)\n"
    "۲. به این لینک بروید: https://z-library.sk/z-access#telegram_bot_tab\n"
    "۳. یک اکانت بسازید و یا لاگین کنید.\n"
    "۴. دوباره توی اون صفحه دکمه Try it now رو بزنید.\n"
    "۵. متنی که کپی کرده بودین رو اونجا پیست کنید.\n"
    "۶. تبریک می‌گم. ربات کانکت شد!\n"
    "۷. حالا به ربات برگردین و نام کتابی که می‌خواهید رو برای ربات بفرستین تا ربات فایل کتاب رو براتون بفرسته.\n\n"
    "<b>از طریق اپلیکیشن</b>\n"
    "کتابخانه Zlib (https://z-library.sk/) اپلیکیشن داره که می‌تونید نصب کنید.\n\n"
    "دانلود برای لینوکس/ویندوز/مک: https://z-library.sk/z-access#desktop_app_tab\n"
    "دانلود برای اندروید: https://z-library.sk/z-access#android_app_tab\n"
    "از چنل: https://t.me/BOOKzMA/29888\n"
    "➖➖➖➖\n"
    "@BOOKzMA"
)

TUTORIAL_OPTIMAL_SEARCH = (
    "🎯 <b>راهنمای جستجوی بهینه در چنل کتابخانه مرجع</b>\n\n"
    "برای اینکه بتوانید سریع‌تر، دقیق‌تر و کامل‌تر کتاب موردنظرتان را در چنل پیدا کنید، چند نکته مهم و کاربردی وجود دارد.\n"
    "لطفاً قبل از جستجو، این راهنما را با دقت بخوانید تا بهترین نتیجه را بگیرید.\n\n"
    "<b>1. از کلمات کلیدی استفاده کنید</b>\n"
    "یکی از مهم‌ترین نکات این است که هنگام جستجو الزاماً اسم کامل کتاب را وارد نکنید.\n"
    "دلیلش اینکه بسیاری از کتاب‌ها چندین عنوان ترجمه‌ای مختلف دارند.\n\n"
    "مثال:\n"
    "کتاب Animal Farm با دو عنوان متفاوت منتشر شده است:\n"
    "«مزرعه حیوانات»\n"
    "«قلعه حیوانات»\n"
    "اگر فقط یکی از این نام‌ها را سرچ کنید، احتمال دارد نسخه دیگر را نبینید.\n\n"
    "✔️ بهترین روش:\n"
    "فقط یک کلمه کلیدی مشترک را وارد کنید.\n"
    "مثلا برای همین مثال، بنویسید: «حیوانات»\n"
    "با این کار، تمام ترجمه‌ها، چاپ‌ها و نسخه‌های موجود برای شما نمایان می‌شود.\n\n"
    "<b>2. اسم نویسنده را به چند شکل مختلف جستجو کنید</b>\n"
    "در فارسی، املای اسامی خارجی معمولاً به چند صورت نوشته می‌شود.\n"
    "بنابراین ممکن است نسخه‌های مختلف یک کتاب با املای متفاوتی از نام نویسنده ذخیره شده باشند.\n\n"
    "مثال: Eric Ries\n\n"
    "اریک ریس\n"
    "اریک ریز\n"
    "اریک رایس\n"
    "و حتی «اريک» (با کاف عربی)\n\n"
    "✔️ قبل از جستجو:\n"
    "یک‌بار نام نویسنده را در گوگل چک کنید تا تلفظ و املای صحیح یا رایج را بدانید.\n"
    "بعد همه شکل‌های احتمالی را داخل چنل امتحان کنید.\n"
    "این کار درصد پیدا شدن نسخه کامل‌تر یا ترجمه متفاوت را بسیار بالا می‌برد.\n\n"
    "<b>3. به تفاوت‌های نگارشی و تایپی فارسی دقت کنید</b>\n"
    "زبان فارسی تفاوت‌های تایپی زیادی دارد و همین تفاوت‌ها باعث می‌شود نتایج جستجو تغییر کند.\n"
    "در بسیاری از فایل‌ها، این اختلاف‌های کوچک باعث می‌شود یک نسخه پیدا نشود.\n\n"
    "موارد رایج:\n"
    "«آ» ↔️ «ا»\n"
    "«ی» ↔️ «ي» ↔️ «ئ»\n"
    "«ه» ↔️ «ة»\n"
    "نیم‌فاصله ↔️ بدون نیم‌فاصله\n"
    "«دانستی ها» ↔️ «دانستنیها» / «دانستنی‌ها»\n\n"
    "✔️ توصیه حرفه‌ای:\n"
    "برای هر کلمه‌ای که احتمال می‌دهید، یک‌بار ۲ تا ۳ مدل نوشتاری را امتحان کنید.\n\n"
    "<b>4. فینگلیش را هم امتحان کنید</b>\n"
    "بعضی از فایل‌ها به‌جای نام فارسی، با نام فینگلیش آپلود شده‌اند.\n\n"
    "مثال:\n"
    "«زیست» → Zist\n"
    "«روانشناسی» → Ravanshenasi\n"
    "«موفقیت» → Success یا Movafaghiat\n"
    "«شیمی» → Shimi\n"
    "حتی گاهی عنوان اصلی یا مخفف هم وجود دارد.\n\n"
    "✔️ پیشنهاد:\n"
    "هم کلمه فارسی و هم فینگلیش یا انگلیسی را تست کنید.\n\n"
    "<b>5. اعداد را فارسی و انگلیسی جستجو کنید</b>\n"
    "فقط کافی است شماره کتاب یا جلد با نوع دیگری ذخیره شده باشد و شما نبینید.\n\n"
    "مثال:\n"
    "۱۴۰۳ ↔️ 1403\n"
    "جلد دو ↔️ جلد 2 ↔️ جلد ۲\n"
    "۲۰۲۴ ↔️ 2024\n\n"
    "✔️ همیشه هر دو حالت فارسی و انگلیسی را امتحان کنید.\n\n"
    "<b>6. بخشی از عنوان را سرچ کنید</b>\n"
    "اگر اسم کتاب طولانی است یا دقیقاً یادتان نیست:\n\n"
    "مثال:\n"
    "«هنر شفاف اندیشیدن»\n"
    "– سرچ کنید: «شفاف»\n"
    "– یا «اندیشیدن»\n"
    "– یا «هنر شفاف»\n"
    "گاهی فقط یک کلمه کوچک، تمام نسخه‌ها را نشان می‌دهد.\n\n"
    "<b>7. اسم کتاب یا نویسنده را به انگلیسی نیز امتحان کنید</b>\n"
    "بسیاری از فایل‌ها با نام اصلی ذخیره شده‌اند:\n\n"
    "مثال‌ها:\n"
    "1984\n"
    "Crime and Punishment\n"
    "The Power of Habit\n"
    "Rich Dad Poor Dad\n\n"
    "گاهی بهترین نتیجه با انگلیسی به دست می‌آید.\n\n"
    "<b>8. موضوع، ژانر یا دسته‌بندی را جستجو کنید</b>\n"
    "اگر نام دقیق را نمی‌دانید، فقط موضوع را سرچ کنید:\n\n"
    "رمان عاشقانه\n"
    "فلسفه\n"
    "روانشناسی\n"
    "داستان کوتاه\n"
    "مدیریت\n"
    "توسعه فردی\n"
    "جنایی\n"
    "تاریخی\n\n"
    "این روش برای افرادی که به دنبال «پیدا کردن یک کتاب خوب» هستند عالی است.\n\n"
    "<b>9. به سراغ اسم مترجم، ناشر یا انتشارات بروید</b>\n"
    "بسیاری از نسخه‌های ارزشمند با نام مترجم یا ناشر تگ شده‌اند.\n\n"
    "مثال:\n"
    "نشر چشمه\n"
    "انتشارات نی\n"
    "نشر آگاه\n"
    "انتشارات ققنوس\n"
    "ترجمه گلی امامی\n"
    "ترجمه صالح حسینی\n\n"
    "گاهی با سرچ مترجم، نسخه‌های دقیق‌تر پیدا می‌شود.\n\n"
    "<b>10. اگر کتاب جلد، سری یا شماره دارد، همه حالت‌ها را امتحان کنید</b>\n\n"
    "مثال:\n"
    "هری پاتر ۴ ↔️ هری پاتر 4 ↔️ Harry Potter 4\n"
    "شیمی 1 ↔️ شیمی یک ↔️ Shimi 1\n"
    "جنگ و صلح جلد ۲ ↔️ جنگ و صلح 2\n\n"
    "<b>11. غلط‌های املایی رایج را هم در نظر بگیرید</b>\n"
    "بسیاری از فایل‌ها با غلط املایی ذخیره شده‌اند.\n\n"
    "مثال:\n"
    "«دن کیشوت» ↔️ «دون کیشوت»\n"
    "«سقراط» ↔️ «سغراط»\n"
    "«داستایوفسکی» ↔️ «داستایفسکی» ↔️ «دوستایوفسکی»\n"
    "«گورکی» ↔️ «گرکی»\n"
    "«ژان ژاک روسو» ↔️ «روسو»\n"
    "«مارکز» ↔️ «مارکس»\n"
    "«کیمیاگر» ↔️ «کیمیا گر»\n\n"
    "گاهی همین اشتباه باعث کشف فایل‌های جدید می‌شود.\n\n"
    "<b>12. چندین روش را با هم ترکیب کنید</b>\n\n"
    "مثال حرفه‌ای برای کتاب «قدرت عادت»:\n\n"
    "عادت\n"
    "قدرت\n"
    "Power\n"
    "Habit\n"
    "The Power of Habit\n"
    "چارلز\n"
    "داهیگ / Duhigg\n\n"
    "ترکیب این‌ها باعث می‌شود هیچ فایلی از دست نرود.\n\n"
    "@BOOKzMA"
)

TUTORIAL_FILE_ISSUES = (
    "📂 <b>راهنمای باز نشدن برخی از فایل‌های چنل</b>\n\n"
    "به فرمت فایل‌ها دقت کنید. (پسوندی که بعد از . (نقطه) تو فایل هست. مثلا 1984.pdf فرمتش pdf هست.)\n\n"
    "برای باز کردن فایل‌ها نرم‌افزار مورد نیاز رو نصب کنید.\n\n"
    "<b>فرمت PDF</b>\n"
    "این فرمت رو با PDF Reader و یا پی‌دی‌اف خوان باز کنید.\n"
    "برای اندروید:\n"
    "PRO PDF Reader (Farsroid): https://www.farsroid.com/pro-pdf-reader/\n"
    "Adobe Acrobat Reader Full (Farsroid): https://www.farsroid.com/adobe-reader/\n"
    "برای iOS:\n"
    "Adobe Acrobat Reader: Edit PDF: https://apps.apple.com/us/app/adobe-acrobat-reader-edit-pdf/id469337564\n"
    "برای لینوکس:\n"
    "Evince PDF Viewer:\n"
    "Ubuntu, Linux Mint, Debian:\n"
    "$ sudo apt install evince\n\n"
    "Fedora:\n"
    "$ sudo dnf install evince\n\n"
    "Arch Linux and Manjaro:\n"
    "$ sudo pacman -S evince\n\n"
    "برای ویندوز:\n"
    "Adobe Acrobat (soft98): https://soft98.ir/software/pdf/2932-دانلود-اکروبات-ریدر-پرو.html\n\n"
    "<b>فرمت Epub</b>\n\n"
    "برای اندروید:\n"
    "Moon+ Reader Pro (Farsroid): https://www.farsroid.com/moon-plus-reader-pro/\n"
    "برای iOS:\n"
    "Apple books: https://apps.apple.com/us/app/apple-books/id364709193\n"
    "Epub Reader: https://apps.apple.com/us/app/epub-reader-read-epub-chm-txt/id1296870631\n"
    "برای لینوکس:\n"
    "Foliate EPUB Reader:\n"
    "Ubuntu, Linux Mint, Debian:\n"
    "$ sudo apt install foliate\n\n"
    "Fedora:\n"
    "$ sudo dnf install foliate\n\n"
    "Arch Linux and Manjaro:\n"
    "$ sudo pacman -S foliate\n\n"
    "برای ویندوز:\n"
    "Adobe Digital Editions (soft98): https://soft98.ir/software/office/2883-adobe-digital-editions.html\n\n"
    "<b>فرمت RAR</b>\n\n"
    "برای اندروید:\n"
    "RAR (Play Store): https://play.google.com/store/apps/details?id=com.rarlab.rar\n"
    "RAR for Android (Farsroid): https://www.farsroid.com/rar-for-android/\n\n"
    "برای ویندوز:\n"
    "WinRAR (soft98): https://soft98.ir/software/compress/21-winrar-full.html\n\n"
    "اگر باز کردن این فرمت پسوورد می‌خواد از این راهنما استفاده کنید: https://t.me/BOOKzMA/42\n\n"
    "<b>فرمت apk</b>\n"
    "قابل نصب فقط بر روی اندروید\n\n"
    "نکته^^ اگر مجبور نیستید، از نصب فایل‌های apk خودداری کنید. ممکن است تعداد کمی مشکلات امنیتی داشته باشن.\n\n"
    "<b>فرمت exe</b>\n"
    "قابل نصب روی ویندوز\n"
    "همچنین می‌تونید با wine روی لینوکس هم نصبش کنید\n\n"
    "<b>فرمت zip</b>\n"
    "گاهی فایل‌های کتاب در این فرمت فشرده شده‌اند. فایل‌ها را استخراج یا اکسترکت کنید.\n"
    "اگر پسوورد می‌خواد از این راهنما استفاده کنید: https://t.me/BOOKzMA/42\n\n"
    "اگر باز هم فایلی رو نتونستید باز کنید، داخل گروه بگین تا راهنمایی کنیم: @TALKzMA\n\n"
    "@BOOKzMA"
)

TUTORIAL_PASSWORD_FILES = (
    "🔐 <b>فایل‌هایی که پسوورد دارن</b>\n\n"
    "گاهی یک سری از فایل‌های کتب، در فرمت‌های zip, rar، ... رمزگذاری شدن.\n\n"
    "برای باز کردن این فایل‌ها نیاز به پسوورد دارید.\n"
    "اگر پسوورد در کپشن فایل موجود نبود از این روش استفاده کنید:\n\n"
    "احتمال ۹۹ درصد، در نام فایل دانلودی ایدی یک چنل یا آدرس سایتی هست.\n"
    "در ۹۰ درصد موارد اون ایدی پسوورد هست.\n\n"
    "مثال یک فایل دانلود کردیم با نام زیر:\n"
    "مزرعه_حیوانات_@Channel.rar\n\n"
    "برای این فایل، پسوورد‌های زیر رو امتحان می‌کنیم:\n"
    "@Channel\n"
    "@channel\n\n"
    "در واقع ایدی چنلی که این فایل رو رمزگذاری کردن رو در اکثر موارد بزنیم فایل باز میشه.\n\n"
    "اگر باز هم نشد، لطفا در گروه بگین تا ما کمکتون کنیم:\n"
    "@TALKzMA\n\n"
    "@BOOKzMA"
)

TUTORIAL_BOT_USAGE = (
    "🤖 <b>نحوه استفاده از ربات BOOKzMA</b>\n\n"
    "ربات BOOKzMA ابزاری کامل برای مدیریت مطالعه، پیدا کردن کتاب و "
    "مطالعه گروهی است. در اینجا ویژگی‌های اصلی را به صورت خلاصه می‌بینید:\n\n"
    "<b>🏠 خانه</b>\n"
    "نمایش استریک مطالعه، رکورد، تقویم ۷ روزه و کتاب‌های در حال خواندن. "
    "با دکمهٔ «امروز خوندم» مطالعه روزانه را ثبت کنید.\n\n"
    "<b>📖 ثبت مطالعه</b>\n"
    "کتاب به کتابخانه اضافه کنید، تعداد کل صفحات را تعیین کنید و هر روز "
    "صفحات خوانده‌شده را ثبت کنید. ربات پیشرفت، درصد و پیش‌بینی اتمام را محاسبه می‌کند.\n\n"
    "<b>📚 کتاب‌های من</b>\n"
    "مدیریت تمام کتاب‌ها: در حال مطالعه، تمام‌شده، برنامه‌ریزی‌شده و آرشیو. "
    "برای هر کتاب: ثبت صفحات، یادداشت، دیدن هم‌خوان‌ها و یادداشت‌های اجتماعی.\n\n"
    "<b>🔎 پیدا کردن کتاب (جستجوی کاتالوگ)</b>\n"
    "جستجو در آرشیو کانال @BOOKzMA. نتایج با نام فایل، فرمت، حجم و پیش‌نمایش کپشن نمایش داده می‌شود. "
    "می‌توانید فایل را دانلود کنید یا با یک دکمه به کتابخانه خود اضافه کنید.\n\n"
    "<b>📊 بینش‌ها (Insights)</b>\n"
    "کارت تصویری خلاصه هفتگی، فعال/غیرفعال‌سازی ارسال خودکار هر شنبه. "
    "نقشه حرارتی و خلاصه سال (Wrapped) در حال توسعه.\n\n"
    "<b>🪥 مسباک</b>\n"
    "استریک روزانه برای عادت‌های دیگر (ورزش، یادگیری زبان، …). "
    "هدف روزانه (۱ تا ۵ نوبت)، یادآور جداگانه، رفیق مسباک، چالش و لیگ.\n\n"
    "<b>🤝 رفیق مطالعه / رفیق مسباک</b>\n"
    "دعوت دوست با لینک یک‌بارمصرف یا پیدا کردن رفیق ناشناس. "
    "تلنگر روزانه (یک‌بار در روز) برای یادآوری هم‌دیگر.\n\n"
    "<b>🏅 لیدربورد</b>\n"
    "رتبه‌بندی استریک کاربران. می‌توانید از لیدربورد خارج شوید یا در آن بمانید.\n\n"
    "<b>💬 پشتیبانی</b>\n"
    "ارسال تیکت با دسته‌بندی (باگ، ایده، سوال، بازخورد، دیگر). "
    "مدیران در چت خصوصی پاسخ می‌دهند.\n\n"
    "<b>⚙️ تنظیمات</b>\n"
    "یادآورها، منطقه زمانی، حضور در لیدربورد، حذف حساب.\n\n"
    "💡 <b>نکته:</b> تمام ویژگی‌ها در چت خصوصی با ربات در دسترس هستند. "
    "جستجوی کاتالوگ فقط در چت خصوصی کار می‌کند."
)

TUTORIAL_INLINE_SEARCH = (
    "🔎 <b>جستجوی این‌لاین (Inline Search)</b>\n\n"
    "ربات از حالت این‌لاین تلگرام پشتیبانی می‌کند. این یعنی می‌توانید "
    "مستقیم در هر چت (شخصی، گروه، کانال) بدون ورود به ربات، کتاب جستجو کنید.\n\n"
    "<b>چگونه کار می‌کند؟</b>\n"
    "۱. در هر چت تلگرام، در نوار تایپ پیام، یوزرنیم ربات را تایپ کنید "
    "و یک فاصله بگذارید: <code>@BOOKzMAbot </code>\n"
    "۲. عبارت جستجو را بنویسید (مثلاً: <code>@BOOKzMAbot 1984</code> یا "
    "<code>@BOOKzMAbot هنر شفاف اندیشیدن</code>)\n"
    "۳. نتایج به صورت لیست زیر نوار تایپ ظاهر می‌شوند.\n"
    "۴. روی نتیجه دلخواه بزنید تا فایل مستقیماً در چت ارسال شود.\n\n"
    "<b>نکات مهم:</b>\n"
    "• جستجوی این‌لاین در کانال‌های کتاب (@BOOKzMA و @ReferenceLibrary) انجام می‌شود.\n"
    "• نیازی نیست وارد ربات شوید؛ در هر چتی کار می‌کند.\n"
    "• برای گروه‌ها: اگر ربات عضو گروه باشد، همه اعضا می‌توانند از این‌لاین استفاده کنند.\n"
    "• حداکثر ۵۰ نتیجه نمایش داده می‌شود.\n"
    "• برای دریافت فایل، فقط روی نتیجه بزنید؛ فایل بلافاصله در چت جاری ارسال می‌شود.\n\n"
    "<b>مثال‌های جستجو:</b>\n"
    "• <code>@BOOKzMAbot دایو</code> — کتاب‌های دایو\n"
    "• <code>@BOOKzMAbot 1984</code> — کتاب ۱۹۸۴\n"
    "• <code>@BOOKzMAbot روانشناسی</code> — کتاب‌های موضوعی\n"
    "• <code>@BOOKzMAbot ترجمۀ صالح حسینی</code> — با نام مترجم\n\n"
    "💡 <b>نکته:</b> اگر ربات در گروه شما عضو نیست، ابتدا آن را به گروه اضافه کنید "
    "(راهنمای «اضافه کردن ربات به گروه» را ببینید)."
)

TUTORIAL_ADD_TO_GROUP = (
    "➕ <b>اضافه کردن ربات به گروه</b>\n\n"
    "برای استفاده از قابلیت‌های گروهی ربات (جستجوی این‌لاین در گروه، "
    "کتابدار گروه، و…)، باید ربات را به گروه خود اضافه کنید.\n\n"
    "<b>مراحل اضافه کردن:</b>\n"
    "۱. به تنظیمات گروه بروید (نام گروه را در بالای صفحه بزنید).\n"
    "۲. گزینه «افزودن اعضا» یا «ادمین‌ها» را انتخاب کنید.\n"
    "۳. در جستجو، یوزرنیم ربات را تایپ کنید: <code>@BOOKzMAbot</code>\n"
    "۴. ربات را به عنوان عضو (یا ادمین برای کتابدار گروه) اضافه کنید.\n\n"
    "<b>دسترسی‌های پیشنهادی:</b>\n"
    "• برای جستجوی این‌لاین در گروه: عضویت ساده کافی است.\n"
    "• برای کتابدار گروه (Group Librarian): ربات باید <b>ادمین</b> باشد "
    "تا بتواند پیام‌ها را ببیند و به /search پاسخ دهد.\n"
    "   - ادمین کردن: در تنظیمات گروه → ادمین‌ها → افزودن ادمین → @BOOKzMAbot\n"
    "   - دسترسی‌های لازم: خواندن پیام‌ها، حذف پیام‌ها (اختیاری برای مدیریت).\n\n"
    "<b>قابلیت‌های групی:</b>\n"
    "• <b>جستجوی این‌لاین:</b> همه اعضا با <code>@BOOKzMAbot عبارت</code> کتاب پیدا می‌کنند.\n"
    "• <b>کتابدار گروه (/search):</b> ادمین‌ها با /bookzma تنظیمات را مدیریت می‌کنند. "
    "حالت‌های تشخیص: فقط /search، دستور + عبارت‌های آماده، هر پیام.\n"
    "• <b>موضوع‌ها (Forum):</b> در گروه‌های فروم، تاپیک‌ها جداگانه قابل تنظیم هستند.\n\n"
    "💡 <b>نکته:</b> ربات هیچ پیامی از گروه ذخیره نمی‌کند و حریم خصوصی اعضا محفوظ است. "
    "فقط برای پاسخ به دستورات و جستجوی کتاب عمل می‌کند."
)

HELP_TEXT = (
    "📚 <b>راهنمای کامل BOOKzMA</b>\n\n"
    "ربات مطالعه، پیدا کردن کتاب و مدیریت کتابخانه شخصی\n\n"
    "<b>🎯 دستورات اصلی:</b>\n"
    "• <code>/start</code> — شروع و منوی اصلی\n"
    "• <code>/help</code> — این راهنما\n"
    "• <code>/profile</code> — پروفایل و استریک\n"
    "• <code>/mesbak</code> — بخش مسباک\n"
    "• <code>/bookzma</code> — وضعیت کتابدار گروه (فقط در گروه)\n\n"
    "<b>📋 منوی اصلی (دکمه‌های پایین):</b>\n"
    "• <b>📖 ثبت مطالعه</b> — ثبت صفحهٔ امروز\n"
    "• <b>📚 کتاب‌های من</b> — کتابخانه شخصی\n"
    "• <b>🔎 پیدا کردن کتاب</b> — جستجو در کاتالوگ کانال\n"
    "• <b>••• بیشتر</b> — دسترسی به:\n"
    "  – 👤 پروفایل و لیدربورد\n"
    "  – 🤝 رفیق مطالعه\n"
    "  – 🪥 مسباک\n"
    "  – 📊 خلاصهٔ هفتگی و بینش‌ها\n"
    "  – 💬 پشتیبانی\n"
    "  – 📚 آموزش‌ها و راهنماها\n"
    "  – 💚 حمایت از پروژه\n\n"
    "<b>🔍 جستجوی کتاب (چند روش):</b>\n"
    "۱. <b>در ربات (چت خصوصی):</b> دکمهٔ «پیدا کردن کتاب» → تایپ عبارت\n"
    "۲. <b>این‌لاین (هر چتی):</b> <code>@BOOKzMAbot عبارت</code>\n"
    "۳. <b>در گروه:</b> اگر ربات ادمین باشد، <code>/search عبارت</code> یا عبارت طبیعی\n\n"
    "<b>🤖 ویژگی‌های پیشرفته:</b>\n"
    "• <b>یادآور:</b> ساعت دلخواه برای یادآوری مطالعه روزانه\n"
    "• <b>فریز استریک:</b> حفظ استریک در روزهای ocupada\n"
    "• <b>بکاپ:</b> ذخیره و بازیابی داده‌ها\n"
    "• <b>هم‌خوانی:</b> دیدن پیشرفت دیگران روی کتاب مشترک\n"
    "• <b>یادداشت اجتماعی:</b> اشتراک‌گذاری نظرات در کتاب\n\n"
    "<b>📚 آموزش‌های کامل:</b>\n"
    "از منوی «••• بیشتر» → «📚 آموزش‌ها» برای دیدن راهنماهای تفصیلی:\n"
    "• لینک‌های مهم مجموعه\n"
    "• معرفی کتابخانه مرجع\n"
    "• پیدا کردن کتب (شامل سایت‌های Shadow Library)\n"
    "• جستجوی بهینه در چنل\n"
    "• باز نشدن فایل‌ها و فرمت‌ها\n"
    "• فایل‌های پسوورد‌دار\n"
    "• نحوه استفاده از ربات (این متن)\n"
    "• جستجوی این‌لاین\n"
    "• اضافه کردن ربات به گروه\n\n"
    "💬 <b>پشتیبانی:</b> از منوی بیشتر → پشتیبانی تیکت بزنید.\n"
    "🌐 <b>کانال‌ها:</b> @BOOKzMA (آرشیو) | @ReferenceLibrary (محتوا) | @TALKzMA (گروه)\n\n"
    "@BOOKzMA"
)
