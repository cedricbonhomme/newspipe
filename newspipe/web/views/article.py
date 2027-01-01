from datetime import datetime
from datetime import timedelta

from flask import Blueprint
from flask import flash
from flask import jsonify
from flask import redirect
from flask import render_template
from flask import request
from flask import Response
from flask import stream_with_context
from flask import url_for
from flask_babel import gettext
from flask_login import current_user
from flask_login import login_required
from flask_paginate import Pagination

from newspipe.bootstrap import db
from newspipe.controllers import ArticleController
from newspipe.controllers import ArticleNoteController
from newspipe.controllers import UserController
from newspipe.lib.data import export_json
from newspipe.lib.utils import clear_string
from newspipe.lib.utils import safe_redirect_url
from newspipe.models.note import MAX_NOTE_LENGTH
from newspipe.web.decorators import login_required_if
from newspipe.web.lib.view_utils import etag_match
from newspipe.web.lib.view_utils import paginate_args

articles_bp = Blueprint("articles", __name__, url_prefix="/articles")
article_bp = Blueprint("article", __name__, url_prefix="/article")

READ_LATER_ALLOWED_DAYS = (1, 10, 30)
HISTORY_PER_PAGE = 50


@article_bp.route("/redirect/<int:article_id>", methods=["GET"])
@login_required
def redirect_to_article(article_id):
    contr = ArticleController(current_user.id)
    article = contr.get(id=article_id)
    if not article.readed:
        contr.update({"id": article.id}, {"readed": True})
    return redirect(article.link)


@article_bp.route("/<int:article_id>", methods=["GET"])
@login_required
@etag_match
def article(article_id=None):
    """
    Presents an article.
    """
    art_contr = ArticleController(current_user.id)
    article = art_contr.get(id=article_id)
    if not article.readed:
        art_contr.update({"id": article.id}, {"readed": True})
    return render_template(
        "article.html", head_titles=[clear_string(article.title)], article=article
    )


@article_bp.route("/public/<int:article_id>", methods=["GET"])
@login_required_if("PROTECT_USER_PAGES")
@etag_match
def article_pub(article_id=None):
    """
    Presents an article of a public feed if the profile of the owner is also
    public.
    """
    article = ArticleController().get(id=article_id)
    if article.source.private or not article.source.user.is_public_profile:
        return render_template("errors/404.html"), 404
    return render_template(
        "article_pub.html", head_titles=[clear_string(article.title)], article=article
    )


def _note_to_dict(note):
    return {
        "id": note.id,
        "content": note.content,
        "created_date": note.created_date.isoformat() if note.created_date else None,
    }


@article_bp.route("/<int:article_id>/notes", methods=["GET"])
@login_required
def notes(article_id):
    """Return the notes of an article as JSON, used by the reading pane."""
    # Ensures the article exists and belongs to the current user (404/403).
    ArticleController(current_user.id).get(id=article_id)
    note_contr = ArticleNoteController(current_user.id)
    article_notes = note_contr.read_ordered(article_id=article_id).all()
    return jsonify(notes=[_note_to_dict(note) for note in article_notes])


@article_bp.route("/<int:article_id>/notes", methods=["POST"])
@login_required
def add_note(article_id):
    """Create a note on an article."""
    ArticleController(current_user.id).get(id=article_id)
    content = (request.form.get("content") or "").strip()
    if not content:
        return jsonify(error=gettext("A note cannot be empty.")), 400
    if len(content) > MAX_NOTE_LENGTH:
        return (
            jsonify(
                error=gettext(
                    "A note cannot exceed %(max)d characters.", max=MAX_NOTE_LENGTH
                )
            ),
            400,
        )
    note = ArticleNoteController(current_user.id).create(
        content=content, article_id=article_id
    )
    return jsonify(note=_note_to_dict(note)), 201


@article_bp.route("/note/<int:note_id>/delete", methods=["POST"])
@login_required
def delete_note(note_id):
    """Delete a note."""
    ArticleNoteController(current_user.id).delete(note_id)
    return jsonify(success=True)


