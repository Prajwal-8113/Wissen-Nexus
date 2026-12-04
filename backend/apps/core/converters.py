from uuid import UUID


class CaseInsensitiveUUIDConverter:
    regex = r"[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}"

    def to_python(self, value):
        return UUID(value)

    def to_url(self, value):
        return str(value)
