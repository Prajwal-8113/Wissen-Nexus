import logging

from django.core.management.base import BaseCommand

from apps.site24x7.services.client import _configured_sync_interval, _sync_loop


class Command(BaseCommand):
    help = "Run the Nexus Site24x7 polling worker."

    def handle(self, *args, **options):
        logging.basicConfig(level=logging.INFO)
        self.stdout.write("Starting Site24x7 collector.")
        _sync_loop(_configured_sync_interval())
