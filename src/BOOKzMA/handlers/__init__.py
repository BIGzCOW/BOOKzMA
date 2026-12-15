from aiogram import Router

from BOOKzMA.middlewares.book_flow import BookFlowNavigationMiddleware
from BOOKzMA.handlers import (
    account,
    admin,
    books,
    buddy,
    catalog,
    group_librarian,
    insights,
    onboarding,
    mesbak,
    mesbak_social,
    profile,
    reminders,
    social_reading,
    start,
    streak,
    timezone,
    tutorials,
    weekly,
)


def get_router() -> Router:
    # فیچر جدید = یه فایل تو همین پوشه + یه خط اینجا
    router = Router()
    book_navigation = BookFlowNavigationMiddleware(
        books.BOOK_FORM_STATES
        | catalog.SEARCH_FORM_STATES
        | profile.SUPPORT_FORM_STATES
        | admin.ADMIN_FORM_STATES
        | account.ACCOUNT_FORM_STATES
        | reminders.REMINDER_FORM_STATES
        | mesbak.MESBAK_FORM_STATES
        | group_librarian.CONFIG_FORM_STATES
        | frozenset(state.state for state in social_reading.SocialReadingNote.__all_states__)
    )
    router.message.middleware(book_navigation)
    router.callback_query.middleware(book_navigation)
    router.include_routers(
        group_librarian.router,
        start.router,
        books.router,
        catalog.router,
        onboarding.router,
        mesbak.router,
        mesbak_social.router,
        account.router,
        buddy.router,
        profile.router,
        streak.router,
        reminders.router,
        timezone.router,
        tutorials.router,
        weekly.router,
        insights.router,
        books.form_router,
        admin.router,
        social_reading.router,
    )
    return router
