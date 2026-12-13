# GoMail

[![GoMail tests](https://github.com/Chethanpb/GOMAIL/actions/workflows/tests.yml/badge.svg)](https://github.com/Chethanpb/GOMAIL/actions/workflows/tests.yml)

GoMail is a Django webmail app for people on the same installation. Create two accounts, send a message from one, and open the other inbox to read it. You can also send a note to yourself.

The default address format is `username@gomail.test`. Delivery takes place inside GoMail. There is no connection to Gmail, Outlook, SMTP, or IMAP.

## Run on Windows

Use Python 3.12 or newer. The commands below work in PowerShell without activating the virtual environment.

```powershell
git clone https://github.com/Chethanpb/GOMAIL.git
Set-Location GOMAIL
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe manage.py migrate
.\.venv\Scripts\python.exe manage.py runserver
```

Open [127.0.0.1:8000](http://127.0.0.1:8000/) and choose **Create an account**. SQLite is ready after migration. No separate database server, Node build, or API key is required.

### Try a sample inbox

For a populated inbox, run this command **after migration and before registering anyone**.

```powershell
.\.venv\Scripts\python.exe manage.py seed_demo
```

The command creates fictional accounts, messages, labels, a draft and an attachment. It prints Tara's address and a random password shared by these demo accounts. It runs only in debug mode on a database with no users. Use it only for local development.

Sign in as Tara, open **Friday design review**, and reply to Arjun. Sign in as `arjun` in a private browser window to read the reply. Refresh the inbox to see new deliveries.

### Run on Linux or macOS

```sh
git clone https://github.com/Chethanpb/GOMAIL.git
cd GOMAIL
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python manage.py migrate
python manage.py runserver
```

## What you can do

- Sign in with a username or full address. Change your display name, signature, and password.
- Compose plain-text messages with To, Cc and Bcc. Use commas or semicolons between recipients. A message can reach up to 30 different accounts.
- Save drafts, reopen them, and reply, reply all, or forward. Text autosaves after a pause. Use **Save draft** or **Send** to save attachment changes.
- Attach up to five files totaling 10 MB. A forward includes the original files. Replies stay in the original conversation.
- Search by sender, recipient, subject or body. Filter by unread status or attachments. Search covers delivered mail outside Trash. Drafts have their own folder.
- Star and label individual messages. Select up to 25 messages on one page for bulk read, unread, archive, restore or trash actions as available in that folder.
- Use `/` to focus search or `C` to compose while outside a text field. On small screens, open the menu to switch folders.

## Where to change a feature

| Feature | Starting point |
| --- | --- |
| Registration, sign-in and profiles | [accounts/forms.py](accounts/forms.py), [accounts/views.py](accounts/views.py) |
| Tables and relationships | [mail/models.py](mail/models.py) |
| Compose, autosave and send requests | [mail/views/compose.py](mail/views/compose.py) |
| Draft versions, replies and forwarding | [mail/services/compose.py](mail/services/compose.py) |
| Recipient validation and deduplication | [mail/services/recipients.py](mail/services/recipients.py) |
| Mailbox delivery | [mail/services/delivery.py](mail/services/delivery.py) |
| File limits and access | [mail/services/attachments.py](mail/services/attachments.py) |
| Inbox, search, filters and conversations | [mail/queries.py](mail/queries.py) |
| Folder moves, labels and deletion | [mail/services/actions.py](mail/services/actions.py) |
| Web pages | [templates/mail](templates/mail), [templates/accounts](templates/accounts) |
| Styles and browser behavior | [static](static) |
| Tests | [accounts/tests.py](accounts/tests.py), [mail/tests](mail/tests), [browser_checks.py](browser_checks.py) |

### Follow a message through the code

1. The editor posts a draft ID and version to `mail.views.compose.submit`. The server gets the sender from the signed-in session.
2. `save_draft` writes the text and explicit file changes. A version check prevents a stale tab from overwriting another edit.
3. `deliver` locks the draft and validates every recipient. If any address fails, the draft stays available and nobody receives a partial delivery.
4. A single transaction creates an author copy in Sent and a recipient copy in each Inbox. These rows point to the same message. Folder, read status, stars and labels belong to each copy.
5. Opening a conversation checks the signed-in user's copies. Deleting a copy permanently removes that user's access. The message and its files are deleted when the last copy is gone.

## Tests

Run these commands with the virtual environment active. In PowerShell you can also replace `python` with `.\.venv\Scripts\python.exe`.

```sh
python manage.py check
python manage.py makemigrations --check --dry-run
python manage.py test -v 2
```

For the optional Chromium tests, install the browser dependencies separately.

```sh
python -m pip install -r requirements-browser.txt
python -m playwright install chromium
python manage.py test browser_checks -v 2
```

The browser tests use a temporary test database. They cover desktop autosave, attachment delivery, starring, mobile navigation and replying.

## Configuration

Set environment variables in the shell or hosting environment before starting Django. See [config/settings.py](config/settings.py).

| Variable | Local default | Purpose |
| --- | --- | --- |
| `GOMAIL_DOMAIN` | `gomail.test` | Address suffix for internal mail. Set it before creating users. Changing it does not enable internet mail. |
| `GOMAIL_TIME_ZONE` | `Asia/Kolkata` | Display time zone |
| `GOMAIL_DB` | `db.sqlite3` | Local SQLite file |
| `GOMAIL_DEBUG` | `1` | Set to `0` outside local development |
| `GOMAIL_SECRET_KEY` | Generated locally | Required with debug disabled |
| `GOMAIL_HOSTS` | Loopback hosts | Comma-separated hostnames |

For MySQL, run `python -m pip install -r requirements-mysql.txt` and set `MYSQL_DATABASE`, `MYSQL_USER` and `MYSQL_PASSWORD`. Optional `MYSQL_HOST` and `MYSQL_PORT` default to `127.0.0.1` and `3306`. Create the empty database with the `utf8mb4` character set, then run migrations against it. Changing the database setting does not move existing data.

## Deployment considerations

The defaults target local development. Before opening registration on a public host, configure HTTPS, a production application server, static-file serving, upload size limits, login throttling, backups and an attachment scanning policy. Run `python manage.py check --deploy` with the production settings. This version stores message text and file bytes in the database and has no end-to-end encryption. Move attachment storage behind the existing access checks if mailbox volume grows.
