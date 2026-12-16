import asyncio

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError


class Command(BaseCommand):
    help = "Run the @Auxilium_Helpers_bot Telegram bot (long polling) on the Django database."

    def handle(self, *args, **options):
        if not settings.BOT_TOKEN:
            raise CommandError("BOT_TOKEN is not set")
        from community.bot import run

        asyncio.run(run())
