import json
import logging
import time
import uuid

from django.conf import settings
from django.db import transaction
from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.parsers import MultiPartParser
from rest_framework.response import Response
from rest_framework.throttling import AnonRateThrottle
from rest_framework.views import APIView

from . import serializers as S, services, stats, telegram
from .auth import IsAuxAdmin, resolve_user
from .models import Author, Emoji, Partner

log = logging.getLogger("partners")
NO_STORE = {"Cache-Control": "no-store"}
MAX_IMAGE = 8 * 1024 * 1024
IMAGE_TYPES = {b"\xff\xd8\xff": ".jpg", b"\x89PNG": ".png", b"RIFF": ".webp", b"GIF8": ".gif"}
AUTHOR_FIELDS = ("handle", "name", "img", "headline", "about", "sections", "tags", "badges")


def error(message: str, code: int = 400) -> Response:
    return Response({"error": message}, status=code)


def author_dict(a: Author) -> dict:
    return {f: getattr(a, f) for f in AUTHOR_FIELDS}


def partner_dict(p: Partner) -> dict:
    return {"id": p.id, "template": p.template, "blocks": p.blocks, "updated": p.updated}


class AdminView(APIView):
    def get_permissions(self):
        return [IsAuxAdmin()] if self.request.method not in ("GET", "HEAD", "OPTIONS") else []


class MeView(APIView):
    @extend_schema(summary="Is the current Telegram user / session an Auxilium admin", responses=S.MeSerializer)
    def get(self, request):
        user = request.user
        owner = bool(user and user.id in services.owners())
        log.info("Owner check", extra={"user_id": getattr(user, "id", None), "has_init": bool(request.headers.get("X-Init-Data")),
                                       "has_session": bool(request.headers.get("X-Session")), "valid": bool(user), "owner": owner})
        return Response({"owner": owner, "name": user.first_name if owner else ""})


class LoginRedeemView(APIView):
    authentication_classes = []

    @extend_schema(summary="Exchange a one-time login code from the bot for a 30-day admin session",
                   request=S.CodeSerializer, responses={200: S.LoginSerializer, 400: S.ErrorSerializer, 403: S.ErrorSerializer})
    def post(self, request):
        agent = request.headers.get("User-Agent", "")
        try:
            session, name = services.redeem_login(str(request.data.get("code", "")), agent)
        except services.Invalid as e:
            return error(str(e))
        except PermissionError as e:
            return error(str(e), 403)
        telegram.login_notice(session.uid, session.sid, agent)
        return Response({"token": session.token, "name": name})


class LogoutView(APIView):
    authentication_classes = []

    @extend_schema(summary="End the admin session from the X-Session header", request=None, responses=S.OkSerializer)
    def post(self, request):
        from .models import AdminSession
        AdminSession.objects.filter(token=request.headers.get("X-Session", "")).delete()
        return Response({"ok": True})


class SettingsView(AdminView):
    @extend_schema(summary="Group link, packages and bot menu", responses=S.SettingsPublicSerializer)
    def get(self, request):
        return Response(dict(services.site_settings(), defText=services.DEFAULT_TEXT, defButtons=services.DEFAULT_BUTTONS), headers=NO_STORE)

    @extend_schema(summary="Update any of group, packages, text, buttons, effect (admins)", request=S.SettingsUpdateSerializer,
                   responses={200: S.SettingsSerializer, 400: S.ErrorSerializer, 403: S.ErrorSerializer})
    def post(self, request):
        try:
            data, menu_changed = services.update_settings(request.data if isinstance(request.data, dict) else {})
        except services.Invalid as e:
            return error(str(e))
        log.info("Settings saved", extra={"user_id": request.user.id, "group": data["group"], "packages": len(data["packages"]),
                                         "buttons": len(data["buttons"]), "menu_changed": menu_changed})
        return Response(data)


class AuthorsView(AdminView):
    @extend_schema(summary="Verified authors in display order (null until the first save)", responses=S.AuthorListSerializer)
    def get(self, request):
        items = [author_dict(a) for a in Author.objects.all()]
        return Response({"items": items or None}, headers=NO_STORE)

    @extend_schema(summary="Replace the whole author list (admins)", request=S.AuthorSaveSerializer,
                   responses={200: S.AuthorListSerializer, 400: S.ErrorSerializer, 403: S.ErrorSerializer})
    def post(self, request):
        raw = request.data.get("items") if isinstance(request.data, dict) else None
        if not isinstance(raw, list) or len(raw) > 300:
            return error("Невірні дані")
        items = []
        for a in raw:
            item = services.clean_author(a if isinstance(a, dict) else {})
            if item is None:
                label = a.get("name", "") if isinstance(a, dict) else ""
                return error(f"Перевір ім'я та нік автора «{label}»")
            items.append(item)
        with transaction.atomic():
            Author.objects.all().delete()
            Author.objects.bulk_create([Author(order=i, **item) for i, item in enumerate(items)])
        log.info("Authors saved", extra={"user_id": request.user.id, "count": len(items), "action": str(request.data.get("action", ""))[:40]})
        return Response({"items": items})