@article_bp.route("/read_later/<int:article_id>", methods=["POST"])
@login_required
def read_later(article_id):
    """Set aside an article to read later for the given number of days
    (0 clears it)."""
    art_contr = ArticleController(current_user.id)
    art_contr.get(id=article_id)
    try:
        days = int(request.form.get("days", 0))
    except (TypeError, ValueError):
        return jsonify(error=gettext("Invalid duration.")), 400
    if days != 0 and days not in READ_LATER_ALLOWED_DAYS:
        return jsonify(error=gettext("Invalid duration.")), 400
    until = datetime.utcnow() + timedelta(days=days) if days else None
    art_contr.update({"id": article_id}, {"read_later_until": until})
    return jsonify(read_later_until=until.isoformat() if until else None)


@article_bp.route("/delete/<int:article_id>", methods=["POST"])
@login_required
def delete(article_id=None):
    """
    Delete an article from the database.
    """
    article = ArticleController(current_user.id).delete(article_id)
    flash(
        gettext("Article %(article_title)s deleted", article_title=article.title),
        "success",
    )
    return redirect(url_for("home"))


@articles_bp.route("/history", methods=["GET"])
@articles_bp.route("/history/<int:year>", methods=["GET"])
@articles_bp.route("/history/<int:year>/<int:month>", methods=["GET"])
@login_required
def history(year=None, month=None):
    if month is None:
        # The year and all-years views only draw the chart, which pulls its
        # data from /stats/history.json.
        return render_template(
            "history.html",
            articles_counter={},
            articles=[],
            year=year,
            month=month,
            pagination=None,
        )

    cntr, articles = ArticleController(current_user.id).get_history(year, month)
    page, per_page, offset = paginate_args(
        per_page_parameter="per_page", per_page=HISTORY_PER_PAGE
    )
    pagination = Pagination(
        page=page,
        # The aggregate already counted the month, so no extra COUNT query.
        total=cntr.get(month, 0),
        css_framework="bootstrap5",
        search=False,
        record_name="articles",
        per_page=per_page,
    )
    return render_template(
        "history.html",
        articles_counter=cntr,
        articles=articles.offset(offset).limit(per_page).all(),
        year=year,
        month=month,
        pagination=pagination,
    )


@article_bp.route("/mark_as/<string:new_value>", methods=["POST"])
@article_bp.route("/mark_as/<string:new_value>/feed/<int:feed_id>", methods=["POST"])
@login_required
def mark_as(new_value="read", feed_id=None, article_id=None):
    """
    Mark a single article or all articles of a feed as read/unread.

    Redirects to the home page, or returns the number of unread articles left
    to the clients asking for JSON (in-place update of the home page).
    """
    readed = new_value == "read"
    art_contr = ArticleController(current_user.id)
    filters = {"readed": not readed}
    if readed and article_id is None:
        # Bulk mark-as-read must not touch articles set aside as "read later".
        filters.update(art_contr.not_read_later_filter())
    if feed_id is not None:
        filters["feed_id"] = feed_id
        message = "Feed marked as %s."
    elif article_id is not None:
        filters["id"] = article_id
        message = "Article marked as %s."
    else:
        message = "All article marked as %s."
    art_contr.update(filters, {"readed": readed})
    if request.accept_mimetypes.best == "application/json":
        # Same count as the badge of the home page.
        total_unread = art_contr.read(
            readed=False, **art_contr.not_read_later_filter()
        ).count()
        return jsonify(total_unread=total_unread)
    flash(gettext(message % new_value), "info")

    # if readed:
    #     return redirect(safe_redirect_url())
    return redirect(url_for("home"))


@articles_bp.route("/expire_articles", methods=["POST"])
@login_required
def expire():
    """
    Delete articles older than the given number of weeks.
    """
    current_time = datetime.utcnow()
    weeks_ago = current_time - timedelta(int(request.form.get("weeks", 10)))
    art_contr = ArticleController(current_user.id)

    query = art_contr.read(
        __or__={"date__lt": weeks_ago, "retrieved_date__lt": weeks_ago}
    )
    count = query.count()
    query.delete()
    db.session.commit()
    flash(gettext("%(count)d articles deleted", count=count), "info")
    return redirect(safe_redirect_url())


@articles_bp.route("/export", methods=["GET"])
@login_required
def export():
    """
    Export articles to JSON.
    """
    user = UserController(current_user.id).get(id=current_user.id)
    try:
        chunks = export_json(user)
    except Exception:
        flash(gettext("Error when exporting articles."), "danger")
        return redirect(safe_redirect_url())
    return Response(
        stream_with_context(chunks),
        mimetype="application/json",
        headers={"Content-Disposition": "attachment; filename=account.json"},
    )
