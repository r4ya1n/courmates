# uv run python backend/manage.py shell < backend/rentals/seed.py

from datetime import timedelta

from django.conf import settings
from django.contrib.auth.hashers import make_password
from django.db import transaction
from django.utils import timezone
from locations.models import Microdistrict
from users.models import User

from rentals.choices import (
    ListingStatus,
    RentalRequestStatus,
    ResponseInitiator,
    ResponseStatus,
)
from rentals.models import (
    Listing,
    ListingDate,
    RentalRequest,
    RentalRequestDate,
    Response,
)

today = timezone.localdate()

if not settings.DEBUG:
    raise RuntimeError("Загрузка тестовых данных доступна только при DEBUG=True")


# Пользователи

users_data = [
    ("Александр", "Иванов"),
    ("Михаил", "Петров"),
    ("Дмитрий", "Смирнов"),
    ("Артём", "Кузнецов"),
    ("Максим", "Волков"),
    ("Иван", "Соколов"),
    ("Андрей", "Орлов"),
    ("Никита", "Морозов"),
    ("Егор", "Попов"),
    ("Даниил", "Козлов"),
    ("Кирилл", "Новиков"),
    ("Роман", "Фёдоров"),
]


# Объявления
# Владелец, модель, микрорайон, цена, доступные дни, описание

listings_data = [
    (
        0,
        "Minako V8",
        "Садовый",
        500,
        [1, 2, 3, 5, 7],
        "Два аккумулятора, замок и зарядка в комплекте.",
    ),
    (
        1,
        "Kugoo V3",
        "Парковый",
        600,
        [2, 3, 4, 6, 8],
        "Сдаю в свободные от работы дни.",
    ),
    (
        2,
        "Minako Monster",
        "Гайва",
        750,
        [1, 4, 5, 7, 9],
        "Хорошее состояние, большой запас хода.",
    ),
    (
        3,
        "Kugoo Kirin V1",
        "Закамск",
        450,
        [3, 5, 6, 7, 10],
        "Ищу постоянного напарника.",
    ),
    (
        4,
        "Minako V12",
        "Садовый",
        800,
        [1, 2, 5, 8, 10],
        "Новый велосипед, усиленный багажник.",
    ),
]


# Заявки
# Автор, микрорайон, желаемая цена, максимальная цена, дни, пожелания

# Автор, микрорайон, желаемая цена, максимальная цена,
# дни, статус, пожелания

requests_data = [
    (
        5,
        "Садовый",
        400,
        550,
        [1, 2, 3],
        RentalRequestStatus.ACTIVE,
        "Ищу велосипед для работы курьером.",
    ),
    (
        6,
        "Парковый",
        500,
        700,
        [2, 3, 5],
        RentalRequestStatus.ACTIVE,
        "Желательно два аккумулятора.",
    ),
    (
        7,
        "Гайва",
        600,
        800,
        [1, 4, 7],
        RentalRequestStatus.ACTIVE,
        "Нужен большой запас хода.",
    ),
    (
        8,
        "Закамск",
        350,
        500,
        [3, 6, 8],
        RentalRequestStatus.ACTIVE,
        "Рассмотрю недорогие варианты.",
    ),
    (
        9,
        "Парковый",
        500,
        900,
        [2, 5, 10],
        RentalRequestStatus.ACTIVE,
        "Готов забирать велосипед в соседнем микрорайоне.",
    ),
    (
        10,
        "Садовый",
        450,
        650,
        [2, 4, 6],
        RentalRequestStatus.PAUSED,
        "Временно приостановил поиск.",
    ),
    (
        11,
        "Гайва",
        400,
        600,
        [1, 3, 5],
        RentalRequestStatus.PAUSED,
        "Планирую начать работать курьером.",
    ),
]


# Отклики
# Объявление, заявка, инициатор, статус, сообщение

responses_data = [
    (
        0,
        0,
        ResponseInitiator.RENTER,
        ResponseStatus.PENDING,
        "Привет! Велосипед ещё свободен?",
    ),
    (
        1,
        1,
        ResponseInitiator.OWNER,
        ResponseStatus.ACCEPTED,
        "Могу предложить свой велосипед.",
    ),
    (
        2,
        2,
        ResponseInitiator.RENTER,
        ResponseStatus.REJECTED,
        "Интересует аренда на несколько дней.",
    ),
    (
        3,
        3,
        ResponseInitiator.OWNER,
        ResponseStatus.PENDING,
        "Давай обсудим условия аренды.",
    ),
    (
        4,
        4,
        ResponseInitiator.RENTER,
        ResponseStatus.CANCELLED,
        "Подходит ваш велосипед.",
    ),
]


users = []
listings = []
requests = []


with transaction.atomic():
    # Загрузка пользователей

    for index, (first_name, last_name) in enumerate(users_data, start=1):
        user, _ = User.objects.get_or_create(
            username=f"seed_user_{index}",
            defaults={
                "first_name": first_name,
                "last_name": last_name,
                "telegram_username": f"test_user_{index}",
                "password": make_password(None),
            },
        )

        if user.telegram_id is not None or user.is_staff:
            raise RuntimeError(f"Имя {user.username} уже занято")

        users.append(user)

    # Загрузка объявлений

    for owner, bike, district, price, days, description in listings_data:
        microdistrict = Microdistrict.objects.get(
            district__city__name="Пермь",
            name=district,
        )

        listing, _ = Listing.objects.update_or_create(
            owner=users[owner],
            defaults={
                "status": ListingStatus.ACTIVE,
                "battery_count": 2,
                "battery_capacity": "2 по 30 А·ч",
                "bike_model": bike,
                "microdistrict": microdistrict,
                "price_per_day": price,
                "description": description,
                "photo_ids": [f"test_photo_{owner}"],
            },
        )

        ListingDate.objects.filter(listing=listing).delete()

        for day in days:
            ListingDate.objects.create(
                listing=listing,
                date=today + timedelta(days=day),
            )

        listings.append(listing)

    # Загрузка заявок

    # Загрузка заявок

    for (
        author,
        district,
        preferred,
        maximum,
        days,
        status,
        description,
    ) in requests_data:
        microdistrict = Microdistrict.objects.get(
            district__city__name="Пермь",
            name=district,
        )

        rental_request, _ = RentalRequest.objects.update_or_create(
            author=users[author],
            defaults={
                "microdistrict": microdistrict,
                "preferred_price": preferred,
                "max_price": maximum,
                "status": status,
                "description": description,
            },
        )

        rental_request.required_dates.all().delete()

        RentalRequestDate.objects.bulk_create(
            [
                RentalRequestDate(
                    rental_request=rental_request,
                    date=today + timedelta(days=day),
                )
                for day in days
            ]
        )

        requests.append(rental_request)

    # Загрузка откликов

    for listing, request, initiator, status, message in responses_data:
        Response.objects.exclude(status=ResponseStatus.ARCHIVED).update_or_create(
            listing=listings[listing],
            rental_request=requests[request],
            defaults={
                "initiator": initiator,
                "status": status,
                "message": message,
            },
        )


print("Тестовые данные аренды загружены!")
