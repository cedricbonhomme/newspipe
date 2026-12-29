# For a given resources, classes in the module intend to create the following
# routes :
#     GET resource/<id>
#         -> to retrieve one
#     POST resource
#         -> to create one
#     PUT resource/<id>
#         -> to update one
#     DELETE resource/<id>
#         -> to delete one
#
#     GET resources
#         -> to retrieve several
#     POST resources
#         -> to create several
#     PUT resources
#         -> to update several
#     DELETE resources
#         -> to delete several
import logging
from datetime import datetime
from functools import wraps

from flask import Blueprint
from flask import current_app
from flask import g
from flask import request
from flask_login import current_user
from flask_principal import Identity
from flask_principal import identity_loaded
from flask_restx import Api
from flask_restx import Resource
from werkzeug.exceptions import BadRequest
from werkzeug.exceptions import Forbidden
from werkzeug.exceptions import NotFound
from werkzeug.exceptions import Unauthorized

from newspipe.bootstrap import application
from newspipe.bootstrap import csrf
from newspipe.controllers import UserController
from newspipe.web.views.common import admin_permission
from newspipe.web.views.common import api_permission
from newspipe.web.views.common import jsonify

logger = logging.getLogger(__name__)

# The message of a 404 raised by the controllers is not a plain string, which
# the "did you mean" helper of Flask-RESTX does not support.
application.config.setdefault("RESTX_ERROR_404_HELP", False)

# A single Api, mounted on a blueprint, shared by all the resources. The
# interactive (Swagger UI) documentation is served at the root of the API and
# its specification at <API_ROOT>/swagger.json.
api_bp = Blueprint("api", __name__, url_prefix=application.config["API_ROOT"])
api = Api(
    api_bp,
    version="2.0",
    title="Newspipe API",
    description="Manage the articles, feeds and categories of a Newspipe user. "
    "Authenticate with HTTP Basic or with the session cookie of the web interface. "
    "HTTP Basic is refused to users with two-factor authentication enabled.",
    authorizations={"basicAuth": {"type": "basic"}},
    security="basicAuth",
)
# The API is not used through HTML forms: no CSRF token is expected.
csrf.exempt(api_bp)

TRUE_VALUES = {"1", "true", "on", "yes"}


def authenticate_request(user):
    """Authenticate the user for the current request only.

    No session is opened: a password sent to the API must not be exchanged for
    a session cookie, which gives access to the whole web interface.
    """
    current_app.login_manager._update_request_context_with_user(user)
    g.identity = Identity(user.id)
    # grants the roles (admin, api) of the user to the identity
    identity_loaded.send(current_app._get_current_object(), identity=g.identity)
    UserController(user.id).update({"id": user.id}, {"last_seen": datetime.utcnow()})


def authenticate(func):
    @wraps(func)
    def wrapper(*args, **kwargs):
        if request.authorization:
            ucontr = UserController()
            try:
                user = ucontr.get(nickname=request.authorization.username)
            except NotFound:
                raise Forbidden("Couldn't authenticate your user")
            if not ucontr.check_password(user, request.authorization.password):
                raise Forbidden("Couldn't authenticate your user")
            if not user.is_active:
                raise Forbidden("User is deactivated")
            if user.totp_enabled:
                # The password alone must not be enough.
                raise Forbidden(
                    "Two-factor authentication is enabled: use the session "
                    "cookie of the web interface"
                )
            authenticate_request(user)
        if current_user.is_authenticated:
            return func(*args, **kwargs)
        raise Unauthorized()

    return wrapper


class PyAggAbstractResource(Resource):
    method_decorators = [authenticate, jsonify]
    controller_cls = None
    attrs = None

    @property
    def controller(self):
        if admin_permission.can():
            return self.controller_cls()
        return self.controller_cls(current_user.id)

    def _attrs(self, right):
        if self.attrs is not None:
            attrs = self.attrs
        elif admin_permission.can():
            attrs = self.controller_cls._get_attrs_desc("admin")
        elif api_permission.can():
            attrs = self.controller_cls._get_attrs_desc("api", right)
        else:
            attrs = self.controller_cls._get_attrs_desc("base", right)
        assert attrs, "No defined attrs for %s" % self.__class__.__name__
        return attrs

    @staticmethod
    def request_values():
        """Values sent by the client: the query string, else the JSON body."""
        if request.args:
            return request.args.to_dict()
        values = request.get_json(silent=True)
        return dict(values) if isinstance(values, dict) else {}

    def parse_args(self, right, in_values=None, default=True, allow_empty=False):
        """Keep, from the values sent by the client, the attributes the current
        user is allowed to read or write.

        right: str
            "read" or "write"
        in_values: dict
            the values to parse, if None they are taken from the request
        default: bool
            if True, all the attributes are required (400 error otherwise),
            if False, only the attributes present are returned
        allow_empty: bool
            if True and no value was sent, returns an empty dict
        """
        if in_values is None:
            in_values = self.request_values()
        if not isinstance(in_values, dict):
            raise BadRequest()
        if not in_values and allow_empty:
            return {}
        attrs = self._attrs(right)
        if default:
            missing = [name for name in attrs if name not in in_values]
            if missing:
                raise BadRequest("Missing values: %s" % ", ".join(sorted(missing)))
        return {name: in_values[name] for name in attrs if name in in_values}


