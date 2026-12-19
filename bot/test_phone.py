from types import SimpleNamespace
from unittest import IsolatedAsyncioTestCase
from unittest.mock import AsyncMock, patch

from bot.django_setup import setup_django

setup_django()
from bot.phone import BACK, receive


class PhoneTests(IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.state = AsyncMock()
        self.state.get_value.return_value = "renter"
        self.user = SimpleNamespace(telegram_id=7, pk=1, arefresh_from_db=AsyncMock())
        self.message = SimpleNamespace(
            text=None,
            from_user=SimpleNamespace(id=7),
            answer=AsyncMock(),
            contact=SimpleNamespace(user_id=8, phone_number="+79990000000"),
        )

    async def test_foreign_contact(self):
        await receive(self.message, self.state, self.user)
        self.user.arefresh_from_db.assert_not_awaited()
        self.state.set_state.assert_not_awaited()

    async def test_back_keeps_draft(self):
        self.message.text = BACK
        with patch("bot.rental_request.screens.confirmation") as preview:
            await receive(self.message, self.state, self.user)
            preview.assert_awaited_once_with(self.message, self.state)
            self.state.clear.assert_not_awaited()

    async def test_own_contact_continues_publication(self):
        self.message.contact.user_id = 7
        with (
            patch("bot.phone.User.objects.filter") as query,
            patch("bot.rental_request.create.finish") as finish,
        ):
            query.return_value.aupdate = AsyncMock()
            await receive(self.message, self.state, self.user)
            query.return_value.aupdate.assert_awaited_once_with(phone="+79990000000")
            finish.assert_awaited_once()
