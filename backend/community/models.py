import uuid

from django.db import models


def short_id():
    return uuid.uuid4().hex[:10]


class Author(models.Model):
    order = models.PositiveIntegerField(default=0, db_index=True)
    handle = models.CharField(max_length=40)
    name = models.CharField(max_length=80)
    img = models.CharField(max_length=300, blank=True)
    headline = models.CharField(max_length=300, blank=True)
    about = models.JSONField(default=list, blank=True)
    sections = models.JSONField(default=list, blank=True)
    tags = models.JSONField(default=list, blank=True)
    badges = models.JSONField(default=list, blank=True)

    class Meta:
        ordering = ["order", "id"]

    def __str__(self):
        return f"{self.name} @{self.handle}"


class Partner(models.Model):
    id = models.CharField(primary_key=True, max_length=20, default=short_id)
    order = models.PositiveIntegerField(default=0, db_index=True)
    template = models.CharField(max_length=40, blank=True)
    blocks = models.JSONField(default=list)
    updated = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["order", "updated"]

    def __str__(self):
        return next((b["value"] for b in self.blocks if b.get("type") == "title" and b.get("value")), self.id)


class SiteSettings(models.Model):
    group = models.CharField(max_length=500, blank=True)
    packages = models.JSONField(null=True, blank=True)
    text = models.TextField(blank=True)
    buttons = models.JSONField(null=True, blank=True)
    effect = models.CharField(max_length=32, null=True, blank=True)
    menu_version = models.PositiveIntegerField(default=0)

    class Meta:
        verbose_name_plural = "site settings"

    def __str__(self):
        return "Site settings"

    @classmethod
    def load(cls):
        obj, _ = cls.objects.get_or_create(pk=1)
        return obj


class AdminSession(models.Model):
    token = models.CharField(max_length=64, unique=True)
    sid = models.CharField(max_length=16)
    uid = models.BigIntegerField(db_index=True)
    name = models.CharField(max_length=120, blank=True)
    username = models.CharField(max_length=64, blank=True)
    created = models.PositiveIntegerField()
    expires = models.PositiveIntegerField(db_index=True)
    agent = models.CharField(max_length=200, blank=True)

    def __str__(self):
        return f"{self.name or self.uid} · {self.sid}"


class LoginCode(models.Model):
    code = models.CharField(max_length=64, unique=True)
    uid = models.BigIntegerField()
    name = models.CharField(max_length=120, blank=True)
    username = models.CharField(max_length=64, blank=True)
    created = models.PositiveIntegerField()


class Event(models.Model):
    ts = models.IntegerField(db_index=True)
    vid = models.CharField(max_length=40, blank=True)
    sid = models.CharField(max_length=40, blank=True)
    uid = models.BigIntegerField(null=True, blank=True)
    uname = models.CharField(max_length=80, blank=True)
    src = models.CharField(max_length=10)
    event = models.CharField(max_length=20)
    target = models.CharField(max_length=200, blank=True)
    extra = models.TextField(blank=True)
    admin = models.IntegerField(default=0)

    class Meta:
        db_table = "events"


class GroupMenu(models.Model):
    chat_id = models.BigIntegerField(unique=True)
    message_id = models.BigIntegerField()
    title = models.CharField(max_length=200, blank=True)


class Emoji(models.Model):
    id = models.CharField(primary_key=True, max_length=32)
    emoji = models.CharField(max_length=16, blank=True)
    file = models.CharField(max_length=80)
    source = models.CharField(max_length=16)
    added = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["added", "id"]
