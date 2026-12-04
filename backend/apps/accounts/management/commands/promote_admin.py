from django.core.management.base import BaseCommand, CommandError

from apps.core.services.database import get_connection


class Command(BaseCommand):
    help = "Promote an existing Nexus account to administrator."

    def add_arguments(self, parser):
        parser.add_argument("username")

    def handle(self, *args, **options):
        username = options["username"].strip()
        if not username:
            raise CommandError("A username is required.")

        with get_connection() as connection:
            cursor = connection.cursor()
            cursor.execute(
                "SELECT uniqueID, isAdmin FROM dbo.NexusUsers WHERE username = ?",
                username,
            )
            account = cursor.fetchone()

        if not account:
            raise CommandError("No Nexus account matches that username.")
        if bool(account[1]):
            raise CommandError("This account already has administrator access.")

        confirmation = input(
            f"Promote {username!r} to administrator? Type PROMOTE to continue: "
        )
        if confirmation != "PROMOTE":
            raise CommandError("Promotion cancelled.")

        with get_connection() as connection:
            cursor = connection.cursor()
            cursor.execute(
                """UPDATE dbo.NexusUsers
                   SET isAdmin = 1, adminTotpSecretEncrypted = NULL,
                       adminTotpEnabled = 0, adminTotpLastCounter = NULL
                   WHERE uniqueID = ? AND isAdmin = 0""",
                str(account[0]),
            )
            if cursor.rowcount != 1:
                raise CommandError("The account changed during promotion. No admin role was applied.")
            connection.commit()

        self.stdout.write(self.style.SUCCESS(f"Administrator access enabled for {username}."))