class PartnersView(AdminView):
    @extend_schema(summary="Partner cards built from blocks", responses=S.PartnerListSerializer)
    def get(self, request):
        return Response({"items": [partner_dict(p) for p in Partner.objects.all()]}, headers=NO_STORE)

    @extend_schema(summary="Create or update a partner card (admins)", request=S.PartnerSaveSerializer,
                   responses={200: S.PartnerItemSerializer, 400: S.ErrorSerializer, 403: S.ErrorSerializer})
    def post(self, request):
        body = request.data if isinstance(request.data, dict) else {}
        blocks = services.clean_blocks(body.get("blocks"))
        if not services.title_of(blocks):
            return error("Заповни назву партнера")
        with transaction.atomic():
            partner = Partner.objects.filter(pk=body.get("id") or "").first()
            if partner is None:
                last = Partner.objects.order_by("-order").first()
                partner = Partner(order=(last.order + 1) if last else 0)
            partner.template = str(body.get("template", ""))[:40]
            partner.blocks = blocks
            partner.updated = int(time.time())
            partner.save()
        log.info("Partner saved", extra={"user_id": request.user.id, "partner": partner.id, "title": services.title_of(blocks)})
        return Response({"item": partner_dict(partner)})


class PartnerDetailView(AdminView):
    @extend_schema(summary="Delete a partner card (admins)", responses=S.OkSerializer)
    def delete(self, request, pk):
        Partner.objects.filter(pk=pk).delete()
        log.info("Partner deleted", extra={"user_id": request.user.id, "partner": pk})
        return Response({"ok": True})


class PartnerMoveView(AdminView):
    @extend_schema(summary="Move a partner card up or down (admins)", request=S.MoveSerializer, responses=S.OkSerializer)
    def post(self, request):
        with transaction.atomic():
            items = list(Partner.objects.select_for_update())
            idx = next((i for i, x in enumerate(items) if x.id == request.data.get("id")), None)
            step = -1 if request.data.get("dir") == "up" else 1
            if idx is not None and 0 <= idx + step < len(items):
                items[idx], items[idx + step] = items[idx + step], items[idx]
                for i, p in enumerate(items):
                    if p.order != i:
                        p.order = i
                        p.save(update_fields=["order"])
        return Response({"ok": True})


class UploadView(AdminView):
    parser_classes = [MultiPartParser]

    @extend_schema(summary="Upload a photo for a partner or author card (admins)", request={"multipart/form-data": S.UploadSerializer},
                   responses={200: S.UrlSerializer, 400: S.ErrorSerializer, 413: S.ErrorSerializer})
    def post(self, request):
        f = request.FILES.get("file") or next(iter(request.FILES.values()), None)
        if f is None:
            return error("Немає файлу")
        if f.size > MAX_IMAGE:
            return error("Фото більше 8 МБ", 413)
        data = f.read()
        ext = next((e for sig, e in IMAGE_TYPES.items() if data[:len(sig)] == sig), None)
        if not ext:
            return error("Це не схоже на фото (jpg, png, webp, gif)")
        folder = settings.MEDIA_ROOT / "uploads"
        folder.mkdir(parents=True, exist_ok=True)
        name = uuid.uuid4().hex[:16] + ext
        (folder / name).write_bytes(data)
        log.info("Image uploaded", extra={"user_id": request.user.id, "file": name, "size": len(data)})
        return Response({"url": "uploads/" + name})


class EmojiView(APIView):
    @extend_schema(summary="Animated premium emoji library for bot buttons", responses=S.EmojiListSerializer)
    def get(self, request):
        items = sorted(Emoji.objects.all(), key=lambda e: e.source != "admin")
        return Response({"items": [{"id": e.id, "emoji": e.emoji, "file": "emoji/" + e.file} for e in items]}, headers=NO_STORE)


class TrackThrottle(AnonRateThrottle):
    scope = "track"

    def get_cache_key(self, request, view):
        peer = request.headers.get("X-Forwarded-For", request.META.get("REMOTE_ADDR", "")).split(",")[0].strip()
        return self.cache_format % {"scope": self.scope, "ident": peer}


class TrackView(APIView):
    authentication_classes = []
    throttle_classes = [TrackThrottle]
    parser_classes = []

    @extend_schema(summary="Analytics beacon: batch of page events (no IP stored)", request={"text/plain": S.TrackSerializer}, responses={204: None})
    def post(self, request):
        try:
            body = json.loads(request.body or b"{}")
        except ValueError:
            return Response(status=status.HTTP_400_BAD_REQUEST)
        if not isinstance(body, dict):
            return Response(status=status.HTTP_400_BAD_REQUEST)
        stats.record_batch(body, resolve_user(str(body.get("init", "")), str(body.get("sess", ""))))
        return Response(status=status.HTTP_204_NO_CONTENT)
