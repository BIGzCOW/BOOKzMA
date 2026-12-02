from aiogram.enums import ButtonStyle
from aiogram.types import (
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    KeyboardButton,
    ReplyKeyboardMarkup,
)
from urllib.parse import quote, urlencode

from BOOKzMA import texts
from BOOKzMA.constants import (
    DELETE_REASONS,
    MAX_REMINDERS,
    MESBAK_PRESET_TIMES,
    PRESET_TIMES,
    TIMEZONES,
)
from BOOKzMA.services.catalog_text import strip_channel_handles
from BOOKzMA.utils import fa


def _btn(text: str, data: str, style: ButtonStyle | None = None) -> InlineKeyboardButton:
    danger_prefixes = (
        "account_del:go",
        "book:archive",
        "book:archive_go:",
        "broadcast:cancel",
        "buddy:end:",
        "admin:restore_ready:",
        "admin:restore_ask:",
        "mesbak:buddy:random:leave",
        "mesbak:buddy:end:",
        "mesbak:challenge:cancel",
        "mesbak:exit",
        "rem_del:",
        "support:block:",
        "support:close:",
        "support:close_confirm:",
        "support:close_skip:",
    )
    success_prefixes = (
        "account_restore",
        "book:add",
        "book:author_skip",
        "book:log:",
        "book:restore:",
        "book:set_pages:",
        "broadcast:start:",
        "catalog:add:",
        "catalog:download:",
        "check_join",
        "mesbak:done:",
        "mesbak:buddy:invite",
        "mesbak:buddy:nudge",
        "mesbak:buddy:random:join",
        "mesbak:challenge:start:",
        "mesbak:settime:",
        "mesbak:customtime:",
        "mesbak:join:",
        "onb:",
        "read",
        "support:continue:",
        "support:reply:",
        "support:reopen:",
        "support:ticket",
        "admin:backup_now",
        "admin:freeze:confirm:",
        "buddy:join",
    )
    if style is None:
        if data.startswith(danger_prefixes):
            style = ButtonStyle.DANGER
        elif data.startswith(success_prefixes):
            style = ButtonStyle.SUCCESS
        else:
            style = ButtonStyle.PRIMARY
    return InlineKeyboardButton(text=text, callback_data=data, style=style.value)


def _link_btn(text: str, url: str) -> InlineKeyboardButton:
    return InlineKeyboardButton(text=text, url=url)


def _chunk(items: list, size: int) -> list[list]:
    return [items[i : i + size] for i in range(0, len(items), size)]


def join_kb(missing: list[str]) -> InlineKeyboardMarkup:
    rows = [[_link_btn(f"عضویت در {ch}", f"https://t.me/{ch.lstrip('@')}")] for ch in missing]
    rows.append([_btn("✅ عضو شدم", "check_join")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def home_kb(
    read_today: bool,
    mesbak_active: bool = False,
    reading_books: list[tuple[int, str]] | None = None,
) -> InlineKeyboardMarkup:
    if read_today:
        rows = [
            [_btn("📚 کتاب‌های من", "books")],
            [_btn("📊 مشاهدهٔ پیشرفت", "insights")],
        ]
    else:
        rows = [[_btn("📖 امروز خوندم", "read", ButtonStyle.SUCCESS)]]
        if mesbak_active:
            rows.append([_btn("🪥 ادامهٔ رکورد مسباک", "mesbak:open")])
    if reading_books is not None:
        for book_id, title in reading_books[:3]:
            short_title = title.strip()
            if len(short_title) > 28:
                short_title = f"{short_title[:27].rstrip()}…"
            rows.append([_btn(f"📖 ثبت صفحه · {short_title}", f"book:log:{book_id}")])
        if not reading_books and not read_today:
            rows.append([_btn("📚 انتخاب کتاب", "books")])
        elif len(reading_books) > 3:
            rows.append([_btn("📚 دیدن همهٔ کتاب‌ها", "books")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


MAIN_PRIMARY_LABELS = [
    f"📖 {texts.LOG_READING}",
    f"📚 {texts.LIBRARY}",
    f"🔎 {texts.SEARCH}",
]


def menu_kb(
    is_admin: bool = False, *, contextual: list[str] | None = None
) -> ReplyKeyboardMarkup:
    primary_rows = [
        [KeyboardButton(text=label) for label in MAIN_PRIMARY_LABELS[:2]],
        [KeyboardButton(text=label) for label in MAIN_PRIMARY_LABELS[2:]],
    ]
    if contextual is None:
        contextual_row = [
            KeyboardButton(text=f"🏠 {texts.HOME_LABEL}"),
            KeyboardButton(text=f"••• {texts.MORE_LABEL}"),
        ]
    else:
        contextual_row = [KeyboardButton(text=label) for label in contextual]
        contextual_row.append(KeyboardButton(text=f"🏠 {texts.HOME_LABEL}"))
        contextual_row.append(KeyboardButton(text=f"••• {texts.MORE_LABEL}"))
    return ReplyKeyboardMarkup(
        keyboard=[*primary_rows, contextual_row], resize_keyboard=True
    )


def profile_menu_kb(opt_out: bool) -> ReplyKeyboardMarkup:
    toggle_text = "➕ حضور در لیدربورد" if opt_out else "➖ خروج از لیدربورد"
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="⚙️ تنظیمات")],
            [KeyboardButton(text=toggle_text)],
            [KeyboardButton(text="📊 بینش مطالعه")],
            [KeyboardButton(text="👥 هم‌خوانی")],
            [KeyboardButton(text="🗑 حذف حساب")],
            [KeyboardButton(text=f"🏠 {texts.HOME_LABEL}")],
        ],
        resize_keyboard=True,
    )


def profile_settings_menu_kb() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="⏰ یادآورها")],
            [KeyboardButton(text="🌍 منطقه زمانی")],
            [KeyboardButton(text="🔙 پروفایل")],
            [KeyboardButton(text=f"🏠 {texts.HOME_LABEL}")],
        ],
        resize_keyboard=True,
    )


