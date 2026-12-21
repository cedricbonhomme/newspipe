import logging
from datetime import datetime

import pytz
from babel.dates import format_datetime
from babel.dates import format_timedelta
from flask import current_app
from flask import render_template
from flask import request
from flask import url_for
from flask_babel import get_locale
from flask_login import current_user
from flask_login import login_required
from sqlalchemy.orm import defer

from newspipe.controllers import ArticleController
from newspipe.controllers import CategoryController
from newspipe.controllers import FeedController
from newspipe.models import Article
from newspipe.web.lib.view_utils import etag_match
from newspipe.web.views.common import jsonify

localize = pytz.utc.localize
logger = logging.getLogger(__name__)

# Number of articles loaded per page (initial render and infinite scroll).
PER_PAGE = 50
# Largest page the API accepts to return.
MAX_PER_PAGE = 200


@current_app.route("/")
def home():
    """Displays the home page of the connected user.

    Anonymous visitors get a public landing page when the instance is open to
    search engines, and are sent to the login page otherwise.
    """
    if not current_user.is_authenticated:
        if current_app.config.get("SEARCH_ENGINE_INDEXING"):
            return render_template(
                "landing.html",
                self_registration=current_app.config["SELF_REGISTRATION"],
            )
        return current_app.login_manager.unauthorized()
    category_contr = CategoryController(current_user.id)
    art_contr = ArticleController(current_user.id)
    categories = {cat.id: cat for cat in category_contr.read().all()}

    # Articles set aside as "read later" are excluded from the unread badges
    # so they stay consistent with the default Unread view.
    not_rl = art_contr.not_read_later_filter()
    unread = art_contr.count_by_feed(readed=False, **not_rl)
    nb_unread = art_contr.read_light(readed=False, **not_rl).count()

    unread_by_cat = art_contr.count_by_category(readed=False, **not_rl)

    feeds = {
        feed.id: feed
        for feed in sorted(
            current_user.feeds, key=lambda x: x.title.lower(), reverse=False
        )
    }

    # For each category, list only feeds with unread articles, sorted by
    # number of unread articles (descending).
    feeds_by_cat = {
        catid: sorted(
            (feed for feed in category.feeds if feed.id in unread),
            key=lambda feed: unread[feed.id],
            reverse=True,
        )
        for catid, category in categories.items()
    }

    filters, filter_, feed_id, category_id, liked, read_later = _articles_filters(
        request.args
    )
    query = request.args.get("query", "")
    search_title = request.args.get("search_title", "off")
    search_content = request.args.get("search_content", "off")

    # Only load the first page; the rest is fetched on demand through the API.
    articles = (
        art_contr.read_ordered(**filters)
        .options(defer(Article.content))
        .limit(PER_PAGE)
        .all()
    )

    in_error = {
        feed.id: feed.error_count
        for feed in FeedController(current_user.id).read(error_count__gt=0).all()
    }

    def gen_url(
        filter_=filter_,
        feed=feed_id,
        category=category_id,
        liked=liked,
        read_later=read_later,
        query=query,
        search_title=search_title,
        search_content=search_content,
    ):
        return (
            "?filter_=%s&feed=%d&category=%d&liked=%s&read_later=%s"
            "&query=%s&search_title=%s&search_content=%s"
            % (
                filter_,
                feed,
                category,
                1 if liked else 0,
                1 if read_later else 0,
                query,
                search_title,
                search_content,
            )
        )

    return render_template(
        "home.html",
        nb_unread=nb_unread,
        gen_url=gen_url,
        feed_id=feed_id,
        category_id=category_id,
        filter_=filter_,
        per_page=PER_PAGE,
        feeds=feeds,
        categories=categories,
        feeds_by_cat=feeds_by_cat,
        unread_by_cat=unread_by_cat,
        liked=liked,
        read_later=read_later,
        unread=dict(unread),
        articles=articles,
        in_error=in_error,
    )


def _articles_filters(args):
    """Build the article query filters from request args, shared by the home
    page and the infinite-scroll endpoint."""
    filters = _get_filters(args)
    filter_ = args.get("filter_", "unread")
    feed_id = int(args.get("feed", 0))
    category_id = int(args.get("category", 0))
    liked = int(args.get("liked", 0)) == 1
    read_later = int(args.get("read_later", 0)) == 1

    if read_later:
        # An article leaves the "read later" view once read (issue #29).
        filters["readed"] = False
        filters["read_later_until__gt"] = datetime.utcnow()
    elif filter_ in ("read", "unread"):
        filters["readed"] = filter_ == "read"
        if filter_ == "unread":
            filters.update(ArticleController.not_read_later_filter())
    if feed_id:
        filters["feed_id"] = feed_id
    if category_id:
        filters["category_id"] = category_id
    if liked:
        filters["like"] = True

    return filters, filter_, feed_id, category_id, liked, read_later


