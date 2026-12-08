from django.core.management.base import BaseCommand

from config.constants import DEFAULT_PLANS
from core.models import Plan


class Command(BaseCommand):
    help = "Create the default rate-limit plans if they do not exist."

    def handle(self, *args, **options):
        for name, requests_per_minute in DEFAULT_PLANS.items():
            # get_or_create (not update_or_create) so limits edited in the
            # admin are not reset every time the container starts.
            plan, created = Plan.objects.get_or_create(
                name=name, defaults={"requests_per_minute": requests_per_minute}
            )
            status = "created" if created else "exists"
            self.stdout.write(f"{plan} - {status}")
