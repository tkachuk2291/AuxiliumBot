import json

from django.core.management.base import BaseCommand

from community.stats import summary


class Command(BaseCommand):
    help = "Print the site analytics summary as one JSON line (used by AdminBot)."

    def handle(self, *args, **options):
        self.stdout.write(json.dumps(summary(), ensure_ascii=False))