def more_menu_kb(is_admin: bool = False) -> ReplyKeyboardMarkup:
    rows = [
        [KeyboardButton(text="👤 پروفایل"), KeyboardButton(text="🤝 رفیق مطالعه")],
        [KeyboardButton(text="🪥 مسباک"), KeyboardButton(text="📊 خلاصهٔ هفتگی")],
        [KeyboardButton(text=f"📊 {texts.INSIGHTS}"), KeyboardButton(text="🏅 لیدربورد")],
        [KeyboardButton(text="💬 پشتیبانی"), KeyboardButton(text="💚 حمایت از پروژه")],
    ]
    if is_admin:
        rows.append([KeyboardButton(text="⚙️ مدیریت ربات")])
    rows.append([KeyboardButton(text=f"🏠 {texts.HOME_LABEL}")])
    return ReplyKeyboardMarkup(keyboard=rows, resize_keyboard=True)


def bookshelf_kb(
    items: list[tuple[int, str, str]],
    *,
    page: int,
    has_previous: bool,
    has_next: bool,
    can_add: bool,
    archived: bool = False,
    archived_count: int = 0,
) -> InlineKeyboardMarkup:
    rows = [
        [
            _btn(
                f"{'📖' if status == 'reading' else '🕒' if status == 'planned' else '✅'} "
                f"{strip_channel_handles(title)[:32]}",
                f"book:open:{book_id}",
            )
        ]
        for book_id, title, status in items
    ]
    if archived:
        rows.append([_btn("📚 کتاب‌های من", "books")])
    else:
        if can_add:
            rows.append([_btn("➕ افزودن کتاب", "book:add")])
        rows.append([_btn("🔎 جست‌وجو در کانال کتاب", "catalog:search")])
        rows.append([_btn(f"🗄 آرشیو کتاب‌ها ({archived_count})", "books:archive")])
    pagination = []
    if has_previous:
        pagination.append(
            _btn("قبلی", f"books:archive:p:{page - 1}" if archived else f"books:p:{page - 1}")
        )
    if has_next:
        pagination.append(
            _btn("بعدی", f"books:archive:p:{page + 1}" if archived else f"books:p:{page + 1}")
        )
    if pagination:
        rows.append(pagination)
    rows.append([_btn("🏠 منوی اصلی", "home")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def books_cancel_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[[_btn("🔙 انصراف", "books")]])


def book_author_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [_btn("رد کردن نام نویسنده", "book:author_skip")],
            [_btn("🔙 انصراف", "books")],
        ]
    )


def book_detail_kb(book_id: int, status: str) -> InlineKeyboardMarkup:
    return book_detail_with_pages_kb(book_id, status, has_page_count=True)


def book_detail_with_pages_kb(
    book_id: int,
    status: str,
    *,
    has_page_count: bool,
    has_note: bool = False,
    catalog_message_id: int | None = None,
    catalog_url: str | None = None,
) -> InlineKeyboardMarkup:
    rows = []
    if status == "archived":
        rows.append([_btn("↩️ بازگردانی به کتابخانه", f"book:restore:{book_id}")])
    elif status in {"planned", "reading", "finished"}:
        if status == "reading" and has_page_count:
            rows.append([_btn("📖 ثبت صفحات مطالعه‌شده", f"book:log:{book_id}")])
        elif status == "planned":
            rows.append([_btn("📄 تعیین تعداد صفحات", f"book:set_pages:{book_id}")])
        rows.append([_btn("🗄 آرشیو کتاب", f"book:archive:{book_id}")])
    note_label = "📝 دیدن یادداشت" if has_note else "📝 افزودن یادداشت"
    rows.append([_btn(note_label, f"book:note:{book_id}")])
    rows.append([_btn("📚 کتاب‌هاب", f"bookhub:main:{book_id}")])
    rows.append([_btn("👥 هم‌خوان‌ها", f"social:readers:{book_id}")])
    rows.append([_btn("✍️ یادداشت اجتماعی", f"social:notes:{book_id}")])
    rows.append([_btn("🔙 کتابخانه من", "books")])
    if catalog_message_id is not None:
        rows.insert(0, [_btn("📥 دریافت فایل", f"catalog:download:{catalog_message_id}")])
    if catalog_url is not None:
        rows.insert(
            1 if catalog_message_id is not None else 0,
            [_link_btn("🔗 دیدن پست کانال", catalog_url)],
        )
    return InlineKeyboardMarkup(inline_keyboard=rows)


