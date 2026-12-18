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
    Equipment,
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


# Комплектация

equipment_data = {
    10: "Зарядное устройство",
    20: "Замок",
    30: "Термокороб",
    40: "Держатель телефона",
    50: "Дождевик",
    60: "Шлем",
    70: "Дополнительное освещение",
}


# Объявления
# Номера предметов соответствуют ключам equipment_data.
# Идентификаторы фотографий тестовые, отправлять их в Telegram нельзя.

listings_data = [
    {
        "owner": 0,
        "area": "Садовый",
        "days": [1, 2, 3, 5, 7],
        "equipment": [10, 20, 40],
        "bike_model": "Minako V8",
        "battery_count": 2,
        "battery_capacity": "2 по 30 А·ч",
        "custom_equipment": "Насос, запасная камера",
        "photo_ids": ["test_v8_cover", "test_v8_side", "test_v8_batteries"],
        "price_per_day": 500,
        "status": ListingStatus.ACTIVE,
        "description": "Два аккумулятора, замок и зарядка в комплекте.",
    },
    {
        "owner": 1,
        "area": "Парковый",
        "days": [2, 3, 4, 6, 8],
        "equipment": [10, 30, 50],
        "bike_model": "Kugoo V3",
        "battery_count": 1,
        "battery_capacity": "60 А·ч",
        "custom_equipment": "",
        "photo_ids": ["test_v3_cover", "test_v3_box"],
        "price_per_day": 600,
        "status": ListingStatus.ACTIVE,
        "description": "Сдаю в свободные от работы дни.",
    },
    {
        "owner": 2,
        "area": "Гайва",
        "days": [1, 4, 5, 7, 9],
        "equipment": [10, 20, 60, 70],
        "bike_model": "Minako Monster",
        "battery_count": 2,
        "battery_capacity": "30 + 45 А·ч",
        "custom_equipment": "Набор инструментов",
        "photo_ids": ["test_monster_cover", "test_monster_lights"],
        "price_per_day": 750,
        "status": ListingStatus.PAUSED,
        "description": "Хорошее состояние, большой запас хода.",
    },
    {
        "owner": 3,
        "area": "Закамск",
        "days": [3, 5, 6, 7, 10],
        "equipment": [],
        "bike_model": "Kugoo Kirin V1",
        "battery_count": 1,
        "battery_capacity": "30 А·ч",
        "custom_equipment": "",
        "photo_ids": ["test_kirin_cover"],
        "price_per_day": 450,
        "status": ListingStatus.ACTIVE,
        "description": "",
    },
    {
        "owner": 4,
        "area": "Садовый",
        "days": [1, 2, 5, 8, 10],
        "equipment": [10, 20, 30, 40, 60],
        "bike_model": "Minako V12",
        "battery_count": 2,
        "battery_capacity": "2 по 45 А·ч",
        "custom_equipment": "Усиленный багажник",
        "photo_ids": [
            "test_v12_cover",
            "test_v12_side",
            "test_v12_rack",
            "test_v12_battery",
            "test_v12_controls",
        ],
        "price_per_day": 800,
        "status": ListingStatus.PAUSED,
        "description": "Новый велосипед, усиленный багажник.",
    },
]


# Заявки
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

        if (
            user.telegram_id is not None
            or user.is_staff
            or user.is_superuser
            or user.has_usable_password()
            or user.telegram_username != f"test_user_{index}"
            or (user.first_name, user.last_name) != (first_name, last_name)
        ):
            raise RuntimeError(f"Имя {user.username} уже занято")

        users.append(user)

    equipment: dict[int, Equipment] = {}
    for sort_order, name in equipment_data.items():
        item, _ = Equipment.objects.get_or_create(
            name=name, defaults={"sort_order": sort_order}
        )
        equipment[sort_order] = item

    # Загрузка объявлений

    for row in listings_data:
        defaults = row.copy()
        owner = users[defaults.pop("owner")]
        days = defaults.pop("days")
        selected = [equipment[key] for key in defaults.pop("equipment")]
        defaults["microdistrict"] = Microdistrict.objects.get(
            district__city__name="Пермь",
            name=defaults.pop("area"),
        )

        listing, _ = Listing.objects.update_or_create(owner=owner, defaults=defaults)
        if any(not item.is_active for item in selected):
            existing = set(listing.equipment.all())
            selected = [item for item in selected if item.is_active or item in existing]
        listing.equipment.set(selected)
        ListingDate.objects.filter(listing=listing).delete()
        ListingDate.objects.bulk_create(
            [
                ListingDate(listing=listing, date=today + timedelta(days=day))
                for day in days
            ]
        )
        listings.append(listing)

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
