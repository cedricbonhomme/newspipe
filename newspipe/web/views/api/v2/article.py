from datetime import datetime

import dateutil.parser
from flask import request
from flask_restx import fields
from flask_restx import Resource
from werkzeug.exceptions import BadRequest

from newspipe.controllers import ArticleController
from newspipe.web.views.api.v2.common import api
from newspipe.web.views.api.v2.common import authenticate
from newspipe.web.views.api.v2.common import PyAggAbstractResource
from newspipe.web.views.api.v2.common import PyAggResourceExisting
from newspipe.web.views.api.v2.common import PyAggResourceMulti
from newspipe.web.views.api.v2.common import PyAggResourceNew
from newspipe.web.views.common import api_permission
from newspipe.web.views.home import articles_page
from newspipe.web.views.home import MAX_PER_PAGE
from newspipe.web.views.home import PER_PAGE

ns = api.namespace("articles", path="/", description="Articles")

home_article_model = ns.model(
    "HomeArticle",
    {
        "id": fields.Integer,
        "feed_id": fields.Integer,
        "readed": fields.Boolean,
        "like": fields.Boolean,
        "read_later": fields.Boolean(
            description="Set aside to be read later (and not yet due)"
        ),
        "title": fields.String,
        "bold": fields.Boolean(
            description="Unread article in a list mixing read and unread ones"
        ),
        "date_iso": fields.String(description="Publication date (ISO 8601, UTC)"),
        "date_title": fields.String(description="Localized publication date"),
        "feed_title": fields.String,
        "icon_url": fields.String(description="URL of the icon of the feed"),
        "redirect_url": fields.String(
            description="URL redirecting to the original article"
        ),
        "article_url": fields.String(description="URL of the article in Newspipe"),
    },
)
home_articles_model = ns.model(
    "HomeArticles",
    {
        "articles": fields.List(fields.Nested(home_article_model)),
        "show_feed": fields.Boolean(
            description="False when the list is restricted to a single feed"
        ),
        "has_more": fields.Boolean(description="True when a next page exists"),
    },
)


class ArticleNewAPI(PyAggResourceNew):
    controller_cls = ArticleController


class ArticleAPI(PyAggResourceExisting):
    controller_cls = ArticleController


class ArticlesAPI(PyAggResourceMulti):
    controller_cls = ArticleController


class ArticlesChallenge(PyAggAbstractResource):
    controller_cls = ArticleController
    attrs = {"ids": {"type": list, "default": []}}

    @api_permission.require(http_exception=403)
    def get(self):
        parsed_args = self.parse_args(right="read")
        # collecting all attrs for casting purpose
        attrs = self.controller_cls._get_attrs_desc("admin")
        for id_dict in parsed_args["ids"]:
            keys_to_ignore = []
            for key in id_dict:
                if key not in attrs:
                    keys_to_ignore.append(key)
                if issubclass(attrs[key]["type"], datetime):
                    id_dict[key] = dateutil.parser.parse(id_dict[key])
            for key in keys_to_ignore:
                del id_dict[key]

        result = list(self.controller.challenge(parsed_args["ids"]))
        return result or None, 200 if result else 204


class HomeArticlesAPI(Resource):
    method_decorators = [authenticate]

    @ns.doc(
        params={
            "filter_": {
                "description": "Read status of the articles",
                "enum": ["unread", "read", "all"],
                "default": "unread",
            },
            "feed": {"description": "Id of a feed (0: all feeds)", "type": "integer"},
            "category": {
                "description": "Id of a category (0: all categories)",
                "type": "integer",
            },
            "liked": {"description": "1 to only list liked articles", "enum": [0, 1]},
            "read_later": {
                "description": "1 to list the articles set aside to read later",
                "enum": [0, 1],
            },
            "query": "Text to search",
            "search_title": {
                "description": "Search in the titles",
                "enum": ["on", "off"],
            },
            "search_content": {
                "description": "Search in the contents",
                "enum": ["on", "off"],
            },
            "offset": {
                "description": "Number of articles to skip",
                "type": "integer",
                "default": 0,
            },
            "limit": {
                "description": "Number of articles to return (max: %d)" % MAX_PER_PAGE,
                "type": "integer",
                "default": PER_PAGE,
            },
        }
    )
    @ns.marshal_with(home_articles_model)
    def get(self):
        """A page of the list of articles of the home page, most recent first,
        without their content."""
        try:
            return articles_page(request.args)
        except (TypeError, ValueError):
            raise BadRequest(
                "feed, category, liked, read_later, offset and limit "
                "must be integers"
            )


ns.add_resource(ArticleNewAPI, "/article", endpoint="article_new")
ns.add_resource(ArticleAPI, "/article/<int:obj_id>", endpoint="article")
ns.add_resource(ArticlesAPI, "/articles", endpoint="articles")
ns.add_resource(ArticlesChallenge, "/articles/challenge", endpoint="articles_challenge")
ns.add_resource(HomeArticlesAPI, "/articles/home", endpoint="articles_home")
