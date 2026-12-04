from django.core.management.base import BaseCommand, CommandError

from apps.core.services.database import get_connection


class Command(BaseCommand):
    help = "Remove administrator access from an existing Nexus account."

    def add_arguments(self, parser):
        parser.add_argument("username")

    def handle(self, *args, **options):
        username = options["username"].strip()
        confirmation = input(
            f"Remove administrator access from {username!r}? Type DEMOTE to continue: "
        )
        if confirmation != "DEMOTE":
            raise CommandError("Demotion cancelled.")

        with get_connection() as connection:
            cursor = connection.cursor()
            cursor.execute(
                """UPDATE dbo.NexusUsers
                   SET isAdmin = 0, adminTotpSecretEncrypted = NULL,
                       adminTotpEnabled = 0, adminTotpLastCounter = NULL
                   WHERE username = ? AND isAdmin = 1""",
                username,
            )
            if cursor.rowcount != 1:
                raise CommandError("No administrator account with that username was found.")
            connection.commit()

        self.stdout.write(self.style.SUCCESS(f"Administrator access removed from {username}."))