def book_note_kb(book_id: int, has_note: bool) -> InlineKeyboardMarkup:
    rows = [[_btn("✏️ ویرایش یادداشت", f"book:note:edit:{book_id}")]]
    if has_note:
        rows.append([_btn("🗑 پاک‌کردن یادداشت", f"book:note:clear:{book_id}")])
    rows.append([_btn("🔙 برگشت به کتاب", f"book:open:{book_id}")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def book_note_cancel_kb(book_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[[_btn("🔙 انصراف", f"book:note:{book_id}")]])


def catalog_search_cancel_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[[_btn("🔙 کتابخانه من", "books")]])


def catalog_results_kb(
    items: list[tuple[int, str]], *, offset: int, has_previous: bool, has_next: bool
) -> InlineKeyboardMarkup:
    rows = [
        [
            _btn(
                f"📚 {fa(index)}. {strip_channel_handles(file_name)[:35]}",
                f"catalog:open:{message_id}",
            )
        ]
        for index, (message_id, file_name) in enumerate(items, start=offset + 1)
    ]
    pagination = []
    if has_previous:
        pagination.append(_btn("قبلی", f"catalog:p:{max(0, offset - 6)}"))
    if has_next:
        pagination.append(_btn("بعدی", f"catalog:p:{offset + 6}"))
    if pagination:
        rows.append(pagination)
    rows.append([_btn("🔎 جست‌وجوی تازه", "catalog:search")])
    rows.append([_btn("📚 کتابخانه من", "books")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def catalog_entry_kb(
    message_id: int, channel_url: str, bot_file_id: str | None
) -> InlineKeyboardMarkup:
    rows = [
        [_btn("➕ افزودن به کتابخانه من", f"catalog:add:{message_id}")],
        [_btn("📥 دریافت فایل", f"catalog:download:{message_id}")],
        [_link_btn("🔗 دیدن پست کانال", channel_url)],
    ]
    rows.append([_btn("🔙 نتیجه‌های جست‌وجو", "catalog:back")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def book_archive_confirm_kb(book_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [_btn("بله، آرشیو شود", f"book:archive_go:{book_id}")],
            [_btn("🔙 برگشت", f"book:open:{book_id}")],
        ]
    )


def profile_kb(opt_out: bool, mesbak_active: bool = False) -> InlineKeyboardMarkup:
    toggle_text = "➖ خروج از لیدربورد" if not opt_out else "➕ حضور در لیدربورد"
    rows = [
        [
            _btn(
                toggle_text,
                "leaderboard:toggle",
                ButtonStyle.SUCCESS if opt_out else ButtonStyle.DANGER,
            )
        ],
        [_btn("🏅 لیدربورد استریک", "leaderboard")],
        [_btn("📊 بینش مطالعه", "insights")],
        [_btn("👥 تنظیمات هم‌خوانی", "social:profile")],
    ]
    if mesbak_active:
        rows.append([_btn("🪥 استریک مسباک", "mesbak:open")])
    rows.extend([[_btn("🗑 حذف حساب", "account_del:start")], [_btn("🏠 منوی اصلی", "home")]])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def leaderboard_kb(opt_out: bool) -> InlineKeyboardMarkup:
    toggle_text = "➖ خروج از لیدربورد" if not opt_out else "➕ حضور در لیدربورد"
    return InlineKeyboardMarkup(inline_keyboard=[[_btn(toggle_text, "leaderboard:toggle")]])


def account_delete_warn_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [_btn("ادامه می‌دم", "account_del:why")],
            [_btn("🔙 انصراف", "account_del:cancel")],
        ]
    )


def account_delete_reasons_kb() -> InlineKeyboardMarkup:
    buttons = [
        _btn(label, f"account_del:reason:{i}") for i, (_code, label) in enumerate(DELETE_REASONS)
    ]
    rows = _chunk(buttons, 2)
    rows.append([_btn("🔙 انصراف", "account_del:cancel")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def account_delete_type_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[[_btn("🔙 انصراف", "account_del:cancel")]])


def account_delete_final_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [_btn("بله، همه‌چیز پاک شود", "account_del:go")],
            [_btn("🔙 انصراف", "account_del:cancel")],
        ]
    )


def restore_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[[_btn("شروع", "account_restore")]])


def support_kb(github_url: str, support_url: str) -> InlineKeyboardMarkup:
    rows = [[_btn("✉️ ارسال پیام به پشتیبانی", "support:ticket")]]
    if github_url:
        rows.append([_link_btn("⭐ گیت‌هاب پروژه", github_url)])
    if support_url:
        rows.append([_link_btn("💌 حمایت مالی", support_url)])
    rows.append([_btn("🏠 منوی اصلی", "home")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def support_cancel_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[[_btn("لغو", "home")]])


def support_reply_kb(
    ticket_id: int,
    user_id: int,
    blocked: bool,
    source_message_id: int | None = None,
) -> InlineKeyboardMarkup:
    reply_callback = f"support:reply:{ticket_id}"
    if source_message_id is not None:
        reply_callback = f"{reply_callback}:{source_message_id}"
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [_btn("↩️ پاسخ به کاربر", reply_callback)],
            [_btn("🔒 بستن تیکت", f"support:close:{ticket_id}", ButtonStyle.DANGER)],
            [
                _btn(
                    "🔓 رفع مسدودی" if blocked else "⛔ مسدودکردن کاربر",
                    f"support:block:{ticket_id}",
                    ButtonStyle.SUCCESS if blocked else ButtonStyle.DANGER,
                )
            ],
        ]
    )


def support_user_reply_kb(ticket_id: int, status: str = "open") -> InlineKeyboardMarkup:
    if status == "open":
        buttons = [_btn("↩️ پاسخ به پشتیبانی", f"support:continue:{ticket_id}")]
    else:
        buttons = [_btn("🔓 باز کردن تیکت", f"support:reopen:{ticket_id}", ButtonStyle.SUCCESS)]
    return InlineKeyboardMarkup(inline_keyboard=[buttons])


