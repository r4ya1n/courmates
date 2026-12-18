from aiogram.fsm.state import State, StatesGroup


class CreateListing(StatesGroup):
    district = State()
    microdistrict = State()
    bike_model = State()
    battery_count = State()
    battery_capacity = State()
    equipment = State()
    custom_equipment = State()
    photos = State()
    price_per_day = State()
    dates = State()
    description = State()
    confirmation = State()
