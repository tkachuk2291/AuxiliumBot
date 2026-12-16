import hashlib
import hmac
import json
import time
from urllib.parse import urlencode

from django.test import override_settings
from django.urls import reverse
from rest_framework.test import APITestCase

from . import services
from .models import AdminSession, Author, Event, LoginCode, Partner, SiteSettings

TOKEN = "123:TEST"
OWNER = 564395362


def init_data(user_id: int, token: str = TOKEN, age: int = 0) -> str:
    pairs = {"auth_date": str(int(time.time()) - age), "user": json.dumps({"id": user_id, "first_name": "Anton"}), "query_id": "q"}
    check = "\n".join(f"{k}={v}" for k, v in sorted(pairs.items()))
    secret = hmac.new(b"WebAppData", token.encode(), hashlib.sha256).digest()
    pairs["hash"] = hmac.new(secret, check.encode(), hashlib.sha256).hexdigest()
    return urlencode(pairs)


@override_settings(BOT_TOKEN=TOKEN, ALLOWED_IDS=[str(OWNER)])
class AuxApiTests(APITestCase):
    def admin(self):
        self.client.credentials(HTTP_X_INIT_DATA=init_data(OWNER))

    def test_me_recognises_owner_and_rejects_forged_init(self):
        self.admin()
        self.assertTrue(self.client.get(reverse("me")).json()["owner"])
        self.client.credentials(HTTP_X_INIT_DATA=init_data(OWNER, token="999:OTHER"))
        self.assertFalse(self.client.get(reverse("me")).json()["owner"])
        self.client.credentials(HTTP_X_INIT_DATA=init_data(OWNER, age=8 * 86400))
        self.assertFalse(self.client.get(reverse("me")).json()["owner"])

    def test_non_admin_cannot_write(self):
        self.client.credentials(HTTP_X_INIT_DATA=init_data(42))
        r = self.client.post(reverse("authors"), {"items": []}, format="json")
        self.assertEqual(r.status_code, 403)
        self.assertIn("error", r.json())

    def test_authors_empty_returns_null_then_full_list_replace(self):
        self.assertIsNone(self.client.get(reverse("authors")).json()["items"])
        self.admin()
        items = [{"handle": "@first", "name": "One", "tags": "Право, Курсові"}, {"handle": "second", "name": "Two", "img": "evil.jpg"}]
        data = self.client.post(reverse("authors"), {"items": items, "action": "add"}, format="json").json()["items"]
        self.assertEqual([a["handle"] for a in data], ["first", "second"])
        self.assertEqual(data[0]["tags"], ["Право", "Курсові"])
        self.assertEqual(data[1]["img"], "")
        self.client.post(reverse("authors"), {"items": items[::-1]}, format="json")
        self.assertEqual(list(Author.objects.values_list("handle", flat=True)), ["second", "first"])

    def test_author_validation(self):
        self.admin()
        r = self.client.post(reverse("authors"), {"items": [{"handle": "bad handle!", "name": "X"}]}, format="json")
        self.assertEqual(r.status_code, 400)

    def test_settings_defaults_and_update_bumps_menu_version(self):
        d = self.client.get(reverse("settings")).json()
        self.assertEqual(d["group"], services.GROUP)
        self.assertEqual(len(d["packages"]), 2)
        self.assertIn("defButtons", d)
        self.admin()
        r = self.client.post(reverse("settings"), {"group": "@new_group", "buttons": [{"text": "Hi", "kind": "tab", "value": "rules", "same": True}]}, format="json")
        self.assertEqual(r.json()["group"], "https://t.me/new_group")
        self.assertFalse(r.json()["buttons"][0]["same"])
        self.assertEqual(SiteSettings.load().menu_version, 1)
        r = self.client.post(reverse("settings"), {"packages": [{"title": "Рік", "price": "8 500", "old": 100}]}, format="json")
        self.assertEqual(r.json()["packages"][0]["price"], 8500)
        self.assertEqual(r.json()["packages"][0]["old"], 0)
        self.assertEqual(SiteSettings.load().menu_version, 1)
        self.assertEqual(self.client.post(reverse("settings"), {"text": " "}, format="json").status_code, 400)

    def test_partner_crud_and_move(self):
        self.admin()
        mk = lambda t: self.client.post(reverse("partners"), {"blocks": [{"type": "title", "label": "Назва", "value": t},
                                                                         {"type": "button", "value": {"text": "Go", "link": "@shop"}}]}, format="json").json()["item"]
        a, b = mk("A"), mk("B")
        self.assertEqual(a["blocks"][1]["value"]["link"], "https://t.me/shop")
        self.client.post(reverse("partner-move"), {"id": b["id"], "dir": "up"}, format="json")
        titles = [p["blocks"][0]["value"] for p in self.client.get(reverse("partners")).json()["items"]]
        self.assertEqual(titles, ["B", "A"])
        self.client.post(reverse("partners"), {"id": a["id"], "blocks": [{"type": "title", "value": "A2"}]}, format="json")
        self.assertEqual(Partner.objects.get(pk=a["id"]).blocks[0]["value"], "A2")
        self.client.delete(reverse("partner-detail", args=[a["id"]]))
        self.assertEqual(Partner.objects.count(), 1)
        self.assertEqual(self.client.post(reverse("partners"), {"blocks": []}, format="json").status_code, 400)

    def test_login_code_is_single_use_and_session_works(self):
        code = services.create_login(OWNER, "Anton", "ant")
        self.assertIsNone(services.create_login(42, "X", ""))
        r = self.client.post(reverse("login-redeem"), {"code": code}, format="json")
        self.assertEqual(r.status_code, 200)
        token = r.json()["token"]
        self.assertEqual(self.client.post(reverse("login-redeem"), {"code": code}, format="json").status_code, 400)
        self.client.credentials(HTTP_X_SESSION=token)
        self.assertTrue(self.client.get(reverse("me")).json()["owner"])
        self.client.post(reverse("logout"))
        self.assertFalse(AdminSession.objects.exists())

    def test_expired_login_code(self):
        LoginCode.objects.create(code="old", uid=OWNER, created=int(time.time()) - 1000)
        self.assertEqual(self.client.post(reverse("login-redeem"), {"code": "old"}, format="json").status_code, 400)

    def test_revoke_session_only_for_its_owner(self):
        AdminSession.objects.create(token="t", sid="abc", uid=OWNER, created=0, expires=int(time.time()) + 100)
        self.assertFalse(services.revoke_session("abc", 42))
        self.assertTrue(services.revoke_session("abc", OWNER))

    def test_track_records_events_and_marks_admin(self):
        body = {"vid": "v1", "sid": "s1", "src": "miniapp", "init": init_data(OWNER),
                "events": [{"event": "visit", "target": "authors", "extra": {"device": "iOS"}}, {"event": "bot_start"}, {"event": "hack"}]}
        r = self.client.generic("POST", reverse("track"), json.dumps(body), content_type="text/plain")
        self.assertEqual(r.status_code, 204)
        self.assertEqual(Event.objects.count(), 1)
        e = Event.objects.get()
        self.assertEqual((e.src, e.admin, e.uid), ("miniapp", 1, OWNER))

    def test_stats_summary_counts_non_admin_visits(self):
        now = int(time.time())
        Event.objects.create(ts=now, vid="a", sid="1", src="site", event="visit", target="authors", extra='{"device": "iOS"}')
        Event.objects.create(ts=now, vid="b", sid="2", src="site", event="search", target="право", extra='{"found": "0"}')
        Event.objects.create(ts=now, vid="c", sid="3", src="site", event="visit", extra="{}", admin=1)
        from .stats import summary
        s = summary()
        self.assertEqual(s["day"]["visitors"], 1)
        self.assertEqual(s["day"]["empty_searches"], [["право", 1]])
        self.assertEqual(s["total"], 2)

    def test_upload_rejects_non_images(self):
        from django.core.files.uploadedfile import SimpleUploadedFile
        self.admin()
        r = self.client.post(reverse("upload"), {"file": SimpleUploadedFile("x.txt", b"hello")}, format="multipart")
        self.assertEqual(r.status_code, 400)
