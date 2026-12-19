# uv run python backend/manage.py shell < backend/locations/seed.py

from locations.models import City, District, Microdistrict

city, _ = City.objects.get_or_create(name="Пермь")

locations = {
    "Дзержинский": [
        ("Парковый", "58.000000", "56.150000"),
    ],
    "Мотовилихинский": [
        ("Садовый", "58.008333", "56.300000"),
    ],
    "Орджоникидзевский": [
        ("Гайва", "58.113056", "56.299444"),
    ],
    "Кировский": [
        ("Закамск", "58.000000", "55.950000"),
    ],
}

for district_name, microdistricts in locations.items():
    district, _ = District.objects.get_or_create(
        city=city,
        name=district_name,
    )

    for name, latitude, longitude in microdistricts:
        Microdistrict.objects.update_or_create(
            district=district,
            name=name,
            defaults={
                "latitude": latitude,
                "longitude": longitude,
            },
        )

print("География загружена!")