def support_category_kb() -> InlineKeyboardMarkup:
    rows = _chunk(
        [
            _btn(label, f"support:category:{slug}")
            for slug, label in texts.SUPPORT_CATEGORIES.items()
        ],
        2,
    )
    rows.append([_btn("🔙 انصراف", "home")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def support_admin_tickets_kb(
    tickets: list,
    status_filter: str = "open",
    page: int = 0,
    page_count: int = 1,
    counts: dict[str, int] | None = None,
) -> InlineKeyboardMarkup:
    counts = counts or {}
    filters = (
        ("open", "باز"),
        ("resolved", "حل‌شده"),
        ("closed", "بسته"),
        ("all", "همه"),
    )
    rows = [
        [
            _btn(
                f"{label} ({fa(counts.get(key, 0) if key != 'all' else sum(counts.values()))})",
                f"support:admin:tickets:{key}:0",
                ButtonStyle.PRIMARY if status_filter == key else None,
            )
            for key, label in filters[:2]
        ],
        [
            _btn(
                f"{label} ({fa(counts.get(key, 0) if key != 'all' else sum(counts.values()))})",
                f"support:admin:tickets:{key}:0",
                ButtonStyle.PRIMARY if status_filter == key else None,
            )
            for key, label in filters[2:]
        ],
    ]
    status_labels = {"open": "باز", "resolved": "حل‌شده", "closed": "بسته"}
    rows.extend(
        [
            _btn(
                f"#{fa(ticket.id)} · {status_labels.get(ticket.status, ticket.status)} · "
                f"{texts.SUPPORT_CATEGORIES.get(ticket.category or '', 'بدون دسته‌بندی')}",
                f"support:admin:ticket:{ticket.id}:{status_filter}:{page}",
            )
        ]
        for ticket in tickets
    )
    if page_count > 1:
        navigation = []
        if page > 0:
            navigation.append(
                _btn("صفحهٔ قبل", f"support:admin:tickets:{status_filter}:{page - 1}")
            )
        if page + 1 < page_count:
            navigation.append(
                _btn("صفحهٔ بعد", f"support:admin:tickets:{status_filter}:{page + 1}")
            )
        rows.append(navigation)
    rows.append([_btn("🏠 منوی اصلی", "home")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def support_ticket_detail_kb(
    ticket_id: int,
    status: str,
    user_id: int,
    blocked: bool,
    status_filter: str = "open",
    page: int = 0,
) -> InlineKeyboardMarkup:
    if status == "open":
        rows = [[_btn("↩️ پاسخ به کاربر", f"support:reply:{ticket_id}")]]
        rows.append([_btn("🔒 بستن تیکت", f"support:close:{ticket_id}", ButtonStyle.DANGER)])
    else:
        rows = [
            [_btn("🔓 باز کردن تیکت", f"support:reopen:{ticket_id}", ButtonStyle.SUCCESS)]
        ]
    rows.append(
        [
            _btn(
                "🔓 رفع مسدودی" if blocked else "⛔ مسدودکردن کاربر",
                f"support:block:{ticket_id}",
                ButtonStyle.SUCCESS if blocked else ButtonStyle.DANGER,
            )
        ]
    )
    rows.append(
        [
            _btn(
                "🧾 دیدن پیام‌های تیکت",
                f"support:admin:history:{ticket_id}:{status_filter}:{page}:0",
            )
        ]
    )
    rows.append(
        [_btn("🔙 بازگشت به لیست", f"support:admin:tickets:{status_filter}:{page}")]
    )
    return InlineKeyboardMarkup(inline_keyboard=rows)


def support_ticket_history_kb(
    ticket_id: int,
    status_filter: str,
    ticket_page: int,
    history_page: int,
    page_count: int,
) -> InlineKeyboardMarkup:
    rows = []
    navigation = []
    if history_page > 0:
        navigation.append(
            _btn(
                "صفحهٔ قبل",
                f"support:admin:history:{ticket_id}:{status_filter}:"
                f"{ticket_page}:{history_page - 1}",
            )
        )
    if history_page + 1 < page_count:
        navigation.append(
            _btn(
                "صفحهٔ بعد",
                f"support:admin:history:{ticket_id}:{status_filter}:"
                f"{ticket_page}:{history_page + 1}",
            )
        )
    if navigation:
        rows.append(navigation)
    rows.append(
        [
            _btn(
                "🔙 بازگشت به تیکت",
                f"support:admin:ticket:{ticket_id}:{status_filter}:{ticket_page}",
            )
        ]
    )
    return InlineKeyboardMarkup(inline_keyboard=rows)


def support_history_message_kb(ticket_id: int, source_message_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                _btn(
                    "↩️ پاسخ به این پیام",
                    f"support:reply:{ticket_id}:{source_message_id}",
                )
            ]
        ]
    )


def support_close_confirm_kb(ticket_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                _btn("تأیید بستن", f"support:close_confirm:{ticket_id}", ButtonStyle.DANGER),
                _btn("انصراف", f"support:close_cancel:{ticket_id}"),
            ]
        ]
    )


def support_close_comment_kb(ticket_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                _btn("بستن بدون کامنت", f"support:close_skip:{ticket_id}", ButtonStyle.DANGER),
                _btn("انصراف", f"support:close_cancel:{ticket_id}"),
            ]
        ]
    )


def admin_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [_btn("📊 آمار بات", "admin:stats"), _btn("💾 بکاپ", "admin:backup")],
            [_btn("📣 پیام همگانی", "admin:broadcast")],
            [_btn("🎁 هدیهٔ فریز", "admin:freeze:gift")],
            [_btn("⚑ گزارش‌های اجتماعی", "admin:social:reports")],
            [_btn("🎫 مدیریت تیکت‌ها", "support:admin:tickets")],
        ]
    )


def social_report_queue_kb(reports, offset: int, *, has_next: bool) -> InlineKeyboardMarkup:
    rows = [
        [
            _btn(
                f"#{fa(report.id)} · {'پروفایل' if report.target_type == 'profile' else 'یادداشت'}",
                f"admin:social:report:{report.id}:{offset}",
            )
        ]
        for report, _reporter in reports
    ]
    navigation: list[InlineKeyboardButton] = []
    if offset > 0:
        navigation.append(_btn("قبلی", f"admin:social:reports:{max(0, offset - 8)}"))
    if has_next:
        navigation.append(_btn("بعدی", f"admin:social:reports:{offset + 8}"))
    if navigation:
        rows.append(navigation)
    rows.append([_btn("🔙 پنل مدیریت", "admin:stats")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def social_report_detail_kb(
    report_id: int, offset: int, status: str, target_type: str
) -> InlineKeyboardMarkup:
    rows = []
    if status == "open":
        rows.append(
            [
                _btn("✅ بررسی شد", f"admin:social:report:action:review:{report_id}:{offset}"),
                _btn("رد گزارش", f"admin:social:report:action:dismiss:{report_id}:{offset}"),
            ]
        )
        if target_type == "note":
            rows.append(
                [
                    _btn(
                        "پنهان‌کردن یادداشت",
                        f"admin:social:report:action:hide_note:{report_id}:{offset}",
                    )
                ]
            )
    rows.append([_btn("🔙 صف گزارش‌ها", f"admin:social:reports:{offset}")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def freeze_gift_habit_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [_btn("📚 فریز مطالعه", "admin:freeze:habit:reading")],
            [_btn("🪥 فریز مسباک", "admin:freeze:habit:mesbak")],
            [_btn("🔙 برگشت", "admin:stats")],
        ]
    )


def freeze_gift_confirm_kb(operation_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [_btn("✅ تأیید و اعطا", f"admin:freeze:confirm:{operation_id}")],
            [_btn("لغو", f"admin:freeze:cancel:{operation_id}")],
        ]
    )


def broadcast_audience_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [_btn("👥 همهٔ کاربران", "broadcast:audience:all")],
            [_btn("🪥 اعضای فعال مسباک", "broadcast:audience:mesbak")],
            [_btn("🔙 برگشت", "admin:stats")],
        ]
    )


