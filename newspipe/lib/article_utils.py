import asyncio
import html
import logging
import time
from collections import Counter
from datetime import datetime
from datetime import timezone
from enum import Enum
from urllib.parse import SplitResult
from urllib.parse import urlsplit
from urllib.parse import urlunsplit

import dateutil.parser
import regex
from bs4 import BeautifulSoup
from bs4 import SoupStrainer
from dateutil.parser._parser import ParserError
from requests.exceptions import MissingSchema

from newspipe.bootstrap import application
from newspipe.lib.sanitizers import sanitize_html_fragment
from newspipe.lib.sanitizers import sanitize_text
from newspipe.lib.utils import newspipe_get

logger = logging.getLogger(__name__)
PROCESSED_DATE_KEYS = {"published", "created", "updated"}
HTML_CONTENT_TYPES = {"text/html", "application/xhtml+xml"}
# Only the final URL and the title of the page of an article are used, and the
# link can lead to a large file (podcast, PDF...): do not download all of it.
MAX_PAGE_SIZE = 1024 * 1024


def _content_richness(content):
    """Sort key for feedparser content elements: HTML first, then longest."""
    return content.get("type") in HTML_CONTENT_TYPES, len(content.get("value") or "")


def extract_id(entry):
    """extract a value from an entry that will identify it among the other of
    that feed"""
    entry_id = "undefined"
    try:
        entry_id = entry.get("entry_id") or entry.get("id") or entry["link"]
    except Exception:
        pass
    return entry_id


async def construct_article(entry, feed, fields=None, fetch=True):
    "Safe method to transform a feedparser entry into an article"
    now = datetime.utcnow()
    article = {}

    def push_in_article(key, value):
        if not fields or key in fields:
            article[key] = value

    push_in_article("feed_id", feed.id)
    push_in_article("user_id", feed.user_id)
    push_in_article("entry_id", extract_id(entry))
    push_in_article("retrieved_date", now)
    if not fields or "date" in fields:
        for date_key in PROCESSED_DATE_KEYS:
            if entry.get(date_key):
                try:
                    article["date"] = dateutil.parser.parse(entry[date_key]).astimezone(
                        timezone.utc
                    )
                except ParserError:
                    logger.exception(f"Error when parsing date: {entry[date_key]}")
                except Exception:
                    pass
                else:
                    break
    push_in_article("content", get_article_content(entry))
    if fields is None or {"link", "title"}.intersection(fields):
        link, title = await get_article_details(entry, fetch)
        push_in_article("link", link)
        push_in_article("title", title)
        if "content" in article:
            # push_in_article('content', clean_urls(article['content'], link))
            push_in_article("content", article["content"])
    push_in_article(
        "tags",
        {
            tag.get("term").strip()
            for tag in entry.get("tags", [])
            if tag and tag.get("term", False)
        },
    )
    return article


def get_article_content(entry):
    """Return the richest body feedparser could extract from ``entry``.

    feedparser folds more than ``<content:encoded>`` into ``entry["content"]``:
    a ``<media:description>`` (the caption of a ``<media:content>`` image) lands
    there too, and feeds that carry both list the caption first. Taking
    ``content[0]`` therefore stores a one-line caption as the whole article, so
    pick the HTML payload instead, and the longest one when several qualify.
    """
    contents = entry.get("content") or []
    summary = entry.get("summary") or ""
    if contents:
        best = max(contents, key=_content_richness)
        value = best.get("value") or ""
        # A non-HTML winner is a caption or a plain-text teaser; the summary may
        # well say more, so keep whichever is longer.
        if best.get("type") in HTML_CONTENT_TYPES or len(value) >= len(summary):
            return sanitize_html_fragment(value)
    return sanitize_html_fragment(summary)


async def get_article_details(entry, fetch=True):
    article_link = entry.get("link")
    article_title = sanitize_text(html.unescape(entry.get("title", "")))
    if (
        fetch
        and application.config["CRAWLER_RESOLVE_ARTICLE_URL"]
        and article_link
        or not article_title
    ):
        try:
            # resolves URL behind proxies (like feedproxy.google.com)
            response = await asyncio.to_thread(
                newspipe_get,
                article_link,
                timeout=5,
                max_size=MAX_PAGE_SIZE,
                truncate=True,
            )
        except MissingSchema:
            split, failed = urlsplit(article_link), False
            for scheme in "https", "http":
                try:
                    new_link = urlunsplit(SplitResult(scheme, *split[1:]))
                    response = await asyncio.to_thread(
                        newspipe_get,
                        new_link,
                        timeout=5,
                        max_size=MAX_PAGE_SIZE,
                        truncate=True,
                    )
                except Exception:
                    failed = True
                    continue
                failed = False
                article_link = new_link
                break
            if failed:
                return article_link, article_title or "No title"
        except Exception as error:
            logger.info(
                "Unable to get the real URL of %s. Won't fix "
                "link or title. Error: %s",
                article_link,
                error,
            )
            return article_link, article_title or "No title"
        article_link = response.url
        if not article_title:
            bs_parsed = BeautifulSoup(
                response.content, "html.parser", parse_only=SoupStrainer("head")
            )
            try:
                article_title = bs_parsed.find_all("title")[0].text
            except IndexError:  # no title
                pass
    return article_link, article_title or "No title"


