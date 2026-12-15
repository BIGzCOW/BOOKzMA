from aiogram import F, Router
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message
from sqlalchemy.ext.asyncio import AsyncSession

from BOOKzMA import keyboards, texts
from BOOKzMA.handlers.common import show

router = Router()

# ruff: noqa: E501  # Tutorial texts are long user-facing content

# Category menu texts (shown when entering a category)
CATEGORY_MENU_TEXTS = {
    "finding_books": texts.TUTORIAL_FINDING_BOOKS_MENU,
    "file_issues": texts.TUTORIAL_FILE_ISSUES_MENU,
    "bot_usage": texts.TUTORIAL_BOT_USAGE_MENU,
    "library_intro": texts.TUTORIAL_LIBRARY_INTRO_MENU,
    "important_links": None,  # Direct content, no submenu
}

# Category menu keyboards
CATEGORY_MENU_KBS = {
    "finding_books": keyboards.finding_books_menu_kb,
    "file_issues": keyboards.file_issues_menu_kb,
    "bot_usage": keyboards.bot_usage_menu_kb,
    "library_intro": keyboards.library_intro_menu_kb,
    "important_links": None,  # Direct content, no submenu
}

# Content texts (single message or split into chunks)
CONTENT_TEXTS = {
    "channel_search": texts.TUTORIAL_FINDING_BOOKS,
    "optimal_search": texts.TUTORIAL_OPTIMAL_SEARCH,
    "inline_search": texts.TUTORIAL_INLINE_SEARCH,
    "group_search": texts.TUTORIAL_GROUP_SEARCH,
    "file_issues_content": texts.TUTORIAL_FILE_ISSUES,
    "password_files_content": texts.TUTORIAL_PASSWORD_FILES,
    "bot_usage_content": texts.TUTORIAL_BOT_USAGE,
    "add_to_group_content": texts.TUTORIAL_ADD_TO_GROUP,
    "channel_intro_content": texts.TUTORIAL_CHANNEL_INTRO,
    "important_links_content": texts.TUTORIAL_IMPORTANT_LINKS,
}

# Long texts that need splitting into multiple messages
LONG_CONTENT_KEYS = {
    "channel_search",
    "optimal_search",
    "finding_books",  # TUTORIAL_FINDING_BOOKS is long
}


def _split_long_text(text: str, max_length: int = 4000) -> list[str]:
    """Split long text into chunks that fit in Telegram messages."""
    if len(text) <= max_length:
        return [text]

    chunks = []
    current_chunk = ""

    # Split by paragraphs first
    paragraphs = text.split("\n\n")

    for para in paragraphs:
        if len(current_chunk) + len(para) + 2 <= max_length:
            if current_chunk:
                current_chunk += "\n\n" + para
            else:
                current_chunk = para
        else:
            if current_chunk:
                chunks.append(current_chunk)
            # If single paragraph is too long, split by lines
            if len(para) > max_length:
                lines = para.split("\n")
                current_chunk = ""
                for line in lines:
                    if len(current_chunk) + len(line) + 1 <= max_length:
                        if current_chunk:
                            current_chunk += "\n" + line
                        else:
                            current_chunk = line
                    else:
                        if current_chunk:
                            chunks.append(current_chunk)
                        current_chunk = line
            else:
                current_chunk = para

    if current_chunk:
        chunks.append(current_chunk)

    return chunks


@router.message(Command("help"))
async def on_help(message: Message, state: FSMContext) -> None:
    await state.clear()
    await message.answer(
        texts.TUTORIALS_MENU_TITLE,
        reply_markup=keyboards.tutorials_menu_kb(),
    )


@router.message(F.text.in_({f"📚 {texts.TUTORIALS_LABEL}", "📚 آموزش‌ها"}))
async def on_tutorials_menu_message(
    message: Message, session: AsyncSession, state: FSMContext
) -> None:
    await state.clear()
    await message.answer(
        texts.TUTORIALS_MENU_TITLE,
        reply_markup=keyboards.tutorials_menu_kb(),
    )


@router.callback_query(F.data == "tutorial:menu")
async def on_tutorials_menu(
    callback: CallbackQuery, session: AsyncSession
) -> None:
    await callback.answer()
    await show(
        callback,
        texts.TUTORIALS_MENU_TITLE,
        keyboards.tutorials_menu_kb(),
    )


@router.callback_query(F.data.startswith("tutorial:cat:"))
async def on_tutorial_category(
    callback: CallbackQuery, session: AsyncSession
) -> None:
    """Handle category selection (5 main categories)."""
    category = callback.data.split(":", 2)[2]
    await callback.answer()

    # Check if category has a submenu or goes directly to content
    menu_text = CATEGORY_MENU_TEXTS.get(category)
    menu_kb_factory = CATEGORY_MENU_KBS.get(category)

    if menu_text is not None and menu_kb_factory is not None:
        # Category has a submenu
        await show(
            callback,
            menu_text,
            menu_kb_factory(),
        )
    elif category == "important_links":
        # Direct content for important links
        await _send_content(callback, "important_links_content")
    else:
        await callback.answer(texts.INVALID_ACTION, show_alert=True)


@router.callback_query(F.data.startswith("tutorial:"))
async def on_tutorial_content(
    callback: CallbackQuery, session: AsyncSession
) -> None:
    """Handle content selection from submenus."""
    key = callback.data.split(":", 1)[1]
    await callback.answer()

    # Handle back to menu
    if key == "menu":
        await on_tutorials_menu(callback, session)
        return

    await _send_content(callback, key)


async def _send_content(callback: CallbackQuery, key: str) -> None:
    """Send tutorial content, splitting long texts into multiple messages."""
    text = CONTENT_TEXTS.get(key)
    if text is None:
        await callback.answer(texts.INVALID_ACTION, show_alert=True)
        return

    chunks = _split_long_text(text)

    if len(chunks) == 1:
        await show(
            callback,
            chunks[0],
            keyboards.tutorial_back_kb(),
        )
    else:
        # Send first chunk (edit current message)
        await show(
            callback,
            chunks[0],
            None,  # No keyboard for intermediate chunks
        )
        # Send remaining chunks as new messages
        for i, chunk in enumerate(chunks[1:], 1):
            if i == len(chunks) - 1:
                # Last chunk - add back button
                await callback.message.answer(
                    chunk,
                    reply_markup=keyboards.tutorial_back_kb(),
                )
            else:
                await callback.message.answer(chunk)