def backup_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [_btn("💾 بکاپ جدید", "admin:backup_now")],
            [_btn("♻️ بازگردانی از بکاپ", "admin:backup_restore")],
            [_btn("🔙 برگشت", "admin:stats")],
        ]
    )


def backup_list_kb(names: list[str]) -> InlineKeyboardMarkup:
    # ایندکس به ترتیب list_backups (جدیدترین اول) اشاره می‌کند؛ هندلر همین فهرست را دوباره می‌سازد
    rows = [[_btn(f"♻️ {name}", f"admin:restore_ask:{i}")] for i, name in enumerate(names)]
    rows.append([_btn("🔙 برگشت", "admin:backup")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def restore_warn_kb(index: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [_btn("ادامه می‌دم", f"admin:restore_ready:{index}")],
            [_btn("🔙 انصراف", "admin:backup")],
        ]
    )


def restore_confirm_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[[_btn("🔙 انصراف", "admin:backup")]])


def broadcast_confirm_kb(campaign_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [_btn("✅ تأیید و شروع", f"broadcast:start:{campaign_id}")],
            [_btn("لغو", f"broadcast:cancel:{campaign_id}")],
        ]
    )


def broadcast_cancel_kb(campaign_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [_btn("📊 وضعیت ارسال", f"broadcast:status:{campaign_id}")],
            [_btn("⏹ لغو ارسال", f"broadcast:cancel:{campaign_id}")],
        ]
    )


def mesbak_intro_kb() -> InlineKeyboardMarkup:
    rows = [
        [_btn(f"شروع با هدف {goal} نوبت در روز", f"mesbak:join:{goal}")] for goal in range(1, 6)
    ]
    rows.append([_btn("🏠 منوی اصلی", "home")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def mesbak_menu_kb() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="🪥 امروز"), KeyboardButton(text="🤝 رفیق‌های مسباک")],
            [KeyboardButton(text="📊 گزارش‌های مسباک"), KeyboardButton(text="⚙️ تنظیمات مسباک")],
            [KeyboardButton(text="🏁 چالش‌های مسباک"), KeyboardButton(text="🏆 لیگ مسباک")],
            [KeyboardButton(text="🔙 بازگشت"), KeyboardButton(text="🏠 خانه")],
        ],
        resize_keyboard=True,
    )


def mesbak_reports_menu_kb() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="📊 گزارش ۷ روز"), KeyboardButton(text="📅 گزارش ۳۰ روز")],
            [KeyboardButton(text="🔙 مسباک"), KeyboardButton(text="🏠 خانه")],
        ],
        resize_keyboard=True,
    )


def mesbak_settings_menu_kb() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="🎯 هدف روزانه"), KeyboardButton(text="⏰ زمان‌های یادآوری")],
            [KeyboardButton(text="🚪 خروج از مسباک")],
            [KeyboardButton(text="🔙 مسباک"), KeyboardButton(text="🏠 خانه")],
        ],
        resize_keyboard=True,
    )


def mesbak_report_inline_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                _btn("۷ روز", "mesbak:weekly"),
                _btn("۳۰ روز", "mesbak:monthly"),
            ],
            [_btn("🔙 مسباک", "mesbak:open")],
        ]
    )


def mesbak_challenges_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                _btn("🏁 چالش ۷ روز", "mesbak:challenge:start:7"),
                _btn("🏁 چالش ۳۰ روز", "mesbak:challenge:start:30"),
            ],
            [_btn("🔙 مسباک", "mesbak:open")],
        ]
    )


def mesbak_settings_kb(reminders: list[tuple[int, str]]) -> InlineKeyboardMarkup:
    rows = [
        [_btn(f"⏰ نوبت {slot}: {value} · تغییر", f"mesbak:time:{slot}")]
        for slot, value in reminders
    ]
    rows.extend(
        [
            [_btn("🎯 تغییر هدف روزانه", "mesbak:choose_goal")],
            [_btn("🔙 منوی مسباک", "mesbak:open")],
            [_btn("🏠 خانه", "home")],
        ]
    )
    return InlineKeyboardMarkup(inline_keyboard=rows)


