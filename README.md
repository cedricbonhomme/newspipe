<div align="center" style="text-align: center;">
<img src="https://git.sr.ht/~cedric/newspipe/blob/HEAD/newspipe/static/img/newspipe.svg" alt="Newspipe logo" width="160">

# Newspipe

**A self-hosted web news aggregator — own your feeds, your data, and your reading.**

🌐 [www.newspipe.org](https://www.newspipe.org)

[![License: AGPL v3](https://img.shields.io/badge/License-AGPL%20v3-blue.svg)](https://www.gnu.org/licenses/agpl-3.0.html)
[![Python](https://img.shields.io/badge/python-%3E%3D3.13-blue.svg)](https://www.python.org)
[![Version](https://img.shields.io/github/release/cedricbonhomme/newspipe.svg)](https://git.sr.ht/~cedric/newspipe/refs)
[![Last commit](https://img.shields.io/github/last-commit/cedricbonhomme/newspipe.svg)](https://git.sr.ht/~cedric/newspipe/log)
[![Liberapay](https://img.shields.io/badge/Liberapay-donate-F6C915?logo=liberapay&logoColor=black)](https://liberapay.com/cedricbonhomme)

Built with [Flask](https://flask.palletsprojects.com) · [asyncio](https://peps.python.org/pep-3156) · [SQLAlchemy](https://www.sqlalchemy.org)

[![AI use](https://www.saywhichai.org/badge/newspipe.svg)](https://www.saywhichai.org/projects.html?project=newspipe)

![Newspipe Home page](docs/static/newspipe_home-page.png "Newspipe Home page")

</div>

---

## ✨ Features

- 👥 **Multi-user** — a single Newspipe instance serves many users
- 🔌 **API** — manage feeds programmatically and plug in your own crawler
- 📦 **Data liberation** — export and import your whole account as JSON
- 🔁 **OPML** — import and export your feeds with OPML files
- 🔍 **Search & favorites** — find and bookmark the articles that matter
- 💤 **Inactive feed detection** — keep your feed list clean
- 🔖 **Bookmarks** — full bookmark management, with import from Pinboard
- 📝 **Notes** — write notes on articles and review them all on a dedicated page
- 🌍 **Internationalization** — available in English, French, and German
- 🔐 **LDAP** — optional LDAP authentication (see the example config)
- 🌗 **Themes** — light and dark interfaces out of the box

## 🚀 Quick start

Assuming you already have `git`, `poetry`, `npm`, and `Python >= 3.13` installed:

```bash
git clone https://git.sr.ht/~cedric/newspipe
cd newspipe/
npm ci
poetry install
poetry shell
pybabel compile -d newspipe/translations
export NEWSPIPE_CONFIG=sqlite.py
flask db_init
flask db stamp head
flask create_admin --nickname <nickname> --password <password>
flask run --debug
```

Then open <http://127.0.0.1:5000> and sign in. 🎉

### 🐘 Using PostgreSQL

Customize the provided example configuration file (`instance/config.py`):

```bash
sudo apt-get install postgresql
cp instance/config.py instance/postgresql.py
vim instance/postgresql.py  # customize it
export NEWSPIPE_CONFIG=postgresql.py
flask db_create
flask db_init
```

The key signing the session cookies is generated at the first start and stored in
`instance/secret_key`. Keep it private, or set `SECRET_KEY` in your configuration file.

For production, serve Newspipe with [Gunicorn](https://gunicorn.org) or `mod_wsgi`.

### 🔄 Updates and migrations

```bash
cd newspipe/
git pull origin master
poetry install
poetry run flask db upgrade
poetry run pybabel compile -d newspipe/translations
```

## ⏱️ Retrieving feeds automatically

A dedicated Flask command runs the RSS/Atom feed importer. Schedule it with cron,
for example every three hours:

```bash
0 */3 * * * poetry run flask fetch_asyncio
```

When using cron it is usually best to be explicit about the command location:

```bash
0 */3 * * * FLASK_APP=app.py /home/cedric/.cache/pypoetry/virtualenvs/newspipe-19mdZ4UL-py3.13/bin/flask fetch_asyncio
```

## 📄 License

[Newspipe](https://sr.ht/~cedric/newspipe) is released under the
[GNU Affero General Public License v3](https://www.gnu.org/licenses/agpl-3.0.html).

## 💛 Donations

If you enjoy Newspipe, you can support its development:

[![Liberapay](https://img.shields.io/badge/Liberapay-donate-F6C915?logo=liberapay&logoColor=black)](https://liberapay.com/cedricbonhomme)
[![GitHub Sponsors](https://img.shields.io/github/sponsors/cedricbonhomme)](https://github.com/sponsors/cedricbonhomme)

…or with Bitcoin: `bc1q56u6sj7cvlwu58v5lemljcvkh7v2gc3tv8mj0e`

Thank you! 🙏

## 📬 Contact

Made by [Cédric Bonhomme](https://www.cedricbonhomme.org).
