#! /usr/bin/env python
import calendar
import locale
import logging
import os
import secrets

from flask import Flask
from flask import g
from flask import request
from flask_babel import Babel
from flask_babel import format_datetime
from flask_migrate import Migrate
from flask_sqlalchemy import SQLAlchemy
from flask_talisman import Talisman
from flask_wtf.csrf import CSRFProtect


def set_logging(
    log_path=None,
    log_level=logging.INFO,
    modules=(),
    log_format="%(asctime)s %(levelname)s %(message)s",
    debug=False,
):
    if not modules:
        modules = (
            "root",
            "bootstrap",
            "runserver",
            "newspipe.crawler.default_crawler",
            "manager",
            "plugins",
        )
    handlers = []
    if log_path:
        if not os.path.exists(os.path.dirname(log_path)):
            os.makedirs(os.path.dirname(log_path))
        if not os.path.exists(log_path):
            open(log_path, "w").close()
        handlers.append(logging.FileHandler(log_path))
    # In debug mode (or when no log file is configured) also log to the
    # console so the development server output (werkzeug banner, request logs,
    # "Detected change ... reloading", ...) stays visible in the terminal.
    # Without this, attaching a FileHandler to the root logger silently
    # redirects werkzeug's output to the log file and makes it look like the
    # reloader is not working.
    if debug or not handlers:
        handlers.append(logging.StreamHandler())
    formater = logging.Formatter(log_format)
    for handler in handlers:
        handler.setFormatter(formater)
        handler.setLevel(log_level)
    for logger_name in modules:
        logger = logging.getLogger(logger_name)
        for handler in handlers:
            logger.addHandler(handler)
        logger.setLevel(log_level)


# Keys published in the example configuration files of previous versions: anyone
# can sign a session cookie with them.
PUBLIC_SECRET_KEYS = {
    "LCx3BchmHRxFzkEv4BqQJyeXRLXenf",
    "a secret only you know",
}


def load_secret_key(path):
    """Return the secret key stored in path, generated on the first call."""
    if not os.path.exists(path):
        # Several workers can start at the same time: write the key aside, then
        # link it so that only one wins and nobody reads a partial file.
        tmp_path = f"{path}.{secrets.token_hex(8)}"
        fd = os.open(tmp_path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        try:
            with os.fdopen(fd, "w") as key_file:
                key_file.write(secrets.token_urlsafe(48))
            os.link(tmp_path, path)
        except FileExistsError:
            pass
        finally:
            os.unlink(tmp_path)
    with open(path) as key_file:
        key = key_file.read().strip()
    if not key:
        raise RuntimeError(f"The secret key file {path} is empty.")
    return key


def ensure_secret_key(app):
    """Never run with a missing or publicly known SECRET_KEY: use a key
    generated for this instance instead."""
    secret_key = app.config.get("SECRET_KEY")
    if secret_key and secret_key not in PUBLIC_SECRET_KEYS:
        return
    path = os.path.join(app.instance_path, "secret_key")
    if secret_key:
        logging.getLogger("bootstrap").warning(
            "SECRET_KEY is a publicly known example value: ignoring it and "
            "using the key stored in %s. Remove it from the configuration.",
            path,
        )
    try:
        app.config["SECRET_KEY"] = load_secret_key(path)
    except OSError as error:
        raise RuntimeError(
            f"Unable to store a generated secret key ({error}). Set SECRET_KEY "
            "to a random value in the configuration file."
        ) from error


class ReverseProxied:
    def __init__(self, app, script_name):
        self.app = app
        self.script_name = script_name

    def __call__(self, environ, start_response):
        environ["SCRIPT_NAME"] = self.script_name
        return self.app(environ, start_response)


# Create Flask application
application = Flask(__name__, instance_relative_config=True)
configuration = os.environ.get("NEWSPIPE_CONFIG", False)
if configuration == "testing":
    application.debug = logging.DEBUG
    application.config["SQLALCHEMY_DATABASE_URI"] = "sqlite:///:memory:"
    application.config["TESTING"] = True
elif configuration:
    # if the configuration file is specified via an environment variable
    application.config.from_pyfile(configuration, silent=False)
else:
    try:
        application.config.from_pyfile("development.py", silent=False)
    except Exception:
        application.config.from_pyfile("sqlite.py", silent=False)

set_logging(
    application.config["LOG_PATH"], debug=application.config.get("DEBUG", False)
)

ensure_secret_key(application)

_prefix = ""
if "PREFIX" in application.config:
    application.wsgi_app = ReverseProxied(
        application.wsgi_app, script_name=application.config["PREFIX"]
    )
    _prefix = application.config["PREFIX"]


# Database and migration
db = SQLAlchemy(application)
migrate = Migrate(application, db)

# CSP and headers configurations
talisman = Talisman(
    application, content_security_policy=application.config["CONTENT_SECURITY_POLICY"]
)

# Enable CSRF protection globally
csrf = CSRFProtect(application)

# i18n and l10n support
babel = Babel(application)


def get_locale():
    # if a user is logged in, use the locale from the user settings
    # user = getattr(g, 'user', None)
    # if user is not None:
    #     return user.locale
    # otherwise try to guess the language from the user accept
    # header the browser transmits.  We support de/fr/en in this
    # example.  The best match wins.
    return request.accept_languages.best_match(application.config["LANGUAGES"].keys())


def get_timezone():
    user = getattr(g, "user", None)
    if user is not None:
        return user.timezone


babel = Babel(application, locale_selector=get_locale, timezone_selector=get_timezone)


# Jinja filters
def month_name(month_number):
    return calendar.month_name[month_number]


def datetimeformat(value, format="%Y-%m-%dT%H:%M"):
    return value.strftime(format)


locale.setlocale(locale.LC_ALL, "")


def numberformat(value):
    return f"{value:n}"


application.jinja_env.filters["month_name"] = month_name
application.jinja_env.filters["datetime"] = format_datetime
application.jinja_env.filters["datetimeformat"] = datetimeformat
application.jinja_env.filters["numberformat"] = numberformat
# inject application in Jinja env
application.jinja_env.globals["application"] = application


@application.context_processor
def utility_processor():
    def prefix():
        return _prefix.rstrip("/")

    def public_url(path=None):
        """Absolute URL of path (default: the current page) on the public
        address of the instance, without query string."""
        return application.config["PLATFORM_URL"].rstrip("/") + (
            request.path if path is None else path
        )

    return dict(prefix=prefix, public_url=public_url)
