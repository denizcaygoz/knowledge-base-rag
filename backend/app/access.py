"""Maps a role to the documents it may read. This is the only place that knows the mapping."""

from enum import StrEnum


class Role(StrEnum):
    EMPLOYEE = "employee"
    HR = "hr"
    ENGINEER = "engineer"


ALLOWED_ACCESS = {
    Role.EMPLOYEE: ["all"],
    Role.HR: ["all", "hr"],
    Role.ENGINEER: ["all", "engineering"],
}
