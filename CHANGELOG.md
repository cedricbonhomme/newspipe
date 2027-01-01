Newspipe Changelog
==================

## Unreleased

### Improvements

- [home] Marking a feed as read from the home page no longer reloads the whole page: only the unread counters and the list of articles are updated.
- [home] A feed whose unread counter reaches 0 is now moved to "Nothing to read" right away, without waiting for the page to be reloaded.

### Security

- Hardened the SSRF guard. Reported by Peter Wilfahrt ([@p-w](https://github.com/p-w)).
  - The crawler now checks the IP addresses it actually connects to when fetching the feeds, which closes a DNS-rebinding window. Contrary to what was announced in 12.2.2, only the other downloads (feed creation, icons and pages of the articles) were protected.
  - The shared address space `100.64.0.0/10` (carrier-grade NAT, Tailscale, metadata service of some cloud providers) is now blocked, as well as the deprecated IPv6 site-local range `fec0::/10`. If you follow feeds hosted on such addresses, they can no longer be retrieved.


## 12.5.1 (2026-12-29)

This release only contains security fixes. Upgrading is recommended, in particular if you use one of the example configuration files: see the first item.

This version has a new dependency (`regex`): run `poetry install` when upgrading.

### Security

- The `SECRET_KEY` of the example configuration files is public, and could be used to forge the session of any user on the instances which kept it. If the key is missing or is a published one, a random key is now generated at the first start and stored in `instance/secret_key`, and the users of these instances have to sign in again. [ae7f407b]
- Two-factor authentication could be bypassed through the API. HTTP Basic authentication is now refused to the users who enabled two-factor authentication, and no longer opens a session: API clients have to send the credentials with every request. [3ee31a27]
- Stored XSS through the icons of the feeds: an SVG icon could run scripts when its address was opened directly. [5fd78039]
- The categories, and their feeds not marked as private, were accessible even when the profile of their owner is not public. [9deeb1c1]
- Any user could add tags to the bookmarks of other users. [581e2dbc]
- The login page could redirect to another site after the login. [9e25db8a]
- A regular expression used as a filter could block the crawler. The time spent by the filters is now limited. [c996e438]
- The size and the duration of the downloads (sites, icons and pages of the articles) are now limited. The maximum size of an icon can be changed with the new `CRAWLER_MAX_ICON_SIZE` setting (1 MiB by default). [84827148] [58365532]


## 12.5.0 (2026-12-21)

### New

- [home] Selecting a feed, a category or a filter tab (All, Read, Unread, Liked, Read later) now only reloads the list of articles instead of the whole page. The URL is kept in sync, so views can still be bookmarked and the back and forward buttons of the browser work. A regular page load is used as a fallback.
- [api] New endpoint `GET /api/v2.0/articles/home`: a page of the list of articles of the home page, with the same parameters as the home page plus `offset` and `limit`. It replaces the internal `/home/articles` route and also serves the infinite scroll.
- [api] Interactive documentation (Swagger UI) at `/api/v2.0/` and specification at `/api/v2.0/swagger.json`.
- [history] Chart of the feed subscriptions over time, per year or per month, with a switch between new subscriptions and the cumulative total. Clicking a period lists the feeds subscribed during it.

### Improvements

- [api] The API now uses Flask-RESTX instead of Flask-RESTful. The URLs are unchanged.
- [api] Lists (`/articles`, `/feeds`, `/categories`) accept `offset`, and `order_by` takes an attribute name (prefixed with `-` for a descending order). 403 errors are returned as JSON.
- [feeds] Revamped the feeds table: filters by title or site, category and status (active, with errors, disabled, auto-disabled) with per-status counts, kept in the query string; new columns for the last retrieval, the last article and a status badge; reactivate action for auto-disabled feeds.
- [feeds] The inactive feeds page is merged into the feeds table as a "No article for..." filter. `/feeds/inactives` redirects to `/feeds/?inactive=N`, and the Inactive entry is removed from the Feeds menu.
- Updated the French and German translations.

### Fixes

- [api] `GET /api/v2.0/articles` returned an internal server error for non admin users.
- [api] `order_by` returned an internal server error.
- [api] Listing without any argument returned a 415 error, `limit` sent in a JSON payload was ignored, and boolean filters sent in the query string never matched.
- [feeds] Resetting the errors of an auto-disabled feed now also re-enables it.


## 12.4.1 (2026-12-12)

### New

- [history] Toggle to split the history chart by category [d21d9900]

### Improvements

- Improved readability of the articles history chart. [681374bf]
- Lighter queries for duplicates, inactive feeds and home. [b71b0bf4]

### Security

- Stored XSS via the webpage and Mastodon fields of the public profile.
  profile_public.html rendered user.webpage and user.mastodon with the
  "safe" filter, both in the href attribute and as link text, and neither
  field was validated. Any user could store HTML/JavaScript (or a
  javascript: URL) executed in the browser of every visitor of their
  public profile, including anonymous ones. [f065f895]

  - Remove "| safe" from the webpage, mastodon and linkedin links and only
      emit an <a> for http:// or https:// values; anything else is shown as
      escaped text. This also neutralizes values already stored in the
      database.
  - Validate webpage and mastodon in the User model: they must be empty or
      an http(s) URL with a host. A Mastodon handle (@user@instance.tld) is
      converted to https://instance.tld/@user.

  Reported by Ugur Celik.


## 12.4.0 (2026-11-22)

### New

- New Newspipe logo: a rolled newspaper shaped like a pipe, with news feed waves flowing out of its open end. It is now the navbar brand and the hero image of the About page. Added SVG and PNG favicons, an Apple touch icon, 192/512 px app icons and a web app manifest. The favicon is also served at `/favicon.ico`.
- Optional search engine indexing with the new `SEARCH_ENGINE_INDEXING` setting (disabled by default, so private instances stay out of search engines). When enabled:
  - `robots.txt` allows the home, about, login, sign up and popular pages;
  - anonymous visitors of the home page get a public landing page presenting Newspipe instead of being redirected to the login form;
  - `/sitemap.xml` lists the public pages and is referenced in `robots.txt`;
  - each page declares its canonical URL based on `PLATFORM_URL`, and Open Graph and Twitter Card tags give shared links a title, a description and a preview image;
  - the landing and About pages include schema.org `SoftwareApplication` structured data.
- Administrators can now restrict some public pages to authenticated users with three new settings, all disabled by default:
  - `PROTECT_POPULAR_PAGE`: the popular feeds page (`/popular`).
  - `PROTECT_BOOKMARKS_PAGE`: the bookmarks page (`/bookmarks`).
  - `PROTECT_USER_PAGES`: the public profile pages of the users (`/user/<nickname>` and `/user/<nickname>/stream`), and the public feeds, articles and categories they expose (`/feed/public/<id>`, `/article/public/<id>` and `/category/<id>`).

  Unauthenticated visitors are redirected to the login page. When protected, the popular feeds and bookmarks pages no longer appear in the navigation bar for unauthenticated visitors, and `/popular` is removed from `robots.txt` and the sitemap.
- `/.well-known/security.txt` (RFC 9116) is now built from the new `SECURITY_TXT` setting instead of a hard-coded template, so each instance can publish its own contact details. The page returns a 404 when the setting is not defined, and is served with `charset=utf-8`.

### Improvements

- Emails can now be sent through any SMTP port and over an encrypted connection with the new `MAIL_PORT` (default 25), `MAIL_USE_TLS` (STARTTLS) and `MAIL_USE_SSL` (implicit TLS) settings. The certificate of the server is verified.
- Cleaned and reorganized the example configuration files (`instance/config.py` and `instance/sqlite.py`): settings are grouped by topic with the same layout in both files. Removed settings that were not read anywhere: `CSRF_ENABLED`, `HTTP_PROXY`, `LOG_LEVEL`, `TIME_ZONE`, `MAIL_DEBUG`, `LDAP_GROUP_BASE`, `LDAP_GROUP_DISPLAY_ATTRIB`, `LDAP_USER_ATTRIB_MEMBEROF` and `LDAP_USER_DISPLAY_ATTRIB`.
- The meta description, default page title and About text now describe Newspipe as a self-hosted RSS/Atom news aggregator. The package metadata points to www.newspipe.org.
- sourcehut is now the main platform hosting the source code (https://git.sr.ht/~cedric/newspipe).
- Updated the French translation.
- Updated Python and JavaScript dependencies.

### Fixes

- Fixed account creation (`/signup`), which failed with an internal server error since Flask-WTF passes `extra_validators` to the forms' `validate()` method.
- Fixed the feed page, which returned a 502 on feeds with many articles: the template loaded every article of the feed into memory just to count them.
- Fixed a missing slash in the account activation link sent by email. The trailing slash of `PLATFORM_URL` is now optional.


## 12.3.0 (2026-10-22)

### New

- The feeds list can now be sorted by status, title, site, category, number of articles or creation date, and filtered by title or site link. A new "Created" column shows when each feed was added.

### Improvements

- Article notes are now also displayed on the article details page, with the same add/delete form as the reading pane.
- Modernized the bookmarks page to match the rest of the application: underlined tabs, a header with an "Add a bookmark" action, delete confirmation, visible public/private and unread state. The active search or tag is now kept when switching tabs, and the empty state is displayed correctly.
- Bookmark titles and descriptions may now be empty and are capped at 500 characters, so bookmarklet and Pinboard imports are no longer rejected.
- Updated the French and German translations.
- Updated Python and JavaScript dependencies.

### Fixes

- Switched to psycopg 3 for PostgreSQL: SQLAlchemy 2.1 resolves `postgresql://` URLs to the psycopg dialect, which made the crawler fail with "No module named 'psycopg'".
- Fixed editing and deleting feeds on PostgreSQL with psycopg 3 (integer/string type mismatch). "No Category" is now stored as `NULL` instead of `0`.
- The `--user-id` and `--category-id` options of `find_vulnerabilities`, `delete_user` and `fetch_asyncio` are now parsed as integers, fixing type errors on PostgreSQL.
- JavaScript API requests (e.g. "mark article as read") now honour the `PREFIX` setting, fixing them behind a reverse proxy (#129).
- `dnspython` is now a declared dependency, so the LDAP `_ldap._tcp` SRV lookup works in the Poetry virtualenv. Other DNS errors now fall back to `LDAP_URI` with a logged warning instead of failing the login (#128).
- Model validation errors now return a readable 400 error instead of a 500 (e.g. on `/bookmark/create`).


## 12.2.2 (2026-08-22)

### Security

- Fixed an open redirect in `safe_redirect_url()`: the same-site check was inverted, so `?next=https://evil.example` sent authenticated users off-site. Redirect targets are now resolved against the request host and only accepted when they land on an http(s) URL on the very same host.
- The feed URL fetcher (`construct_feed_from`) now goes through `newspipe_get` and validates every redirect hop, closing the remaining SSRF gap left open by the GHSA-4vg7-v5pw-w67p fix.
- Closed the DNS-rebinding window of the SSRF guard: the downloads made through `newspipe_get` (feed creation, icons and pages of the articles) now connect to the exact IP address that was validated (TLS verification, SNI and the Host header still use the real hostname), and no longer honour environment proxies. The retrieval of the feeds by the crawler was not covered, see the first release following 12.5.1.
- Imported OPML files are now parsed with a hardened XML parser (entity resolution, DTD loading and network access disabled).
- Capped the size of uploaded OPML files with the new `OPML_MAX_SIZE` setting (5 MiB by default).

### Improvements

- The article history page and its `/stats/history.json` chart data are now aggregated in SQL, with a new `(user_id, date)` index on articles. Run `flask db upgrade` after updating.
- The monthly article history is now paginated (50 articles per page).
- Added a pytest test suite covering the SSRF guard, the IP pinning, the redirect validation, the OPML import and the article content selection.
- Updated Python and JavaScript dependencies.

### Fixes

- The crawler now stores the richest content of a feed entry instead of the first one, so image captions (e.g. in Ghost-generated feeds) no longer shadow the article body. This only affects newly fetched articles.
- Bounded `page` and `per_page` in the feed, bookmark, history, user stream and notes listings: a negative offset no longer causes an error on PostgreSQL, and an arbitrarily large `per_page` no longer renders the whole listing in one page.
- Fixed a 500 error on the bookmarks and public stream pages when `per_page` differed from the default value.
- Fixed the day header of the monthly history page being skipped when the first article fell on the 1st.
- Feed fetch failures no longer raise `KeyError: 'entries'`.


## 12.2.1 (2026-08-09)

### Security

- Fixed an authenticated server-side request forgery (SSRF) via OPML/JSON feed import and the crawler (GHSA-4vg7-v5pw-w67p). Feed URLs are now validated against private, loopback, link-local, and cloud-metadata addresses on import, and the crawler re-validates the feed URL and every redirect hop before fetching.


## 12.2.0 (2026-07-06)

### New

- Added support for two-factor authentication (TOTP).
- Added "read later" support: articles can now be snoozed with a per-article duration.

### Improvements

- The minimum supported version of Python is now 3.13.

### Fixes

- Fixed the crawler on Python 3.14 by using `asyncio.run()` in `fetch_asyncio`.


## 12.1.0 (2026-06-28)

### New

- Users can now write personal notes on articles.
- Added a German translation of the application.
- Added a three-column reading layout to the home page.

### Improvements

- Modernized and harmonized many pages: the user profile, data management, feeds list, feed detail and duplicates, feed create/edit, admin dashboard, bookmarks, popular, and public profile pages.
- Added a button to open an article on its original website.
- The home reading pane is now aligned with the article list, has a draggable width, scrolls in its own region, and keeps the article list header pinned while scrolling.
- An article can now be opened by clicking anywhere on its row.
- The crawler now uses conditional requests (ETag / Last-Modified), streams feed results to the consumer as they complete, batches the per-article dedup lookups, caps the feed body size, and makes the fetch concurrency configurable.
- The crawler now auto-disables repeatedly failing feeds and retries them weekly, and logs expected fetch failures concisely.
- The minimum supported version of Python is now 3.12.0.
- Updated Python dependencies.
- Fixed the French grammar of the AGPL notice on the about page.

### Fixes

- Reject non-http(s) article links in the reading pane.
- Serialize all database access in the crawler to protect the shared Session (only on SQLite) and run the blocking `construct_feed_from` in a thread.


## 12.0.0 (2026-06-20)

### Improvements

- Modernized the whole interface with a refined theme, including the main navigation menu and the about pages.
- The home page now paginates the article list with infinite scroll.
- Feeds within a category are now sorted by their number of unread articles.
- Constrained the width of expanded article content and media for better readability.
- The HTML sanitizer now allows structural and media tags while stripping unknown tags, and the Content Security Policy allows inline media from any HTTPS origin.
- Added a `resanitize_articles` command to re-clean stored article HTML.
- `push_sighting_to_vulnerability_lookup` now uses the content of the article when creating sightings.
- Updated the translation catalog and added French translations.
- Updated Python dependencies.

### Fixes

- Made article titles visible in the dark theme.
- The development server output (werkzeug banner, request logs and reloader messages) is now visible on the console when running in debug mode.
- Fixed the like and read/unread toggle buttons on the home and article pages.


## 11.3.0 (2026-03-28)

### Improvements

- Converted all state-changing GET routes (delete, toggle, mark-as-read, expire) to POST requests with CSRF token protection. Updated all corresponding Jinja2 templates to use forms instead of plain links.


## 11.2.2 (2026-03-27)

### Fixes

- Fixed a stored XSS vulnerability via the REST API article update endpoint. The API request parser now enforces the role-based field allowlist, preventing writes to non-whitelisted fields such as `content`. Article content and titles are additionally sanitized at the model level via SQLAlchemy validators. Reported by fyrepaw13.


## 11.2.1 (2026-03-26)

### Fixes

- Fixed a stored XSS vulnerability via RSS feed titles and content. Titles are now stripped of HTML on ingestion and auto-escaped on rendering. Article content is sanitized through an HTML allowlist. Reported by fyrepaw13.
- Fixed an SSRF vulnerability in feed creation endpoints. User-supplied URLs are now validated to allow only http/https schemes and block requests to private/internal IP ranges, with redirect destinations re-validated at each hop. Reported by fyrepaw13.


## 11.2.0 (2024-12-27)

### Improvements

- The bookmarks page is now more privacy-aware and prevents the tracking of the user (1d8d48a5).
- Improved the layout of the bookmarks page for better usability (ca6d8922).
- Enhanced forms for editing feeds, categories, and bookmarks (6648b082, 0c9d120f).
- Updated the history page chart to use a single hue variant (blue) for a cleaner visual experience (bdf0198a).
- Improved translations (57d7a34e).

### Fixes

- Fixed a bug when importing an account and exporting an account to OPML (df91420d).


## 11.1.0 (2024-11-17)

### New

- The home page now dynamically loads article content only when it becomes visible, optimizing performance and reducing initial load times.
- A new command is designed to detect various types of security advisories—such as CVEs, GHSAs, PySec, CSAF reports, and more—within articles from a specified category. The extracted advisory data is automatically transmitted to the Vulnerability-Lookup API as sightings.
- Added a way to view a collection of feeds without requiring a user identifier.

## Improvements

- Improved LDAP documentation.
- Various enhancements to the dark and light themes.
- Multiple improvements to the main page.
- Updated all icons and removed any superfluous ones.
- Enabled CSRF protection globally.
- Updated Python and JavaScript dependencies.
- Updated French translations.
- Enhanced light/dark theme switching for a seamless transition without flickering.

## Fixes

- Fixed the creation of categories via the main menu.
- Addressed various minor graphical issues related to Bootstrap 5.


## 11.0.0 (2024-02-27)

### New

- introduction of a dark theme;
- the content of the articles can now be displayed on the main page, without page reload,
  with the use of the Bootstrap collapsible element;
- added .well-known/security.txt page.

## Improvements

- various improvements to the main page;
- various improvements to the page to edit articles;
- it is now possible to edit the description of feeds;
- minimum Python version is now 3.10;


## 10.1.0 (2023-11-16)

## Improvements

- major improvements to the layout of the main page;
- it is now possible to filter articles per category on the main page;
- improvements to the categories page with a new chart.


### Fixes

- secured various internal HTTP redirects.


## 10.0.0 (2023-11-08)

### New

- support of ldap-auth;
- support for reverse proxy and virtual path;
- added robots.txt and humans.txt pages.


### Improvements

- major improvements to the categories page;
- improved displaying of numbers with localization;
- various performance improvements.


### Fixes

- fixed an issue when editing the category of a feed;
- fixed issues in the JavaScript code.

## Various changes

- removed Twitter field from the users model;
- updated all Python and JavaScript dependencies.



## 9.5.0 (2022-03-31)

### New

- [commands] Added a function which deletes read articles retrieved since more than 60
  days ago;
- [commands] added a command to delete inactive users (number of months given in
  parameter);
- [stats_bp] Added new blueprint for future stats and added a new bar chart in the
  history page.

## Improvements

- improved indexes of the database;
- various improvements to the Web graphical interface;
- improved code style;
- updated Python and JavaScript dependencies;
- various improvements related to the migration to Bootstrap 5.

### Fixes

- [controllers] fixed an issue in the management of bookmark's tags;
- various fixes.


## 9.4.0 (2020-06-08)

### New

- migrated form Flask-Script to the built-in integration of the click command
  line interface of Flask;
- when creating or editing a category it is now possible to assign feeds via a
  select multiple field.

### Improvements

- improved list of feeds menu. Feeds are now sorted per categories (sorted per
  number of unread articles). And the feed icons are displayed;
- simplify loading of the configuration file;
- speed improvements to the /history page;
- various improvements to the Web user interface and to the crawler.


## 9.3.0 (2020-03-22)

### New

- it is now possible to configure a Content Security Policy.


## 9.2.0 (2020-03-20)

### New

- a Docker configuration file is provided.

### Improvements

- some responsiveness work has been done. The interface is now more usable with
  small devices;
- the search of articles has been improved;
- improved email notification mechanism.

### Fixes

- various minor fixes (mainly bugs introduced on version 9.1.0 after the
  refactoring of the back-end).


## 9.1.0 (2020-03-12)

### Improvements

- the Web graphical interface is now using Bootstrap 4;
- a lot of responsiveness work has been done;
- the back-end code has been refactored and cleaned;
- the configuration and deployment of Newspipe is now a lot easier.


## 9.0 (2020-02-27)

### New

- email address of users are no longer stored in the database. Only a nickname
  and a password are required to create an account;
- deployment is now done with poetry;
- removed a lot bad JavaScript code.

### Improvements

- feeds are now retrieved with requests. feedparser is only used for the
  parsing;
- improvements to the crawler.


## 8.0 (2017-05-24)

### New

- you can now manage your bookmarks with Newspipe;
- a bookmarklet is available in order to quickly bookmark Web pages;
- import of bookmarks from Pinboard (JSON export);
- new logo;

### Improvements

- refactoring and code cleaning;
- improved Heroku auto-deploy functionality.

### Fixes

- crawler: argument of type 'NoneType' is not iterable in html.unescape().


## 7.1.3 (2016-11-14)

### New

- a template for the articles of public feeds has been added;
- the template of the feeds is now also used for users who are not
  authenticated (if the feed is not private);
- tags of articles are now displayed in the UI.

### Improvements

- it is now possible to configure the feeds refresh interval (in minutes) for
  the crawler (even if the crawler is used with cron);
- various improvements to the UI of the public profile page;
- simpler format for the logs when the application is running on Heroku.


## 7.1.2 (2016-11-08)

### New

- the new name of JARR is now Newspipe;
- the user can now add its twitter link through the profile page;
- it is now possible to edit the visibility of a feed (if it should be listed
  in the list of the user's public profile);
- tags of articles are now retrieved in order to use k-means clustering on tags
  (will be faster than on the article's content);
- various improvements to the crawler (test if an article should be updated and
  better use of coroutines).

### Improvements

- improved the layout of the profile page;
- the React.js page now only lists the feeds with unread articles by default;
- improvements for the crawler.

### Removal

- removed the 'refresh_rate' column from the user table;
- removed the export to HTML webzine functionality.


## 7.1.1 (2016-10-04)

### Improvements

- improved the installation script;
- improved the deployment process with Vagrant.

### Fixes

- fixed a bug that occurred when deleting a user who has categories with feeds
  in it;
- fixed a bug that occurred when the user wants to use SQLite.


## 7.1 (2016-09-26)

### New

- public profile page for users (private by default);
- popular page: displays the most popular feeds recently added by the users;
- new logo.

### Improvements

- the profile edition page has been improved;
- the generation of the tag cloud has been improved (faster).

### Fixes

- fixed a bug when loading the list of stop words.


## 7.0 (2016-04-07)

### New

- redoing entirely the home page with react;
- implementing category;
- the classic crawler is now taking into account updated articles from feeds;
- support of HTTP proxy has been removed;
- article URL resolving has been removed (wasn't used);
- improvement of the management of users in the dashboard;
- account confirmation is now achieved with a token that expires in a specified
  time.

### Improvements

- Code re-arangement: move all code to /src/


## 6.7 (2015-07-21)

### New

- a filter mechanism for feeds has been added (PR #14);
- icon of feeds is now an url retrieved from the feed or the site link (PR #15).

### Improvements

- improvements for the bookmarklet (PR #16 and PR #18);
- performance improvements (display of the /feed page);
- enhancements for the two crawlers;
- enhancements of the UI (PR #14);
- misc changes to the models and controllers.


## 6.6 (2015-06-02)

### New

- it is now possible to sort the list of articles by feed title or article title;
- added base unittests.

### Improvements

- fixed some minor bugs;
- improved the asyncio crawler;
- automatically use the good Python executable for the asyncio crawler;
- improved controllers (enforcing better use of user_id);
- the search is now case insensitive.


## 6.5.5 (2015-04-22)

- The full text search powered by Whoosh has been removed.


## 6.5.4 (2015-04-16)

    This release introduces a new config module and a new search functionality.
    The result of a search is integrated in the main page.


## 6.5.3 (2015-04-14)

    The fetch call is now dependent to the selected crawling method.


## 6.5.2 (2015-04-14)

    The look and feel has been globally improved.
    It is now possible to add a new feed from any page via a dropdown menu.


## 6.5.1 (2015-04-08)

### Improvements

- improvements on the controllers;
- the minimum error count is now specified in the configuration file.


## 6.5 (2015-04-07)

### Improvements

- new CSS;
- improved installation script;
- it is now possible to delete all duplicate articles with one HTTP delete request.


## 6.4 (2015-03-17)

### New
- a new page 'history' to explore your database of articles.

### Changes

- updated documentation;
- minor improvements.

### Fixes

- changed the type of the column 'last_modified' to string.


## 6.3 (2015-03-08)

### New

- a new architecture with base for controllers;
- new, more complete RESTful API;
- a crawler handling errors and cache control;
- the new crawler takes advantage of the RESTful API (can be run on the client
  side).


## 6.2 (2015-02-26)

- The system of email notifications for new articles has been removed. This
  feature was hardly used.


## 6.1 (2015-02-23)

### Improvements

- articles are now identified with the id provided by the RSS/ATOM feed.
- Prevent BeautifulSoup4 from adding extra '<html><body>' tags to the soup with
  the 'lxml' parser.
- Indexation is now used with the new crawler.
- The documentation has been updated.


## 6.0 (2015-02-08)

### New

- pyAggr3g470r is now working with Python 3.4. Tested on Heroku with
  Python 3.4.2.

### Improvements

- The feed crawler uses the PEP 3156 (asyncio). The action buttons are now on
  the left. It is easier to mark an article as read.


## 5.7.0 (2014-11-20)

### Improvements

- major improvements of the email notifications system;
- Notifications are now sent through Postmark (for example for Heroku) or a
  standard SMTP server.

### Fixes

- activation key was too long for the database column.


## 5.6.6 (2014-09-24)

### Improvements

Significant performance improvement for the views /favorites and /unread.
The performance problem has been introduced with the release 5.6.5.


## 5.6.5 (2014-09-15)

This release fixes a major bug introduced with the version 0.9.7 of SQLAlchemy
(conflicts between persistent ant transcient SQLAlchemy objects).


## 5.6.4 (2014-09-12)

    Translations have been updated.
    Gravatar extension has been removed.
    Minor fix.


## 5.6.3 (2014-08-27)

### News

- It is now possible to delete articles older than a given number of weeks.
  This can be done via the management page;
- A new environment variable enables to activate or deactivate the
  self-registration.

### Changes

- translations were updated;
- improved deployment instructions in the README.


## 5.6.2 (2014-08-10)

### New

- pyAggr3g470r can be deployed with the Heroku auto deploy button.

### Improvements

- Articles are automatically retrieved after the import of an OPML file;
- When displaying all articles (unread + read), titles of unread articles
  are emphasized in bold;
- A new tab is opened when clicking on the title of an article.


## 5.6.1 (2014-07-13)

    Performance improvements: faster database insertion of articles by
    the crawler and loading of the management page.
    Minor bug fixes.


## 5.6 (2014-07-05)

    pyAggr3g470r has now a RESTful JSON API which enables to manage Feed and
    Article objects. The API is documented in the README file.
    The main page is using a subset of this API with jQuery HTTP requests.


## 5.5 (2014-06-14)

    This release introduces a redesigned homepage which loads much faster and
    is easier to read. pyAggr3g470r can now be run by Apache.
    Adding a feed no longer requires a title and a site link.


## 5.4 (2014-05-28)

    This version makes it possible for a user to export all of their feeds and
    articles as a JSON file for later restoration.


## 5.3 (2014-05-23)

    This release introduces some UI improvements, especially for the home page.


## 5.2 (2014-05-16)

    This release adds minor bug fixes and UI improvements.


## 5.1 (2014-05-13)

    When deployed on Heroku, the platform now uses the Postmark service to
    send account confirmation emails to users. It is no longer required to
    enter a first name and a last name to create an account.


## 5.0 (2014-05-04)

    pyAggr3g470r is now translated into English and French. Improvements
    concerning the news retriever and the Whoosh search functionality have
    been made. The user can now export all articles in JSON format.
    The user of the platform now has the possibility to delete his or her
    account.


## 4.9 (2014-04-24)

    This version introduces minor improvements to the Jinja templates and
    bugfixes (relating to the import of OPML files with sub-categories and
    relating to the Whoosh index generation).


## 4.8 (2014-04-13)

    Feeds are now retrieved in a separated process with the Gevent library.
    This offers the best performance on Heroku.


## 4.7 (2014-04-12)

    pyAggr3g470r can now be deployed on Heroku or on a traditional server.
    Moreover, several users can use an instance of pyAggr3g470r. A platform is
    managed by the administrator, a user with specific rights.


## 4.6 (2014-02-09)

    This release introduces the import of OPML files of subscriptions.
    Minor improvements have been made to the templates.


## 4.5 (2014-01-29)

    This release introduces a one step installation process with a simple
    script. Minor improvements to the feedgetter module have been introduced
    (the feed description is now stored in the database). Miscellaneous
    improvements to the Jinja templates. Finally, more configuration options
    are now offered to the user.


## 4.4 (2013-12-27)

    This version introduces some improvements for the feedgetter module
    including automatic retrieval of the URL behind feedproxy.google.com,
    and support for configuring the user agent and proxy. Minor improvements
    were made to the MongoEngine models. Notifications are displayed with
    Flask flash messages.


## 4.3 (2013-12-03)

    With this release, the user is able to update her personal information.
    It is now possible to enable/disable the checking of updates for a feed.
    Some performance improvements and user interface optimizations have been
    done.


## 4.2 (2013-11-10)

    This is the first release of the new version of pyAggr3g470r.
    The code has been rewritten with the Flask microframework and the
    Bootstrap frontend framework.


## 4.1 (2013-08-11)

    HTTP proxy support has been added for the fetching of feeds. This is
    useful, for example, if you are using Privoxy/Tor.


## 4.0 (2013-06-25)

    Searching of articles is now achieved with Whoosh, a fast full-text
    indexing and searching library.


## 3.9 (2013-04-14)

    The code has been tested and ported to Python 3.3.1. Some minor bugs have
    been fixed, with a lot of improvements concerning the Mako templates,
    MongoDB database management, and management of exceptions.


## 3.8 (2013-01-12)

    This release introduces a reworked management page; it is now possible to
    change the username and password via this page.
    Some improvements concerning the HTML export of the database have been
    made. Finally, indexed MongoDB full text searching provides a much faster
    search.


## 3.7 (2012-12-29)

    pyAggr3g470r is now using the Mako template library.
    Performance improvements for the MongoDB database have been made, and some
    minor bugfixes. Stop words (a, of, the, an, for, …) are now ignored when
    calculating top words for the generation of the tag cloud.
    A new page indicates the list of inactive feeds (with no new published
    articles since a given number of days).


## 3.6 (2012-11-08)

    pyAggr3g470r is now running with Python 3.2(.3). It uses CherryPy 3.2.2,
    BeautifulSoup4, and feedparser3.Your old MongoDB database can be used
    without any problem.


## 3.5 (2012-10-28)

    Some minor bugfixes and improvements.
    An authentication screen has been added, which is useful if pyAggr3g470r
    is running on an EC2 instance, for example.


## 3.4 (2012-05-01)

    This version introduces some minor improvements and bugfixes.
    All features of pyAggr3g470r are now back (with MongoDB).


## 3.3 (2012-04-16)

    This version introduces minor improvements and a bugfix.
    Publication dates of articles are now stored as a datetime object.
    A bug in the script that converts an SQLite database to a MongoDB database
    is now fixed.
    A little documentation has been added.


## 3.2 (2012-03-20)

    A MongoDB database is now used instead of the SQLite database. This change
    offers a significant performance improvement. The database has been tested
    with more than 30,000 articles, but version 3.2 is still a test version.
    A more stable version will arrive soon.


## 3.1 (2011-11-29)

    A new version of the QR Code module is used. For each article, a QR Code
    is generated based on the content of the article. If the article is too
    long, only the article's URL is encoded in the QR Code. For a given
    string, the algorithm tries the generate as small a QR Code as possible.
    Minor bugs were fixed.


## 3.0 (2011-10-25)

    This release introduces exportation of articles to the HTML format and to
    the PDF format (there is still exportation to ePub).
    The sharing of articles with delicious.com was replaced by pinboard.in.s


## 2.9 (2011-08-26)

    Some minor improvements. A bug with the HTML <code> tag bas been fixed.
    Cleanup was done with Pylint.
    The test database of pyAggr3g470r contains more than 22000 articles,
    and it runs perfectly.


## 2.8 (2011-07-08)

    The feed summary page, which displays general information about a feed,
    now lets you change the feed metadata (feed logo, feed name, and feed URL
    if changed). Moreover, this page displays the activity of a feed and other
    useful information. It is now possible to set a different POD for Diaspora
    in the configuration file and to share an article with Google +1.
    A control file to start or stop pyAggr3g470r has been added.
    From the GUI side, a new transparent CSS tooltip has been introduced in
    order to preview an article.
    Finally, some minor performance improvements and bugfixes were made.


## 2.7 (2011-04-15)

    Minor improvements.
    It is now possible to set a maximum number of articles to be loaded from
    the database for each feed (via the management page).


## 2.6 (2011-03-21)

    This version introduces a new page that displays general information about
    a feed. There are some minor improvements in the Web interface.
    The version of pyAggr3g470r for Python 3 is now fully ready and has been
    tested with Python 3.2.


## 2.5 (2011-01-19)

    A bug when removing a feed from the data base was fixed.
    Minor improvements were made for export of articles and the size of HTML
    forms.


## 2.4 (2010-12-07)

    The GUI uses more HTML 5 features like HTML5 Forms Validation
    (email input, URL input), an HTML5 month+year date picker, and a
    placeholder. From each article it is possible to access the
    following and previous article (and a new main menu with CSS ToolTip).
    Articles can now be exported to the EPUB format. Articles loaded from the
    SQLite base are now stored in memory in a better data structure. With more
    than 10,000 articles, pyAggr3g470r starts in 3 seconds. Finally, email
    notifications are now sent with HTML message content and with an
    alternative plain text version (MIMEMultipart).


## 2.3 (2010-11-15)

    This version introduces HTML5 Forms Validation and a HTML5 month+year date
    picker for the history page, which can be used to search for articles.
    This currently only works with Opera.


## 2.2 (2010-11-03)

    There is now a third way to export articles from the SQLite base.
    There is an export method for the wiki DokuWiki (example in the commit
    message).


## 2.1 (2010-10-25)

    The export of articles to HTML has been updated, with better output.
    There are a number of improvements (the search function, generation of
    tags cloud, display of article content, CSS, bugfixes, etc.).
    There is a new Wiki.


## 2.0 (2010-09-03)

    It is now possible to browse articles by year and month with tag clouds
    (see new screenshots).
    In addition, URL errors are detected before downloading feeds.
    There are some improvements in the user interface.


## 1.9 (2010-09-02)

    The feedgetter module was improved. More details about articles are stored
    in the database when possible. An attempt is made to get the whole article
    (a_feed['entries'][i].content[j].value), and in the event of failure,
    the description/summary is used (a_feed['entries'][i].description).


## 1.8 (2010-08-25)

    It is now easier to install pyAggr3g470r.
    There is no longer any need to set any path in the configuration file.


## 1.7 (2010-07-23)

    This release generates QR codes with URLs of articles, so you can read an
    article later on your smartphone (or share with friends).


## 1.6 (2010-07-08)

    It is now possible to automatically add a feed (with the URL of the site),
    delete an article, delete a feed with all its articles, and to delete all
    articles from the database.
    There are also some nice improvements to performance, tested with more
    than 3000 articles.
    Furthermore, HTML export of all the articles of the database was improved.
    You can also export the articles in raw text. Finally, some minor bugs
    were fixed.


## 1.5 (2010-07-05)

    Now pyAggr3g470r only works with Python 2.7.
    OrderedDict objects are used in order to sort the feeds alphabetically in
    a simple way.


## 1.4 (2010-06-10)

    It is now possible to remove all articles of a given feed from the SQLite
    base via the management page. You can also add a feed just with the URL
    of the Web page. The URL of the feed is obtained by parsing the Web page
    with the module BeautifulSoup.


## 1.3 (2010-05-04)

    All articles stored in the SQLite database can now be exported as HTML or
    raw text via the management page.


## 1.2 (2010-04-29)

    This version introduces a tag cloud with variable word length.
    Some improvements were made to the CSS and a bug was fixed.


## 1.1 (2010-04-15)

    Introduction of a Google Buzz button.
    It is now possible to mark or unmark articles as favorites.


## 1.0 (2010-03-23)

    The database of feeds is monitored with the Python gamin module,
    if present. Otherwise it is done with a classic function.
    You now have the option to be informed of new articles by email. To
    receive these notifications, just click on "Stay tuned" for the
    desired feed(s) at the main page of pyAggr3g470r in the browser.


## 0.9 (2010-02-28)

    TuxDroid tells you when there are unread articles (this module is
    independent in case you don't have a TuxDroid). Moreover, the language of
    articles is detected (thanks to the oice.langdet Python module). This
    allows you to search for articles by language.


## 0.8 (2010-02-24)

    It is now possible to share articles with delicious, Digg, reddit,
    Scoopeo, and Blogmarks.
    The "Management of feeds" page presents information on the database and
    statistics on articles (with a histogram). HTML tags are now skipped for
    the search. Some other improvements were made.


## 0.7 (2010-02-15)

    It is now possible to search for an article, through the titles and
    descriptions.


## 0.6 (2010-02-05)

    Unread articles are now shown in bold. This was implemented using a new
    field in the SQLite database. New tabs for article descriptions are opened
    with the _rel=noreferrer_ option in order to separate processes (useful
    with Chromium). It is now possible to see only unread articles for each feed.


## 0.5 (2010-02-02)

It is now possible to fetch feeds manually by clicking on "Fetch all feeds"
and/or with cron. Better navigation between feeds and improvements to the
SQLite database have been added.


## 0.4 (2010-02-01)

- The main page display only 10 articles by feeds;
- For each feeds a page present the list of all articles. The SQLite base is
  smaller than before (removed hashed value);
- A lot of improvements.


## 0.3 (2010-02-01)

- a new menu was added for faster access to feeds;
- some improvements were made to the CSS.


## 0.2 (2010-01-31)

- Articles are now sorted by date, and it is possible to read just a description
  of an article;
- There are some improvements in the code and SQLite base management.


## 0.1 (2010-01-29)

First release of pyAggr3g470r.
