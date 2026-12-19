# Meetstride

Meetstride (repo name: Streetwise) is a community calendar for career events in NYC. React on the front, Django on the back, PostgreSQL underneath.

Version 1.0 lets anyone submit an event after agreeing to the community rules. New events start as Pending review. The admin approves them in Django admin, and the submitter gets an email. There are no user accounts in this version.

For the frontend:

- [docs/api.md](docs/api.md) explains the API rules (times, price, errors, spam trap).
- [docs/frontend-integration.md](docs/frontend-integration.md) maps each Figma screen to its API call.
- [docs/openapi.yaml](docs/openapi.yaml) is the full contract. Browse it live at http://127.0.0.1:8000/api/docs/ while Django runs.

## What you need

- Python 3.10 or newer
- Node.js 20 or newer
- PostgreSQL 14 or newer, running locally

## 1. Create the database

PostgreSQL must be installed and running first. On macOS with Homebrew:

```bash
brew install postgresql@16
brew services start postgresql@16
```

Then make the database and its user:

```bash
createdb streetwise
psql -d streetwise -c "CREATE USER streetwise WITH PASSWORD 'change-me';"
psql -d streetwise -c "GRANT ALL PRIVILEGES ON DATABASE streetwise TO streetwise;"
psql -d streetwise -c "GRANT ALL ON SCHEMA public TO streetwise;"
```

The last line matters on PostgreSQL 15 and newer. Without it, migrations fail with a permission error.

## 2. Set up the backend

From the project root:

```bash
python3 -m venv .venv
source .venv/bin/activate
cd backend
pip install -r requirements.txt
```

Stay in `backend/` for every Python command in this README. Copy the example environment file and fill it in:

```bash
cp .env.example .env
```

Open `.env` and set `POSTGRES_PASSWORD` to the password you used above. Generate a secret key and paste it into `DJANGO_SECRET_KEY`:

```bash
python -c "from django.core.management.utils import get_random_secret_key; print(get_random_secret_key())"
```

Run the migrations. These create Django's own tables, the event tables, and the eight starting categories.

```bash
python manage.py migrate
python manage.py createsuperuser
python manage.py runserver
```

Check that it works:

- http://127.0.0.1:8000/api/health/ shows `{"status": "ok"}`.
- http://127.0.0.1:8000/api/categories/ lists the eight categories.
- http://127.0.0.1:8000/api/docs/ shows every endpoint, and you can try them there.
- http://127.0.0.1:8000/admin/ lets you log in with the superuser you just made. This is where the admin approves events. The admin never logs in through the React site.

### Emails

With no `EMAIL_HOST_PASSWORD` in `.env`, emails print in the terminal where `runserver` is running. That is enough for local work.

To send real email, put the Gmail app password in `.env`. Ask Nat for it. The site sends from `meetstride@gmail.com` over SMTP on port 587. Port 25 will not work on AWS.

A failed email never blocks saving or approving an event. It is only logged, so check the server log when testing email.

### Changes and cancellations

In v1.0 submitters can't edit or cancel their own events. The receipt email asks them to email meetstride@gmail.com with their reference number (like `MS-A3F19C2B`). Find the event in Django admin by searching for that number, then edit it, use the **Cancel** action, or delete it.

The older private edit link is turned off with `MANAGE_LINK_ENABLED=False` in `.env`. Set it to `True` to bring it back.

### Approving events

In Django admin, open **Events**. Pending events are listed first. Use the **Status** filter on the right, or select events and pick an action:

- **Approve** sets the status to Approved and emails the submitter.
- **Reject** and **Cancel** hide the event and send no email. The row stays in the database.

You can also open one event and change its Status dropdown. Moving it to Approved sends the same email.

### Spam protection

Two layers protect the add event form. A hidden `fax_number` field catches bots (the frontend must include it, see `docs/api.md`). A rate limit allows 25 submits an hour from one visitor address. Both are on in local development. If you test the form a lot and hit the limit, either wait or raise `EVENT_SUBMIT_RATE` in `.env`.

