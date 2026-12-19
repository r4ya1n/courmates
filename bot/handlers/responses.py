from html import escape, unescape

from aiogram import F, Router
from aiogram.exceptions import TelegramBadRequest
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message
from asgiref.sync import sync_to_async
from django.utils import timezone
from rentals.choices import ResponseStatus
from rentals.services.responses import ResponseError, change, inbox
from rentals.services.search import match
from users.models import User

from bot.active_message import callback_message, reset_flow
from bot.handlers.search import screen
from bot.keyboards.market import buttons
from bot.notifications import notify_response
from bot.texts.market import bike, contacts, request_card

router = Router()
router.callback_query.filter(callback_message)


async def overview(message: Message, state: FSMContext, user: User, role: str) -> None:
    groups = await sync_to_async(inbox)(user, role)
    label = "📥 Входящие" if role == "lend" else "📤 Исходящие"
    await screen(
        message,
        state,
        "💬 Отклики",
        [
            (
                f"🤝 Принятые ({len(groups[ResponseStatus.ACCEPTED])})",
                f"box:{role}:accepted:0",
            ),
            (
                f"{label} ({len(groups[ResponseStatus.PENDING])})",
                f"box:{role}:pending:0",
            ),
            ("🗂 Архив", f"box:{role}:archive:0"),
            ("← Назад", role),
        ],
    )


@router.callback_query(F.data.in_({"rent:responses", "lend:responses"}))
async def menu(
    callback: CallbackQuery, message: Message, state: FSMContext, user: User
) -> None:
    await callback.answer()
    await overview(message, state, user, callback.data.split(":")[0])


@router.callback_query(
    F.data.regexp(r"^box:(rent|lend):(accepted|pending|archive):[0-9]{1,9}$")
)
async def show(
    callback: CallbackQuery, message: Message, state: FSMContext, user: User
) -> None:
    await callback.answer()
    _, role, folder, index = callback.data.split(":")
    items = (await sync_to_async(inbox)(user, role))[folder]
    back = ("← Назад", role + ":responses")
    if int(index) >= len(items):
        await screen(
            message,
            state,
            "Больше откликов нет." if items else "Пока нет откликов.",
            [back],
        )
        return
    item = items[int(index)]
    listing = item.listing
    request = item.rental_request
    when = timezone.localtime(item.created_at)
    text = f"<b>{item.get_status_display()}</b> · {when:%d.%m.%Y %H:%M}\n\n"
    same = listing.publication == item.publication
    if not same:
        text += "Предыдущее объявление заменено.\n"
    elif role == "rent":
        text += f"🚲 {escape(listing.bike_model)} · {escape(listing.microdistrict.name)} · {listing.price_per_day} ₽/день"
        card = match(listing, request)
        if card.required:
            text += f"\n📅 Подходит {len(card.common)} из {len(card.required)} дней"
    if role == "lend":
        text += request_card(request)
    details, rows = contacts(item, role)
    text += details
    action = f"act:{role}:{item.pk}:"
    if role == "rent" and same:
        rows.append(("🚲 Посмотреть объявление", action + "details"))
    if item.status == ResponseStatus.ACCEPTED:
        rows.append(
            ("↩️ Восстановить", action + "restore")
            if folder == "archive"
            else ("🗂 Переместить в архив", action + "archive")
        )
    elif item.status == ResponseStatus.PENDING:
        if role == "lend":
            rows += [
                ("✅ Принять", action + "accept"),
                ("❌ Отклонить", action + "reject"),
            ]
        else:
            rows.append(("🚫 Отозвать отклик", action + "cancel"))
    rows += [("➡️ Следующий отклик", f"box:{role}:{folder}:{int(index) + 1}"), back]
    if role == "rent" and same and listing.photo_ids and len(unescape(text)) <= 1024:
        try:
            sent = await message.answer_photo(
                listing.photo_ids[0], caption=text, reply_markup=buttons(*rows)
            )
            await reset_flow(state, sent.message_id)
            return
        except TelegramBadRequest:
            pass
    await screen(message, state, text, rows)


@router.callback_query(
    F.data.regexp(
        r"^act:(rent|lend):[0-9]{1,18}:(details|accept|reject|cancel|archive|restore)$"
    )
)
async def act(
    callback: CallbackQuery, message: Message, state: FSMContext, user: User
) -> None:
    _, role, pk, action = callback.data.split(":")
    if action == "details":
        groups = await sync_to_async(inbox)(user, role)
        item = next(
            (r for group in groups.values() for r in group if r.pk == int(pk)), None
        )
        if not item or item.publication != item.listing.publication or role != "rent":
            await callback.answer("Объявление недоступно.")
            return
        await callback.answer()
        await message.answer(bike(match(item.listing, item.rental_request)))
        return
    try:
        item = await sync_to_async(change)(user, role, int(pk), action)
    except ResponseError as error:
        await callback.answer(str(error), show_alert=True)
        return
    await callback.answer(item.get_status_display())
    if action == "accept":
        await notify_response(message.bot, item)
        text, rows = contacts(item, role)
        await screen(
            message,
            state,
            "🤝 Отклик принят!" + text,
            [*rows, ("← Назад", role + ":responses")],
        )
    else:
        await overview(message, state, user, role)
