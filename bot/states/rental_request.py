from aiogram.fsm.state import State, StatesGroup


class RentalRequestStates(StatesGroup):
    district = State()
    microdistrict = State()
    preferred_price = State()
    max_price = State()
    dates = State()
    description = State()
    confirmation = State()