# StoneView

Website for **MJG Stone**, a Gold Coast manufacturer and supplier of marble, granite, porcelain and engineered quartz benchtops. It is a Django project that serves the marketing site and stores quote requests in MongoDB.

> Work in progress. The homepage and the quote request flow are connected to the back end. Sign-in, the customer area and the admin area are front-end demos only.

## Tech stack

| Layer | Used |
| --- | --- |
| Back end | Python, Django 5.2 |
| Database | MongoDB through `pymongo` (the Django ORM is not used, `DATABASES = {}`) |
| File storage | SharePoint through the Microsoft Graph API (`requests`) |
| Front end | Django templates, plain CSS and JavaScript (no build step) |
| Config | `python-dotenv`, reading a `.env` file at the repository root |

`bcrypt` and `pyjwt` are in `requirements.txt` for the planned authentication work. Nothing imports them yet.

## Project structure

```
StoneView/
├── requirements.txt
├── .env                      # not committed, see "Environment variables"
└── StoneView/
    ├── manage.py
    ├── StoneView/            # project package
    │   ├── settings.py       # settings and MongoDB connection values
    │   ├── urls.py           # URL routes
    │   ├── asgi.py
    │   └── wsgi.py
    └── website/              # the only app
        ├── views.py          # page views and the request_quote view
        ├── handlers.py       # reads request data
        ├── services.py       # business logic
        ├── mappers.py        # MongoDB reads and writes
        ├── mongo.py          # cached MongoClient and collection helper
        ├── sharepoint.py     # uploads quote attachments to SharePoint
        ├── templates/        # homepage, signin, customer, admin
        └── static/           # css, js, images
```

### Request flow

A request passes through four layers, each with one job:

```
views.py  →  handlers.py  →  services.py  →  mappers.py  →  MongoDB
(HTTP)       (read form)     (logic)         (queries)
```

- **View**: accepts the HTTP request and returns a page or a redirect.
- **Handler**: pulls the fields out of the request.
- **Service**: applies the logic, such as uploading attachments to SharePoint and adding a timestamp.
- **Mapper**: the only layer that talks to MongoDB.

## Getting started

### Prerequisites

- Python 3.10 or newer
- A running MongoDB server with a user that can authenticate
- A Microsoft Entra app registration with the Graph application permission `Sites.ReadWrite.All` (or `Sites.Selected` with write access to the site)

### Setup

```bash
git clone <repository-url>
cd StoneView

python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

Create a `.env` file at the repository root (next to `requirements.txt`), then start the server:

```bash
cd StoneView
python manage.py runserver
```

The site is served at http://127.0.0.1:8000/. No migrations are needed because there is no relational database.

### Environment variables

| Variable | Required | Default | Purpose |
| --- | --- | --- | --- |
| `MONGOHOST` | yes | | MongoDB host |
| `MONGOUSER` | yes | | MongoDB user name |
| `MONGOPASSWORD` | yes | | MongoDB password |
| `MONGOPORT` | no | `27017` | MongoDB port |
| `MONGOAUTH` | no | `admin` | Authentication database |
| `MONGODATABASE` | no | `stoneview` | Database that holds the site data |
| `SHAREPOINT_URL` | yes | | SharePoint site, for example `https://mjgstone.sharepoint.com` |
| `TENANT_ID` | yes | | Microsoft Entra tenant ID |
| `CLIENT_ID` | yes | | App registration (client) ID |
| `SECRET_VALUE` | yes | | App registration client secret |
| `SHAREPOINT_LIBRARY` | no | `AI Works` | Document library that holds the quote files |
| `SHAREPOINT_QUOTE_FOLDER` | no | `Website-Quote-Requests` | Folder inside the library |

The server will not start if a required variable is missing.

## Routes

| URL | Name | Method | What it does |
| --- | --- | --- | --- |
| `/` | `home` | GET | Homepage |
| `/signin/` | `signin` | GET | Sign-in page (demo) |
| `/request-quote/` | `request_quote` | POST | Saves a quote request, then redirects to the homepage |

## What works today

### Homepage

A single page with these sections: hero, key facts, about, materials, kitchens and bathrooms, process, call to action, and contact with the quote form.

### Quote requests

The form on the homepage posts to `/request-quote/`. Each request is saved as one document in the `customer-quote-requests` collection:

| Field | Source |
| --- | --- |
| `name`, `phone`, `email` | Form fields |
| `project` | Project type (kitchen benchtop, bathroom vanity, and so on) |
| `material` | Preferred stone |
| `description` | The free-text message |
| `files` | List of SharePoint links to the uploaded files (empty if none) |
| `upload_failed` | `true` if files were attached but the SharePoint upload failed |
| `created_at` | Time the request was received (UTC) |

Uploaded files are stored in SharePoint at `AI Works/Website-Quote-Requests/<customer email>/`. The folder is created on the customer's first upload and reused after that. A file with a name that already exists in the folder is renamed, not overwritten. MongoDB stores only the links.

After the request is saved, the visitor is redirected to the homepage and a success pop-up is shown once.

If SharePoint cannot be reached, the quote request is still saved, `upload_failed` is set and the error is logged.

## Not built yet

- **Sign-in** is checked in the browser by `static/js/main.js`. There is no server-side authentication.
- **Customer area** (`customer.html`, `quotes.js`) shows sample quotes hard-coded in the script.
- **Admin area** (`admin.html`, `admin.js`) keeps its materials and project entries in the browser's `localStorage`.
- The customer and admin views exist in `views.py` but have no URL routes, and several links in the templates still point to static file names such as `signin.html` and `quote.html`.
- The five-file and 10 MB limits on the quote form are checked only in the browser.
- No automated tests.

## Before going to production

`settings.py` still has development values: `DEBUG = True`, a hard-coded `SECRET_KEY` and an empty `ALLOWED_HOSTS`. Move the secret key to `.env`, turn debug off and set the allowed hosts before deploying.
