import base64

import requests

from .abstract import AbstractController
from newspipe.lib.utils import max_icon_size
from newspipe.lib.utils import newspipe_get
from newspipe.models import Icon


class IconController(AbstractController):
    _db_cls = Icon
    _user_id_key = None

    def _build_from_url(self, attrs):
        if "url" in attrs and "content" not in attrs:
            try:
                resp = newspipe_get(attrs["url"], timeout=5, max_size=max_icon_size())
                attrs.update(
                    {
                        "url": resp.url,
                        "mimetype": resp.headers.get("content-type", None),
                        "content": base64.b64encode(resp.content).decode("utf8"),
                    }
                )
            except requests.exceptions.RequestException:
                pass
        return attrs

    def create(self, **attrs):
        return super().create(**self._build_from_url(attrs))

    def update(self, filters, attrs):
        return super().update(filters, self._build_from_url(attrs))
