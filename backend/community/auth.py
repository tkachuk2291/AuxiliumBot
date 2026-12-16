from dataclasses import dataclass

from rest_framework import permissions
from rest_framework.authentication import BaseAuthentication

from . import services


@dataclass
class TelegramUser:
    id: int
    first_name: str = ""
    last_name: str = ""
    username: str = ""
    session: str = ""
    is_authenticated: bool = True

    @property
    def display(self) -> str:
        name = " ".join(x for x in (self.first_name, self.last_name) if x)
        return f"{name} @{self.username}" if self.username else name

    @classmethod
    def from_dict(cls, d: dict) -> "TelegramUser":
        return cls(id=int(d.get("id")), first_name=d.get("first_name", "") or "", last_name=d.get("last_name", "") or "",
                   username=d.get("username", "") or "", session=d.get("session", "") or "")


def resolve_user(init: str, session: str) -> TelegramUser | None:
    data = services.check_init(init) or services.session_user(session)
    return TelegramUser.from_dict(data) if data and data.get("id") else None


class TelegramAuthentication(BaseAuthentication):
    def authenticate(self, request):
        user = resolve_user(request.headers.get("X-Init-Data", ""), request.headers.get("X-Session", ""))
        return (user, None) if user else None


class IsAuxAdmin(permissions.BasePermission):
    message = "forbidden"

    def has_permission(self, request, view):
        return bool(request.user and request.user.id in services.owners())

