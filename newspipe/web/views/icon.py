import base64

from flask import Blueprint
from flask import request
from flask import Response

from newspipe.bootstrap import talisman
from newspipe.controllers import IconController
from newspipe.web.lib.view_utils import etag_match

icon_bp = Blueprint("icon", __name__, url_prefix="/icon")

# Icons are downloaded from third-party sites. An SVG image is an active
# document when it is opened directly: run it in a sandbox (opaque origin,
# no script) instead of the origin of the application.
ICON_CONTENT_SECURITY_POLICY = {
    "default-src": "'none'",
    "img-src": "data:",
    "style-src": "'unsafe-inline'",
    "sandbox": "",
}


def safe_mimetype(mimetype):
    """Content type to serve an icon with: the one sent by the remote server
    if it is an image, a type browsers never render as a document otherwise."""
    mimetype = (mimetype or "").split(";")[0].strip().lower()
    if mimetype.startswith("image/"):
        return mimetype
    return "application/octet-stream"


@icon_bp.route("/", methods=["GET"])
@talisman(content_security_policy=ICON_CONTENT_SECURITY_POLICY)
@etag_match
def icon():
    try:
        icon = IconController().get(url=request.args["url"])
        headers = {
            "Cache-Control": "max-age=86400",
            "Content-Type": safe_mimetype(icon.mimetype),
        }
        return Response(base64.b64decode(icon.content), headers=headers)
    except Exception:
        headers = {"Cache-Control": "max-age=86400", "Content-Type": "image/gif"}
        return Response(
            base64.b64decode(
                "R0lGODlhAQABAIAAAP///wAAACH5BAEAAAAALAAAAAABAAEAAAICRAEAOw=="
            ),
            headers=headers,
        )