def articles_page(args):
    """Return a page of the article list of the home page as a dict. Takes the
    same arguments as the home page, plus "offset" and "limit". Exposed by the
    API (/articles/home), and used to update the list without reloading the
    page and for infinite scrolling."""
    art_contr = ArticleController(current_user.id)
    filters, filter_, feed_id, _, _, _ = _articles_filters(args)
    offset = max(0, int(args.get("offset", 0)))
    limit = min(max(1, int(args.get("limit", PER_PAGE))), MAX_PER_PAGE)

    articles = (
        art_contr.read_ordered(**filters)
        .options(defer(Article.content))
        .offset(offset)
        .limit(limit)
        .all()
    )

    locale = get_locale()
    feeds = {feed.id: feed for feed in current_user.feeds}

    items = []
    for art in articles:
        feed = feeds.get(art.feed_id)
        items.append(
            {
                "id": art.id,
                "feed_id": art.feed_id,
                "readed": art.readed,
                "like": art.like,
                "read_later": art.read_later,
                "title": art.title,
                "bold": filter_ == "all" and not art.readed,
                "date_iso": art.date.isoformat(),
                "date_title": format_datetime(localize(art.date), locale=locale),
                "feed_title": feed.title if feed else "",
                "icon_url": url_for("icon.icon", url=feed.icon_url if feed else ""),
                "redirect_url": url_for(
                    "article.redirect_to_article", article_id=art.id
                ),
                "article_url": url_for("article.article", article_id=art.id),
            }
        )

    return {
        "articles": items,
        "show_feed": feed_id == 0,
        "has_more": len(articles) == limit,
    }


def _get_filters(in_dict):
    filters = {}
    query = in_dict.get("query")
    if query:
        search_title = in_dict.get("search_title") == "on"
        search_content = in_dict.get("search_content") == "on"
        if search_title:
            filters["title__ilike"] = "%%%s%%" % query
        if search_content:
            filters["content__ilike"] = "%%%s%%" % query
        if len(filters) == 0:
            filters["title__ilike"] = "%%%s%%" % query
        if len(filters) > 1:
            filters = {"__or__": filters}
    if in_dict.get("filter") == "unread":
        filters["readed"] = False
    elif in_dict.get("filter") == "liked":
        filters["like"] = True
    filter_type = in_dict.get("filter_type")
    if filter_type in {"feed_id", "category_id"} and in_dict.get("filter_id"):
        filters[filter_type] = int(in_dict["filter_id"]) or None
    return filters


@jsonify
def _articles_to_json(articles, fd_hash=None):
    now, locale = datetime.now(), get_locale()
    fd_hash = {
        feed.id: {
            "title": feed.title,
            "icon_url": (
                url_for("icon.icon", url=feed.icon_url) if feed.icon_url else None
            ),
        }
        for feed in FeedController(current_user.id).read()
    }

    return {
        "articles": [
            {
                "title": art.title,
                "liked": art.like,
                "read": art.readed,
                "article_id": art.id,
                "selected": False,
                "feed_id": art.feed_id,
                "category_id": art.category_id or 0,
                "feed_title": fd_hash[art.feed_id]["title"] if fd_hash else None,
                "icon_url": fd_hash[art.feed_id]["icon_url"] if fd_hash else None,
                "date": format_datetime(localize(art.date), locale=locale),
                "rel_date": format_timedelta(
                    art.date - now, threshold=1.1, add_direction=True, locale=locale
                ),
            }
            for art in articles.limit(1000)
        ]
    }


@current_app.route("/getart/<int:article_id>")
@current_app.route("/getart/<int:article_id>/<parse>")
@login_required
@etag_match
@jsonify
def get_article(article_id, parse=False):
    locale = get_locale()
    contr = ArticleController(current_user.id)
    article = contr.get(id=article_id)
    if not article.readed:
        article["readed"] = True
        contr.update({"id": article_id}, {"readed": True})
    article["category_id"] = article.category_id or 0
    feed = FeedController(current_user.id).get(id=article.feed_id)
    article["icon_url"] = (
        url_for("icon.icon", url=feed.icon_url) if feed.icon_url else None
    )
    article["date"] = format_datetime(localize(article.date), locale=locale)
    return article


@current_app.route("/mark_all_as_read", methods=["PUT"])
@login_required
def mark_all_as_read():
    filters = _get_filters(request.json)
    acontr = ArticleController(current_user.id)
    if filters.get("readed") is False:
        # Don't silently mark articles set aside as "read later" as read.
        filters.update(acontr.not_read_later_filter())
    processed_articles = _articles_to_json(acontr.read_light(**filters))
    acontr.update(filters, {"readed": True})
    return processed_articles