def mesbak_goal_kb() -> InlineKeyboardMarkup:
    rows = _chunk([_btn(str(goal), f"mesbak:goal:{goal}") for goal in range(1, 6)], 5)
    rows.append([_btn("🔙 برگشت به تنظیمات", "mesbak:settings")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def mesbak_screen_kb(
    goal: int,
    reminders: list[tuple[int, str]],
    completed_slots: set[int],
    today: str,
    enabled: bool,
) -> InlineKeyboardMarkup:
    rows: list[list[InlineKeyboardButton]] = []
    for slot in range(1, goal + 1):
        if slot in completed_slots:
            rows.append([_btn(f"✅ نوبت {slot} ثبت شد", "mesbak:open")])
        else:
            rows.append([_btn(f"ثبت نوبت {slot}", f"mesbak:done:{today}:{slot}")])
    rows.append([_btn("🔙 منوی مسباک", "mesbak:open")])
    rows.append([_btn("🏠 خانه", "home")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def mesbak_time_kb(slot: int, existing: set[str]) -> InlineKeyboardMarkup:
    presets = [
        _btn(value, f"mesbak:settime:{slot}:{value.replace(':', '')}")
        for value in MESBAK_PRESET_TIMES
        if value not in existing
    ]
    rows = _chunk(presets, 3)
    rows.append([_btn("✏️ ساعت دلخواه", f"mesbak:customtime:{slot}")])
    rows.append([_btn("🔙 برگشت به تنظیمات", "mesbak:settings")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def mesbak_cancel_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[[_btn("🔙 برگشت به تنظیمات", "mesbak:settings")]])


def mesbak_reminder_push_kb(day: str, slot: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[[_btn("✅ ثبت این نوبت", f"mesbak:done:{day}:{slot}")]]
    )


def mesbak_challenge_kb(active: bool) -> InlineKeyboardMarkup:
    rows = []
    if active:
        rows.append([_btn("لغو چالش", "mesbak:challenge:cancel")])
    rows.append([_btn("🔙 برگشت", "mesbak:open")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def mesbak_league_kb(opted_in: bool) -> InlineKeyboardMarkup:
    label = "➖ خروج از لیگ" if opted_in else "➕ عضویت در لیگ"
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                _btn(
                    label,
                    "mesbak:league:toggle",
                    ButtonStyle.SUCCESS if not opted_in else ButtonStyle.DANGER,
                )
            ],
            [_btn("🔙 برگشت", "mesbak:open")],
        ]
    )


def mesbak_buddy_invite_kb(share_url: str) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [_link_btn("📨 فرستادن برای دوست", share_url)],
            [_btn("🔙 برگشت", "mesbak:buddies")],
        ]
    )


def mesbak_buddy_list_kb(rows: list[tuple[int, str]], queued: bool = False) -> InlineKeyboardMarkup:
    buttons = [
        _btn(
            f"👤 {(name.replace(chr(10), ' ').replace(chr(13), ' ').strip() or 'کاربر')[:40]}",
            f"mesbak:buddy:open:{pair_id}",
        )
        for pair_id, name in rows
    ]
    keyboard = _chunk(buttons, 1)
    if buttons:
        keyboard.insert(0, [_btn("🔔 تلنگر به همهٔ مسباک‌نزده‌ها", "mesbak:buddy:nudge:all")])
    if queued:
        keyboard.append([_btn("لغو انتظار ناشناس", "mesbak:buddy:random:leave")])
    else:
        keyboard.append([_btn("🔍 پیدا کردن رفیق ناشناس", "mesbak:buddy:random:join")])
    keyboard.append([_btn("🔗 دعوت دوست با لینک", "mesbak:buddy:invite")])
    keyboard.append([_btn("🔙 برگشت", "mesbak:open")])
    return InlineKeyboardMarkup(inline_keyboard=keyboard)


def mesbak_buddy_pair_kb(pair_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [_btn("🔔 تلنگر بزن", f"mesbak:buddy:nudge:{pair_id}")],
            [_btn("👋 پایان رفاقت", f"mesbak:buddy:end:{pair_id}")],
            [_btn("🔙 فهرست رفیق‌ها", "mesbak:buddies")],
        ]
    )


def reminders_kb(items: list[tuple[int, str]]) -> InlineKeyboardMarkup:
    """items: لیست (id, "HH:MM")"""
    existing = {t for _, t in items}
    rows: list[list[InlineKeyboardButton]] = []
    if items:
        rows.extend(_chunk([_btn(f"🗑 {t}", f"rem_del:{rid}") for rid, t in items], 3))
    if len(items) < MAX_REMINDERS:
        presets = [
            _btn(f"➕ {t}", f"rem_add:{t.replace(':', '')}")
            for t in PRESET_TIMES
            if t not in existing
        ]
        rows.extend(_chunk(presets, 3))
        rows.append([_btn("✏️ ساعت دلخواه", "rem_custom")])
    rows.append([_btn("🔙 برگشت", "home")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def cancel_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[[_btn("🔙 انصراف", "rem")]])


def timezone_kb() -> InlineKeyboardMarkup:
    buttons = [_btn(label, f"tz_set:{i}") for i, (label, _) in enumerate(TIMEZONES)]
    rows = _chunk(buttons, 2)
    rows.append([_btn("🔙 برگشت", "home")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def reminder_push_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[[_btn("📖 امروز خوندم", "read"), _btn("🏠 منو", "home")]]
    )


def weekly_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[[_btn("🔙 برگشت", "home")]])


def weekly_prompt_kb(week_start: str) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [_btn("📊 دیدن خلاصه هفته", f"insights:weekly:{week_start}")],
            [_btn("🏠 منوی اصلی", "home")],
        ]
    )


def onboarding_time_kb() -> InlineKeyboardMarkup:
    presets = [_btn(f"⏰ {t}", f"onb:{t.replace(':', '')}") for t in PRESET_TIMES]
    rows = _chunk(presets, 2)
    rows.append([_btn("فعلاً نه", "onb:skip")])
    rows.append([_btn("🪥 فقط استفاده از مسباک", "mesbak:open")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def buddy_intro_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [_btn("🔗 دعوت دوست با لینک", "buddy:invite")],
            [_btn("🔍 پیدا کردن رفیق ناشناس", "buddy:join")],
            [_btn("🔙 برگشت", "home")],
        ]
    )


def buddy_invite_kb(deep_link: str) -> InlineKeyboardMarkup:
    share_url = "https://t.me/share/url?" + urlencode(
        {"url": deep_link, "text": "بیا رفیق مطالعه‌ام شو 🤝"}, quote_via=quote
    )
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [_link_btn("📨 فرستادن برای دوست", share_url)],
            [_btn("🔙 برگشت", "home")],
        ]
    )


def buddy_list_kb(buddies: list[tuple[int, str]], queued: bool) -> InlineKeyboardMarkup:
    rows = []
    if buddies:
        rows.append([_btn("🔔 تلنگر به همهٔ نخوانده‌ها", "buddy:nudge:all")])
    rows.extend([[_btn(f"👤 {name}", f"buddy:open:{pair_id}")] for pair_id, name in buddies])
    if queued:
        rows.append([_btn("لغو انتظار ناشناس", "buddy:leave")])
    else:
        rows.extend(
            [
                [_btn("🔗 دعوت دوست با لینک", "buddy:invite")],
                [_btn("🔍 پیدا کردن رفیق ناشناس", "buddy:join")],
            ]
        )
    rows.append([_btn("🔙 برگشت", "home")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def buddy_nudge_prompt_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [_btn("🔔 تلنگر به همهٔ نخوانده‌ها", "buddy:nudge:all")],
            [_btn("فعلاً نه", "buddy:nudge:dismiss")],
        ]
    )


