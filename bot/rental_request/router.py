from aiogram import F, Router

from bot.active_message import callback_message

from . import create, menu

router = Router()
router.callback_query.filter(F.data.startswith("rent:rental_request"), callback_message)
router.include_routers(menu.router, create.router)
