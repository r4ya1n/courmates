from datetime import datetime
from html import unescape

from aiogram import F, Router
from aiogram.exceptions import TelegramBadRequest
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message
from asgiref.sync import sync_to_async
from django.utils import timezone
from rentals.choices import ListingStatus, RentalRequestStatus
from rentals.models import Listing
from rentals.services.rental_request import get_rental_request
from rentals.services.responses import ResponseError, apply
from rentals.services.search import Card, current_days, record_view, search
from users.models import User

from bot.active_message import callback_message, reset_flow
from bot.keyboards.market import buttons, card_buttons
from bot.listing.screens import preview_photos
from bot.notifications import notify_response
from bot.texts.market import bike

router = Router()
router.callback_query.filter(callback_message)
REQUEST = ("📝 Моя заявка", "rent:rental_request")
BACK = ("← Назад", "rent")


async def screen(
    message: Message, state: FSMContext, text: str, rows: list[tuple[str, str]]
) -> None:
    sent = await message.answer(text, reply_markup=buttons(*rows))
    await reset_flow(state, sent.message_id)


@router.callback_query(F.data == "rent:search")
async def menu(
    callback: CallbackQuery, message: Message, user: User, state: FSMContext
) -> None:
    await callback.answer()
    request, cards = await sync_to_async(search)(user)
    text = "🔍 <b>Поиск велосипеда</b>\n📍 Пермь"
    count = sum(card.new for card in cards)
    if count:
        text += f"\n🆕 Новых объявлений с прошлого посещения — {count}"
    rows = []
    active = (
        request
        and request.status == RentalRequestStatus.ACTIVE
        and current_days(request.required_dates)
    )
    if active:
        rows.append(
            (f"🎯 Подходящие мне ({sum(c.suitable for c in cards)})", "browse:fit")
        )
    elif request:
        text += (
            "\nВозобновите заявку."
            if request.status == RentalRequestStatus.PAUSED
            else "\nОбновите даты заявки."
        )
    rows.append((f"🚲 Все велосипеды ({len(cards)})", "browse:all"))
    if not active:
        rows.append(
            REQUEST if request else ("📝 Создать заявку", "rent:rental_request:create")
        )
    await screen(message, state, text, [*rows, BACK])


async def send_card(
    message: Message,
    state: FSMContext,
    user: User,
    card: Card,
    *,
    queue: dict[str, object] | None = None,
    started: datetime | None = None,
) -> None:
    text = bike(card)
    markup = card_buttons(card, next_page=queue is not None)
    sent = None
    if card.listing.photo_ids:
        try:
            if len(unescape(text)) <= 1024:
                sent = await message.answer_photo(
                    card.listing.photo_ids[0], caption=text, reply_markup=markup
                )
            else:
                await message.answer_photo(card.listing.photo_ids[0])
        except TelegramBadRequest:
            pass
    if not sent:
        sent = await message.answer(text, reply_markup=markup)
    await reset_flow(state, sent.message_id)
    await state.update_data(
        queue=queue, card_key=card.key, old_buttons=card_buttons(card, active=False)
    )
    await sync_to_async(record_view)(user, card.listing, started)


@router.callback_query(F.data.in_({"browse:fit", "browse:all", "browse:next"}))
async def browse(
    callback: CallbackQuery, message: Message, user: User, state: FSMContext
) -> None:
    await callback.answer()
    started = timezone.now()
    _, cards = await sync_to_async(search)(user)
    if callback.data == "browse:next":
        queue = await state.get_value("queue")
        if not queue:
            return
        started = None
        try:
            await message.edit_reply_markup(
                reply_markup=await state.get_value("old_buttons")
            )
        except TelegramBadRequest:
            pass
    else:
        mode = callback.data.split(":")[1]
        queue = {
            "mode": mode,
            "seen": 0,
            "items": [
                (c.listing.pk, c.listing.publication, c.new)
                for c in cards
                if mode == "all" or c.suitable
            ],
        }
    fit = queue["mode"] == "fit"
    current = {(c.listing.pk, c.listing.publication): c for c in cards}
    while queue["items"]:
        pk, publication, new = queue["items"].pop(0)
        card = current.get((pk, publication))
        if card and (not fit or card.suitable):
            card.new = new
            queue["seen"] += 1
            await send_card(message, state, user, card, queue=queue, started=started)
            return
    seen = queue["seen"]
    rows = []
    if fit:
        rows.append((f"🚲 Все велосипеды ({len(cards)})", "browse:all"))
    if seen:
        text = (
            "🎉 Вы посмотрели все подходящие велосипеды!"
            if fit
            else "🏁 Вы посмотрели все велосипеды!"
        )
        text += f"\nПосмотрено — {seen} из {seen}"
        rows.append(("🔄 Смотреть заново", "browse:" + queue["mode"]))
    else:
        text = (
            "😔 Пока нет подходящих велосипедов"
            if fit
            else "Пока нет велосипедов. Загляните позже."
        )
        rows.append(REQUEST)
    await screen(message, state, text, [*rows, ("← Назад", "rent:search")])