def buddy_pair_kb(pair_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [_btn("🔔 تلنگر بزن", f"buddy:nudge:{pair_id}")],
            [_btn("👋 پایان هم‌یاری", f"buddy:end:{pair_id}")],
            [_btn("🔙 فهرست رفیق‌ها", "buddy:list")],
        ]
    )


def buddy_waiting_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[[_btn("لغو انتظار", "buddy:leave")], [_btn("🔙 برگشت", "home")]]
    )


def mesbak_buddy_nudge_prompt_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [_btn("🔔 تلنگر به همهٔ مسباک‌نزده‌ها", "mesbak:buddy:nudge:all")],
            [_btn("فعلاً نه", "mesbak:buddy:nudge:dismiss")],
        ]
    )


def insights_kb(opt_out: bool = False) -> InlineKeyboardMarkup:
    toggle_text = "➕ فعال‌سازی خلاصه هفتگی" if opt_out else "➖ غیرفعال‌سازی خلاصه هفتگی"
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [_btn("📊 کارت این هفته", "insights:weekly")],
            [_btn(toggle_text, "insights:weekly:toggle")],
            [_btn("🏠 منوی اصلی", "home")],
        ]
    )


def social_profile_kb(
    discoverable: bool,
    show_progress: str = "none",
    show_activity: str = "none",
    show_current_books: str = "none",
    show_finished_books: str = "none",
) -> InlineKeyboardMarkup:
    progress_label = {
        "none": "پیشرفت: پنهان",
        "approximate": "پیشرفت: تقریبی",
        "exact": "پیشرفت: دقیق",
    }.get(show_progress, "پیشرفت: پنهان")
    activity_label = {
        "none": "فعالیت: پنهان",
        "today": "فعالیت: امروز",
        "week": "فعالیت: این هفته",
    }.get(show_activity, "فعالیت: پنهان")
    current_books_label = (
        "کتاب‌های فعلی: عنوان‌ها" if show_current_books == "titles" else "کتاب‌های فعلی: پنهان"
    )
    finished_books_label = (
        "کتاب‌های تمام‌شده: عنوان‌ها"
        if show_finished_books == "titles"
        else "کتاب‌های تمام‌شده: پنهان"
    )
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                _btn(
                    "روشن شدن هم‌خوانی" if not discoverable else "خاموش کردن هم‌خوانی",
                    "social:discoverable:toggle",
                )
            ],
            [_btn(progress_label, "social:progress:toggle")],
            [_btn(activity_label, "social:activity:toggle")],
            [_btn(current_books_label, "social:books:current:toggle")],
            [_btn(finished_books_label, "social:books:finished:toggle")],
            [_btn("🔙 پروفایل", "profile")],
        ]
    )


