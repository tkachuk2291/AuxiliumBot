from drf_spectacular.extensions import OpenApiAuthenticationExtension
from rest_framework import serializers


class TelegramAuthScheme(OpenApiAuthenticationExtension):
    target_class = "community.auth.TelegramAuthentication"
    name = ["TelegramInitData", "AdminSession"]

    def get_security_definition(self, auto_schema):
        return [
            {"type": "apiKey", "in": "header", "name": "X-Init-Data", "description": "Telegram Mini App initData, HMAC-checked with the bot token"},
            {"type": "apiKey", "in": "header", "name": "X-Session", "description": "30-day admin session token from /api/login/redeem"},
        ]


class ErrorSerializer(serializers.Serializer):
    error = serializers.CharField()


class OkSerializer(serializers.Serializer):
    ok = serializers.BooleanField()


class MeSerializer(serializers.Serializer):
    owner = serializers.BooleanField()
    name = serializers.CharField()


class CodeSerializer(serializers.Serializer):
    code = serializers.CharField()


class LoginSerializer(serializers.Serializer):
    token = serializers.CharField()
    name = serializers.CharField()


class SectionSerializer(serializers.Serializer):
    title = serializers.CharField()
    text = serializers.CharField()


class AuthorSerializer(serializers.Serializer):
    handle = serializers.CharField()
    name = serializers.CharField()
    img = serializers.CharField(allow_blank=True)
    headline = serializers.CharField(allow_blank=True)
    about = serializers.ListField(child=serializers.CharField())
    sections = SectionSerializer(many=True)
    tags = serializers.ListField(child=serializers.CharField())
    badges = serializers.ListField(child=serializers.CharField())


class AuthorListSerializer(serializers.Serializer):
    items = AuthorSerializer(many=True, allow_null=True)


class AuthorSaveSerializer(serializers.Serializer):
    items = AuthorSerializer(many=True)
    action = serializers.CharField(required=False)


class BlockSerializer(serializers.Serializer):
    type = serializers.ChoiceField(choices=["title", "image", "text", "list", "price", "button", "tags", "ad"])
    label = serializers.CharField()
    value = serializers.JSONField()


class PartnerSerializer(serializers.Serializer):
    id = serializers.CharField()
    template = serializers.CharField(allow_blank=True)
    blocks = BlockSerializer(many=True)
    updated = serializers.IntegerField()


class PartnerListSerializer(serializers.Serializer):
    items = PartnerSerializer(many=True)


class PartnerItemSerializer(serializers.Serializer):
    item = PartnerSerializer()


class PartnerSaveSerializer(serializers.Serializer):
    id = serializers.CharField(required=False, allow_null=True)
    blocks = BlockSerializer(many=True)


class MoveSerializer(serializers.Serializer):
    id = serializers.CharField()
    dir = serializers.ChoiceField(choices=["up", "down"])


class UploadSerializer(serializers.Serializer):
    file = serializers.ImageField()


class UrlSerializer(serializers.Serializer):
    url = serializers.CharField()


class PackageSerializer(serializers.Serializer):
    id = serializers.CharField()
    title = serializers.CharField()
    months = serializers.IntegerField()
    price = serializers.IntegerField()
    old = serializers.IntegerField()
    promo = serializers.CharField(allow_blank=True)
    until = serializers.CharField(allow_blank=True)
    hit = serializers.BooleanField()
    note = serializers.CharField(allow_blank=True, required=False)


class ButtonSerializer(serializers.Serializer):
    text = serializers.CharField()
    kind = serializers.ChoiceField(choices=["tab", "url", "group", "bot"])
    value = serializers.CharField(allow_blank=True)
    same = serializers.BooleanField()
    color = serializers.ChoiceField(choices=["", "primary", "success", "danger"], required=False)
    icon = serializers.CharField(allow_blank=True, required=False)


class SettingsSerializer(serializers.Serializer):
    group = serializers.CharField()
    packages = PackageSerializer(many=True)
    text = serializers.CharField()
    buttons = ButtonSerializer(many=True)
    effect = serializers.CharField(allow_blank=True)


class SettingsPublicSerializer(SettingsSerializer):
    defText = serializers.CharField()
    defButtons = ButtonSerializer(many=True)


class SettingsUpdateSerializer(serializers.Serializer):
    group = serializers.CharField(required=False)
    packages = PackageSerializer(many=True, required=False)
    text = serializers.CharField(required=False)
    buttons = ButtonSerializer(many=True, required=False)
    effect = serializers.CharField(required=False, allow_blank=True)


class EmojiSerializer(serializers.Serializer):
    id = serializers.CharField()
    emoji = serializers.CharField()
    file = serializers.CharField()


class EmojiListSerializer(serializers.Serializer):
    items = EmojiSerializer(many=True)


class TrackEventSerializer(serializers.Serializer):
    event = serializers.ChoiceField(choices=["visit", "page", "search", "filter", "more", "write", "click", "partner", "leave"])
    target = serializers.CharField(required=False)
    extra = serializers.DictField(required=False)


class TrackSerializer(serializers.Serializer):
    vid = serializers.CharField()
    sid = serializers.CharField()
    src = serializers.ChoiceField(choices=["site", "miniapp"])
    init = serializers.CharField(required=False, allow_blank=True)
    sess = serializers.CharField(required=False, allow_blank=True)
    events = TrackEventSerializer(many=True)