The limit counters are kept in files in the `backend/.cache/` folder. Delete that folder to reset them.

### Reminders

Events that stay Pending for more than 24 hours trigger one email to the project inbox. Run it by hand to test:

```bash
python manage.py send_pending_reminders --dry-run   # show what would be sent
python manage.py send_pending_reminders             # send it
python manage.py send_pending_reminders --hours 1   # try it with a shorter wait
```

On the server, cron runs it every hour (see `docs/deploy-aws.md`).

### Tests

```bash
python manage.py test events
```

One test checks that `docs/openapi.yaml` matches the code. After changing the API, refresh it:

```bash
python manage.py spectacular --file ../docs/openapi.yaml
```

Tests run on PostgreSQL. Django makes its own temporary test database, so the `streetwise` database user needs the `CREATEDB` right:

```bash
psql -d streetwise -c "ALTER USER streetwise CREATEDB;"
```

## 3. Set up the frontend

In a second Terminal window:

```bash
cd frontend
npm install
npm run dev
```

Open http://localhost:5173. This is a plain placeholder layout for testing the backend. The real design comes from Figma and another developer, who should start with [docs/frontend-integration.md](docs/frontend-integration.md).

| Page | What is on it |
| --- | --- |
| `/` | Short intro, the upcoming events preview and a **View calendar** button. View calendar opens the community rules first. |
| `/rules` | The same page with the rules shown. |
| `/calendar` | Category and format filters, Upcoming and Past, a month with the days that have events, and the event list. |
| `/events/new` | Create an event: details, then Review, then Confirmation with the reference number. |
| `/events/<id>` | Event details, or "This event is not available". |

The calendar, event details and the form open only after Agree. Agreement is saved in the browser. To see the first visit again, use a private window or clear this site's data.

| To test | Do this |
| --- | --- |
| Rules gate | Open `/calendar` in a private window. You should get the rules first, and land on the calendar after agreeing. |
| Add an event | Go to **Create an event** and press **Review details** with the form empty to see the server's errors. Fill it in, review, then submit. You should get an `MS-` reference number. The emails print in the `runserver` terminal if no email password is set. |
| New York time | Submit an event at 3:00 PM. The calendar and the receipt email both say 3:00 PM ET. |
| Price | Untick **Free** and enter 6. The event shows **$6.00**. |
| Admin approval | Approve the event in Django admin, reload the calendar and the label changes to Approved. |
| Reminder | No screen. Run `python manage.py send_pending_reminders --hours 0` while an event is Pending. |

`npm test` runs the small helper tests. `npm run gen:types` refreshes the TypeScript types from `docs/openapi.yaml`.

The dev server forwards anything starting with `/api` to Django on port 8000. That is set in `frontend/vite.config.js`.

## Layout

```
backend/                 Django app. Run Python commands from here
  manage.py              Django entry point
  requirements.txt       Python packages
  .env.example           Template for your .env
  streetwise/            Django project settings and root URLs
    settings.py          Reads config from .env
    urls.py              Admin, health check, and the /api/ routes
  events/                The events app
    models.py            Event and Category
    serializers.py       What the API accepts and returns
    views.py             The events, categories and private-link (manage, off in v1.0) endpoints
    throttles.py         Rate limits for submit and manage calls
    management/commands/ send_pending_reminders (24 hour reminder email)
    admin.py             Approve, reject and cancel in Django admin
    emails.py            Receipt, new-event and approval emails
    tests.py             Original tests
    test_v1_api.py       Tests for the v1.0 additions (SSP-34)
frontend/                React app built with Vite (placeholder UI)
  src/api/               API client, generated types and display helpers. Keep these
  src/pages/             Placeholder screens. Replace with the real design
  vite.config.js         Dev server and /api proxy
docs/api.md              API rules for the frontend
docs/openapi.yaml        The API contract, generated from the code
docs/frontend-integration.md  Which screen calls which endpoint
docs/deploy-aws.md       Step-by-step server setup on AWS Lightsail
deploy/                  Server config files (gunicorn, nginx, cron, backup)
```