def social_note_kb(book_id: int, discoverable: bool = False) -> InlineKeyboardMarkup:
    rows = [[_btn("✍️ یادداشت خصوصی", f"social:note:private:{book_id}")]]
    if discoverable:
        rows.append([_btn("👥 یادداشت برای هم‌خوان‌ها", f"social:note:readers:{book_id}")])
    else:
        rows.append([_btn("تنظیمات هم‌خوانی", "social:profile")])
    rows.append([_btn("🔙 برگشت به کتاب", f"book:open:{book_id}")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def social_readers_kb(book_id: int, reader_ids: list[int] | None = None) -> InlineKeyboardMarkup:
    rows: list[list[InlineKeyboardButton]] = []
    for reader_id in reader_ids or []:
        rows.append([_btn("👤 نمایهٔ هم‌خوان", f"social:reader:{reader_id}:{book_id}")])
        rows.append(
            [
                _btn("⛔ مسدود کردن", f"social:block:{reader_id}"),
                _btn("⚑ گزارش", f"social:report:profile:{reader_id}:{book_id}"),
            ]
        )
    rows.append([_btn("🔙 برگشت به کتاب", f"book:open:{book_id}")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def social_reader_profile_kb(book_id: int, reader_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [_btn("📝 یادداشت‌های این کتاب", f"social:notes:{book_id}")],
            [
                _btn("⛔ مسدود کردن", f"social:block:{reader_id}"),
                _btn("⚑ گزارش", f"social:report:profile:{reader_id}:{book_id}"),
            ],
            [_btn("🔙 هم‌خوان‌های این کتاب", f"social:readers:{book_id}")],
        ]
    )


def social_notes_kb(
    book_id: int,
    offset: int,
    note_ids: list[int],
    has_prev: bool,
    has_next: bool,
) -> InlineKeyboardMarkup:
    rows = [[_btn("✍️ نوشتن یادداشت", f"social:note:choose:{book_id}")]]
    rows.extend(
        [
            [_btn("یادداشت «صفحه یا بازتاب»", f"social:note:view:{note_id}:{book_id}")]
            for note_id in note_ids
        ]
    )
    navigation: list[InlineKeyboardButton] = []
    if has_prev:
        navigation.append(_btn("قبلی", f"social:notes:{book_id}:{max(0, offset - 8)}"))
    if has_next:
        navigation.append(_btn("بعدی", f"social:notes:{book_id}:{offset + 8}"))
    if navigation:
        rows.append(navigation)
    rows.append([_btn("🔙 برگشت به کتاب", f"book:open:{book_id}")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def social_note_detail_kb(
    book_id: int,
    note_id: int,
    is_owner: bool,
    author_id: int,
    is_spoiler: bool = False,
) -> InlineKeyboardMarkup:
    rows: list[list[InlineKeyboardButton]] = []
    if is_owner:
        rows.append([_btn("🗑 حذف یادداشت", f"social:note:hide:{note_id}:{book_id}")])
    else:
        rows.append([_btn("⛔ مسدود کردن نویسنده", f"social:block:{author_id}")])
        rows.append([_btn("⚑ گزارش یادداشت", f"social:report:note:{note_id}:{book_id}")])
    if is_spoiler:
        rows.append([_btn("نمایش با مسئولیت خودم", f"social:note:reveal:{note_id}:{book_id}")])
    rows.append([_btn("🔙 یادداشت‌ها", f"social:notes:{book_id}:0")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def social_report_kb(target_type: str, target_id: int, book_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [_btn("محتوای نامناسب", f"social:report:{target_type}:{target_id}:{book_id}:abuse")],
            [_btn("هرزنامه", f"social:report:{target_type}:{target_id}:{book_id}:spam")],
            [_btn("اطلاعات شخصی", f"social:report:{target_type}:{target_id}:{book_id}:privacy")],
            [_btn("انصراف", f"social:report:cancel:{target_type}:{target_id}:{book_id}")],
        ]
    )


def social_unblock_kb(user_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [_btn("رفع مسدودی", f"social:unblock:{user_id}")],
            [_btn("🔙 برگشت به کتاب", "books")],
        ]
    )


def book_hub_kb(
    book_id: int,
    viewer_id: int,
    has_readers: bool,
    has_notes: bool,
    can_add_note: bool,
) -> InlineKeyboardMarkup:
    """Main Book Hub keyboard."""
    rows: list[list[InlineKeyboardButton]] = []
    if has_readers:
        rows.append([_btn("👥 هم‌خوان‌ها", f"bookhub:readers:{book_id}")])
    if has_notes:
        rows.append([_btn("📝 یادداشت‌ها", f"bookhub:notes:{book_id}")])
    if can_add_note:
        rows.append([_btn("✍️ نوشتن یادداشت", f"bookhub:note:choose:{book_id}")])
    rows.append([_btn("🔙 برگشت به کتاب", f"book:open:{book_id}")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def book_hub_readers_kb(
    book_id: int,
    reader_ids: list[int],
    status_filter: str | None,
    has_prev: bool,
    has_next: bool,
    offset: int,
) -> InlineKeyboardMarkup:
    """Keyboard for Book Hub readers list."""
    rows: list[list[InlineKeyboardButton]] = []
    for reader_id in reader_ids:
        rows.append([_btn("👤 نمایهٔ هم‌خوان", f"bookhub:reader:{reader_id}:{book_id}")])
        rows.append(
            [
                _btn("⛔ مسدود کردن", f"social:block:{reader_id}"),
                _btn("⚑ گزارش", f"social:report:profile:{reader_id}:{book_id}"),
            ]
        )
    navigation: list[InlineKeyboardButton] = []
    if has_prev:
        navigation.append(_btn("قبلی", f"bookhub:readers:{book_id}:{max(0, offset - 8)}"))
    if has_next:
        navigation.append(_btn("بعدی", f"bookhub:readers:{book_id}:{offset + 8}"))
    if navigation:
        rows.append(navigation)
    # Status filter tabs
    filter_rows: list[InlineKeyboardButton] = []
    for filter_val, label in [("reading", "در حال خواندن"), ("finished", "تمام‌شده"), (None, "همه")]:
        prefix = "✓ " if status_filter == filter_val else ""
        callback_data = f"bookhub:readers:{book_id}:{filter_val or 'all'}:0"
        filter_rows.append(_btn(f"{prefix}{label}", callback_data))
    if filter_rows:
        rows.append(filter_rows)
    rows.append([_btn("🔙 کتاب‌هاب", f"bookhub:main:{book_id}")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def book_hub_notes_kb(
    book_id: int,
    offset: int,
    note_ids: list[int],
    has_prev: bool,
    has_next: bool,
) -> InlineKeyboardMarkup:
    """Keyboard for Book Hub notes list."""
    rows = [[_btn("✍️ نوشتن یادداشت", f"bookhub:note:choose:{book_id}")]]
    rows.extend(
        [
            [_btn("یادداشت «صفحه یا بازتاب»", f"bookhub:note:view:{note_id}:{book_id}")]
            for note_id in note_ids
        ]
    )
    navigation: list[InlineKeyboardButton] = []
    if has_prev:
        navigation.append(_btn("قبلی", f"bookhub:notes:{book_id}:{max(0, offset - 8)}"))
    if has_next:
        navigation.append(_btn("بعدی", f"bookhub:notes:{book_id}:{offset + 8}"))
    if navigation:
        rows.append(navigation)
    rows.append([_btn("🔙 کتاب‌هاب", f"bookhub:main:{book_id}")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def book_hub_note_detail_kb(
    book_id: int,
    note_id: int,
    is_owner: bool,
    author_id: int,
    is_spoiler: bool = False,
) -> InlineKeyboardMarkup:
    """Keyboard for Book Hub note detail."""
    rows: list[list[InlineKeyboardButton]] = []
    if is_owner:
        rows.append([_btn("🗑 حذف یادداشت", f"bookhub:note:hide:{note_id}:{book_id}")])
    else:
        rows.append([_btn("⛔ مسدود کردن نویسنده", f"social:block:{author_id}")])
        rows.append([_btn("⚑ گزارش یادداشت", f"social:report:note:{note_id}:{book_id}")])
    if is_spoiler:
        rows.append([_btn("نمایش با مسئولیت خودم", f"bookhub:note:reveal:{note_id}:{book_id}")])
    rows.append([_btn("🔙 یادداشت‌ها", f"bookhub:notes:{book_id}:0")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def book_hub_note_kb(book_id: int, discoverable: bool = False) -> InlineKeyboardMarkup:
    """Keyboard for choosing note visibility in Book Hub."""
    rows = [[_btn("🔒 یادداشت خصوصی", f"bookhub:note:private:{book_id}")]]
    if discoverable:
        rows.append([_btn("👥 یادداشت برای هم‌خوان‌ها", f"bookhub:note:readers:{book_id}")])
    else:
        rows.append([_btn("تنظیمات هم‌خوانی", "social:profile")])
    rows.append([_btn("🔙 کتاب‌هاب", f"bookhub:main:{book_id}")])
    return InlineKeyboardMarkup(inline_keyboard=rows)
