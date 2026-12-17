from collections import Counter

from flask import Blueprint
from flask import jsonify
from flask import request
from flask_login import current_user
from flask_login import login_required

from newspipe.controllers import ArticleController
from newspipe.controllers import CategoryController
from newspipe.controllers import FeedController

stats_bp = Blueprint("stats", __name__, url_prefix="/stats")


@stats_bp.route("/history.json", methods=["GET"])
@stats_bp.route("/history.json/<int:year>", methods=["GET"])
@stats_bp.route("/history.json/<int:year>/<int:month>", methods=["GET"])
@login_required
def history(year=None, month=None):
    if request.args.get("by") == "category" and month is None:
        article_ctrl = ArticleController(current_user.id)
        rows = article_ctrl.get_history_by_category(year)
        # Categories are ranked (and coloured) by their all-time volume, so a
        # category keeps its colour when drilling down into a year.
        if year is None:
            all_time = Counter()
            for _, category_id, count in rows:
                all_time[category_id] += count
        else:
            all_time = Counter(article_ctrl.count_by_category())
        categories = CategoryController(current_user.id).read()
        return jsonify(
            {
                "categories": [
                    {"id": cat.id, "name": cat.name, "total": all_time.get(cat.id, 0)}
                    for cat in categories
                ],
                "counts": [
                    {"bucket": bucket, "category_id": category_id, "count": count}
                    for bucket, category_id, count in rows
                ],
            }
        )
    cntr, _ = ArticleController(current_user.id).get_history(year, month)
    return jsonify(cntr)


@stats_bp.route("/subscriptions.json", methods=["GET"])
@stats_bp.route("/subscriptions.json/<int:year>", methods=["GET"])
@login_required
def subscriptions(year=None):
    """
    Returns the number of feeds subscribed per year (or per month of the given
    year), and how many were subscribed before that year.
    """
    counts, before = FeedController(current_user.id).get_subscription_history(year)
    return jsonify({"counts": counts, "before": before})


@stats_bp.route("/categories.json", methods=["GET"])
@login_required
def categories(year=None, month=None):
    """
    Returns a JSON structure with the list of categories.
    """
    categories = CategoryController(current_user.id).read()
    return jsonify(
        [
            {"id": cat.id, "name": cat.name, "count": len(cat.feeds)}
            for cat in categories
        ]
    )