class FiltersAction(Enum):
    READ = "mark as read"
    LIKED = "mark as favorite"
    SKIP = "skipped"


class FiltersType(Enum):
    REGEX = "regex"
    MATCH = "simple match"
    EXACT_MATCH = "exact match"
    TAG_MATCH = "tag match"
    TAG_CONTAINS = "tag contains"


class FiltersTrigger(Enum):
    MATCH = "match"
    NO_MATCH = "no match"


# The patterns of the regex filters are written by the users and matched against
# titles written by the publishers of the feeds: some combinations take an
# exponential time and would stall the crawler for everybody.
REGEX_TIMEOUT = 0.1  # seconds, for a single match
REGEX_BUDGET = 5  # seconds, for all the matches of a user in this process
REGEX_MAX_LENGTH = 10000  # compiling a pattern is not subject to the timeout
_regex_time: Counter = Counter()  # seconds spent, by user id


def match_regex(pattern, title, user_id=None):
    """Match title against the pattern of a user within the time limits.

    Returns None when the pattern could not be evaluated (invalid, too slow or
    budget of the user exhausted), which is not the same as not matching.
    """
    remaining = REGEX_BUDGET - _regex_time[user_id]
    if remaining <= 0 or len(pattern) > REGEX_MAX_LENGTH:
        return None
    start = time.monotonic()
    try:
        timeout = min(REGEX_TIMEOUT, remaining)
        return regex.match(pattern, title, timeout=timeout) is not None
    except (regex.error, TimeoutError) as error:
        logger.warning(
            "Ignoring the regex filter %r of user %s: %s",
            pattern[:100],
            user_id,
            error or "timeout",
        )
        return None
    finally:
        _regex_time[user_id] += time.monotonic() - start


def process_filters(filters, article, only_actions=None):
    skipped, read, liked = False, None, False
    filters = filters or []
    if only_actions is None:
        only_actions = set(FiltersAction)
    for filter_ in filters:
        matching = False
        try:
            pattern = filter_.get("pattern", "")
            filter_type = FiltersType(filter_.get("type"))
            filter_action = FiltersAction(filter_.get("action"))
            filter_trigger = FiltersTrigger(filter_.get("action on"))
            if filter_type is not FiltersType.REGEX:
                pattern = pattern.lower()
        except ValueError:
            continue
        if filter_action not in only_actions:
            logger.debug("ignoring filter %r" % filter_)
            continue
        if (
            filter_action
            in {FiltersType.REGEX, FiltersType.MATCH, FiltersType.EXACT_MATCH}
            and "title" not in article
        ):
            continue
        if (
            filter_action in {FiltersType.TAG_MATCH, FiltersType.TAG_CONTAINS}
            and "tags" not in article
        ):
            continue
        title = article.get("title", "").lower()
        tags = [tag.lower() for tag in article.get("tags", [])]
        match filter_type:
            case FiltersType.REGEX:
                matching = match_regex(pattern, title, article.get("user_id"))
                if matching is None:
                    continue
            case FiltersType.MATCH:
                matching = pattern in title
            case FiltersType.EXACT_MATCH:
                matching = pattern == title
            case FiltersType.TAG_MATCH:
                matching = pattern in tags
            case FiltersType.TAG_CONTAINS:
                matching = any(pattern in tag for tag in tags)
        take_action = (
            matching
            and filter_trigger is FiltersTrigger.MATCH
            or not matching
            and filter_trigger is FiltersTrigger.NO_MATCH
        )

        if not take_action:
            continue

        if filter_action is FiltersAction.READ:
            read = True
        elif filter_action is FiltersAction.LIKED:
            liked = True
        elif filter_action is FiltersAction.SKIP:
            skipped = True

    if skipped or read or liked:
        logger.info(
            "%r applied on %r",
            filter_action.value,
            article.get("link") or article.get("title"),
        )
    return skipped, read, liked


def get_skip_and_ids(entry, feed):
    entry_ids = construct_article(
        entry, feed, {"entry_id", "feed_id", "user_id"}, fetch=False
    )
    skipped, _, _ = process_filters(
        feed.filters,
        construct_article(entry, feed, {"title", "tags"}, fetch=False),
        {FiltersAction.SKIP},
    )
    return skipped, entry_ids