async def resolve_card(user: User, key: str) -> tuple[Card, None] | tuple[None, str]:
    pk, version, _ = map(int, key.split(":"))
    _, cards = await sync_to_async(search)(user)
    for card in cards:
        if card.listing.pk == pk and card.listing.publication == version:
            return card, None
    paused = await Listing.objects.filter(
        pk=pk, publication=version, status=ListingStatus.PAUSED
    ).aexists()
    return (
        None,
        "Объявление временно недоступно."
        if paused
        else "Объявление больше неактуально.",
    )


KEY = r"[1-9][0-9]{0,17}:[1-9][0-9]{0,9}:[0-9]{1,18}"


@router.callback_query(F.data.regexp(r"^(photos|open):" + KEY + "$"))
async def open_card(
    callback: CallbackQuery, message: Message, state: FSMContext, user: User
) -> None:
    action, key = callback.data.split(":", 1)
    card, error = await resolve_card(user, key)
    await callback.answer(error)
    if not card:
        return
    if action == "open" and await state.get_state():
        await message.answer(bike(card), reply_markup=card_buttons(card, active=False))
        await sync_to_async(record_view)(user, card.listing)
        return
    if action == "photos":
        try:
            await preview_photos(message, card.listing.photo_ids)
        except TelegramBadRequest:
            await message.answer("Фотографии недоступны.")
    else:
        await send_card(message, state, user, card)


async def return_to_bike(message: Message, state: FSMContext, user: User) -> bool:
    key = await state.get_value("return_bike")
    if not key:
        return False
    card, error = await resolve_card(user, key)
    if card:
        await send_card(message, state, user, card)
    else:
        await screen(message, state, error, [("🔍 Поиск", "rent:search")])
    return True


@router.callback_query(F.data.regexp("^apply:" + KEY + "$"))
async def respond(
    callback: CallbackQuery, message: Message, user: User, state: FSMContext
) -> None:
    key = callback.data.split(":", 1)[1]
    card, error = await resolve_card(user, key)
    if not card:
        await callback.answer(error, show_alert=True)
        return
    if card.pending:
        await callback.answer("✅ Отклик уже отправлен")
        return
    if await state.get_state() and (
        key != card.key or not card.required or not user.phone
    ):
        await callback.answer(
            "Завершите или отмените заполнение анкеты, чтобы сохранить введённые данные.",
            show_alert=True,
        )
        return
    if key != card.key:
        await callback.answer("Условия изменились. Проверьте обновлённое объявление.")
        await send_card(message, state, user, card)
        return
    if not card.required or not user.phone:
        await callback.answer()
        request = await sync_to_async(get_rental_request)(user)
        row = (
            REQUEST if request else ("📝 Создать заявку", "rent:rental_request:create")
        )
        await screen(
            message,
            state,
            "Чтобы откликнуться, создайте или обновите активную заявку "
            "и подтвердите телефон. После этого вы вернётесь к велосипеду.",
            [row, ("← Назад", "rent:search")],
        )
        await state.update_data(return_bike=key)
        return
    try:
        item = await sync_to_async(apply)(user, key)
    except ResponseError as exc:
        await callback.answer(str(exc), show_alert=True)
        return
    await callback.answer("✅ Отклик отправлен")
    await notify_response(message.bot, item)
    card.pending = True
    active = message.message_id == await state.get_value("active_message_id")
    if active:
        await state.update_data(old_buttons=card_buttons(card, active=False))
    try:
        await message.edit_reply_markup(
            reply_markup=card_buttons(
                card,
                next_page=active and bool(await state.get_value("queue")),
                active=active,
            )
        )
    except TelegramBadRequest:
        pass
