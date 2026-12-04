from django.core.management.base import BaseCommand, CommandError

from apps.core.services.database import get_connection


class Command(BaseCommand):
    help = "Delete Site24x7 metric readings older than three calendar months."

    def add_arguments(self, parser):
        parser.add_argument(
            "--batch-size",
            type=int,
            default=5000,
            help="Maximum telemetry rows deleted per committed batch (default: 5000).",
        )
        parser.add_argument(
            "--dry-run",
            action="store_true",
            help="Report expired telemetry rows without deleting them.",
        )

    def handle(self, *args, **options):
        batch_size = options["batch_size"]
        if batch_size < 1 or batch_size > 50000:
            raise CommandError("Batch size must be between 1 and 50000.")

        with get_connection() as connection:
            cursor = connection.cursor()
            cursor.execute(
                "SELECT DATEADD(month, -3, SYSUTCDATETIME()), SYSUTCDATETIME()"
            )
            cutoff, checked_at = cursor.fetchone()
            cursor.execute(
                "SELECT COUNT_BIG(*) FROM dbo.NexusSite24x7Metrics WHERE recordedAt < ?",
                cutoff,
            )
            expired_count = int(cursor.fetchone()[0])

            if options["dry_run"]:
                self.stdout.write(
                    f"Dry run: {expired_count:,} Site24x7 metric rows are older than the three-month cutoff."
                )
                return

            deleted_count = 0
            while True:
                cursor.execute(
                    f"""SET NOCOUNT ON;
                        DELETE TOP ({batch_size})
                        FROM dbo.NexusSite24x7Metrics
                        WHERE recordedAt < ?;
                        SELECT @@ROWCOUNT;""",
                    cutoff,
                )
                batch_deleted = int(cursor.fetchone()[0])
                connection.commit()
                deleted_count += batch_deleted
                if batch_deleted == 0:
                    break

        self.stdout.write(
            self.style.SUCCESS(
                f"Removed {deleted_count:,} expired Site24x7 metric rows. "
                f"Cutoff checked at {checked_at.isoformat(sep=' ', timespec='seconds')} UTC."
            )
        )