class PyAggResourceNew(PyAggAbstractResource):
    @api_permission.require(http_exception=403)
    def post(self):
        """Create a single new object"""
        return self.controller.create(**self.parse_args(right="write")), 201


class PyAggResourceExisting(PyAggAbstractResource):
    def get(self, obj_id=None):
        """Retrieve a single object"""
        return self.controller.get(id=obj_id)

    def put(self, obj_id=None):
        """update an object, new attrs should be passed in the payload"""
        args = self.parse_args(right="write", default=False)
        if not args:
            raise BadRequest()
        return self.controller.update({"id": obj_id}, args), 200

    def delete(self, obj_id=None):
        """delete a object"""
        self.controller.delete(obj_id)
        return None, 204


class PyAggResourceMulti(PyAggAbstractResource):
    @api.doc(
        params={
            "limit": "Maximum number of objects to return (default: 10)",
            "offset": "Number of objects to skip (default: 0)",
            "order_by": "Attribute to sort by, prefixed with - for a descending order",
        }
    )
    def get(self):
        """Retrieve several objects. Filters can be set on the different
        attributes of the object, in the query string or in a JSON payload,
        along with limit, offset and order_by.
        """
        values = self.request_values()
        try:
            limit = int(values.pop("limit", 10) or 0)
            offset = int(values.pop("offset", 0) or 0)
        except (TypeError, ValueError):
            raise BadRequest("limit and offset must be integers")
        order_by = values.pop("order_by", None)
        attrs = self._attrs("read")
        args = self.parse_args(right="read", in_values=values, default=False)
        for name, value in args.items():
            # values from a query string are always strings
            if attrs[name].get("type") is bool and isinstance(value, str):
                args[name] = value.lower() in TRUE_VALUES
        query = self.controller.read(**args)
        if order_by:
            descending = str(order_by).startswith("-")
            column = getattr(
                self.controller_cls._db_cls, str(order_by).lstrip("-"), None
            )
            if str(order_by).lstrip("-") not in attrs or not hasattr(column, "desc"):
                raise BadRequest("Can not order by %r" % order_by)
            query = query.order_by(column.desc() if descending else column)
        if offset > 0:
            query = query.offset(offset)
        if limit > 0:
            query = query.limit(limit)
        return [res for res in query]

    @api_permission.require(http_exception=403)
    def post(self):
        """creating several objects. payload should be:
        >>> payload
        [{attr1: val1, attr2: val2}, {attr1: val1, attr2: val2}]
        """
        status, fail_count, results = 200, 0, []

        for attrs in request.json:
            try:
                args = self.parse_args("write", in_values=attrs, default=False)
                obj = self.controller.create(**args)
                results.append(obj)
            except Exception as error:
                fail_count += 1
                results.append(str(error))
        if fail_count == len(results):  # all failed => 500
            status = 500
        elif fail_count:  # some failed => 206
            status = 206
        return results, status

    def put(self):
        """updating several objects. payload should be:
        >>> payload
        [[obj_id1, {attr1: val1, attr2: val2}]
         [obj_id2, {attr1: val1, attr2: val2}]]
        """
        status, results = 200, []

        for obj_id, attrs in request.json:
            try:
                args = self.parse_args("write", in_values=attrs, default=False)
                result = self.controller.update({"id": obj_id}, args)
                if result:
                    results.append("ok")
                else:
                    results.append("nok")
            except Exception as error:
                results.append(str(error))
        if results.count("ok") == 0:  # all failed => 500
            status = 500
        elif results.count("ok") != len(results):  # some failed => 206
            status = 206
        return results, status

    def delete(self):
        """will delete several objects,
        a list of their ids should be in the payload"""
        status, results = 204, []
        for obj_id in request.json:
            try:
                self.controller.delete(obj_id)
                results.append("ok")
            except Exception as error:
                status = 206
                results.append(error)
        # if no operation succeeded, it's not partial anymore, returning err 500
        if status == 206 and results.count("ok") == 0:
            status = 500
        return results, status
