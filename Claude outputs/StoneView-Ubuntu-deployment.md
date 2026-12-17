# Deploying StoneView on an Ubuntu server

MJG Stone website — Django 5.2, HTTP-only first pass.

Written for the install at `/home/MJGDev/production/StoneView` on `MJG-AE-SVR002`, running as the
`MJGDev` user. TLS is deliberately out of scope for this pass; see **Appendix A** for switching it on.

---

## 0. How this project differs from a standard Django deploy

Five things change the usual recipe. Worth reading before you start.

- **No relational database inside Django.** `DATABASES = {}`, and `django.contrib.admin`, `auth` and
  `sessions` are not in `INSTALLED_APPS`. There is **no `migrate`, no `createsuperuser`, and no admin
  site to lock down**. Data lives in MongoDB (`pymongo`) and PostgreSQL (`psycopg`), reached directly.
- **The data stores are not on this server.** MongoDB, PostgreSQL and SharePoint are all external and
  configured from `.env`. This box runs the web tier only.
- **A catch-all URL route.** `urls.py` ends with `re_path(r"^.*$", views.nice_try)`, which records every
  unmatched address as an incident in the Mongo `security` database. If nginx doesn't serve `/static/`
  itself, every missing CSS or JS file becomes a logged security incident.
- **`.env` and `Certificates/` are gitignored** (`.gitignore` lines 157 and 9). Neither arrives with
  `git clone` — both have to be copied across by hand.
- **`.env` has to sit at the repo root.** `settings.py` resolves it as `BASE_DIR.parent / ".env"`, and
  `load_dotenv()` fails **silently** when the file isn't there. A missing `.env` and an incomplete one
  both surface as the same `KeyError` at import.

---

## 1. Required code changes

`settings.py` ships with development defaults. Make these locally, commit, then deploy.

### 1.1 Replace lines 29–34

```python
SECRET_KEY = os.environ["DJANGO_SECRET_KEY"]
DEBUG = os.environ.get("DJANGO_DEBUG", "0") == "1"
ALLOWED_HOSTS = [h.strip() for h in os.environ["DJANGO_ALLOWED_HOSTS"].split(",") if h.strip()]
```

### 1.2 Add near the static files section

```python
STATICFILES_DIRS = [BASE_DIR / "staticfiles"]

# Flip to 1 in .env once TLS is actually serving (Appendix A)
HTTPS_ENABLED = os.environ.get("DJANGO_HTTPS", "0") == "1"

# Keep this regardless of HTTPS_ENABLED. nginx reports the real scheme, and
# security_token.py sets the sign-in cookie with secure=request.is_secure(),
# so this has to be accurate in both directions.
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")

SECURE_SSL_REDIRECT = HTTPS_ENABLED
CSRF_COOKIE_SECURE = HTTPS_ENABLED
SECURE_HSTS_SECONDS = int(os.environ.get("DJANGO_HSTS_SECONDS", "300")) if HTTPS_ENABLED else 0
SECURE_HSTS_INCLUDE_SUBDOMAINS = HTTPS_ENABLED and os.environ.get("DJANGO_HSTS_SUBDOMAINS", "0") == "1"

scheme = "https" if HTTPS_ENABLED else "http"
CSRF_TRUSTED_ORIGINS = [f"{scheme}://{h}" for h in ALLOWED_HOSTS]
```

Both of the toggled settings will break an HTTP-only deploy if hard-coded to `True`:

| Setting | What goes wrong over plain HTTP |
| --- | --- |
| `SECURE_SSL_REDIRECT = True` | Django 301s everything to `https://`, nothing listens on 443, no page loads at all |
| `CSRF_COOKIE_SECURE = True` | The browser won't store or send a `Secure` cookie, so `csrftoken` never comes back and every POST fails CSRF — the homepage still renders, only forms break |

`SECURE_SSL_REDIRECT` is also only ever safe *because* `SECURE_PROXY_SSL_HEADER` is set. Without it,
Django sees proxied requests as HTTP, redirects to HTTPS, nginx forwards back as HTTP, and the site dies
in an infinite redirect loop. The two settings travel together.

### 1.3 Generate a fresh secret key

Don't reuse the committed one — it's in git history.

```bash
python3 -c "import secrets; print(secrets.token_urlsafe(64))"
```

### 1.4 Add gunicorn to `requirements.txt`

It isn't there yet.

```
gunicorn==23.0.0
```

---

## 2. Prepare the server

```bash
sudo apt update && sudo apt upgrade -y
sudo apt install -y python3 python3-venv python3-pip nginx git
```

Ubuntu 24.04 ships Python 3.12; the project needs 3.10+, so system Python is fine. (The dev machine runs
3.14 — nothing in `requirements.txt` depends on that.)

`psycopg[binary]`, `pillow` and `reportlab` all install from wheels, so `libpq-dev` and image headers
aren't needed. If a wheel is ever missing for your architecture:

```bash
sudo apt install -y build-essential python3-dev libpq-dev libjpeg-dev zlib1g-dev
```

---

## 3. Directory layout

The nested `StoneView/StoneView/` matters, because `settings.py` resolves `.env` relative to itself.

```
/home/MJGDev/production/StoneView/        <- repo root; .env lives HERE
├── .env
├── requirements.txt
├── .venv/
├── scripts/
└── StoneView/                            <- run manage.py and gunicorn from here
    ├── manage.py
    ├── staticfiles/                      <- all images, css and js; in git, served by nginx
    ├── Certificates/                     <- unused in this pass
    ├── StoneView/                        <- settings.py, wsgi.py
    └── website/
```

`BASE_DIR` works out to `/home/MJGDev/production/StoneView/StoneView`, so
`load_dotenv(BASE_DIR.parent / ".env")` looks for `/home/MJGDev/production/StoneView/.env`.

---

## 4. Virtualenv and dependencies

```bash
cd /home/MJGDev/production/StoneView
python3 -m venv .venv
.venv/bin/pip install --upgrade pip
.venv/bin/pip install -r requirements.txt
```

---

## 5. Environment file

`.env` is gitignored, so `git pull` will never bring it. Copy it from the dev machine:

```bash
scp .env MJGDev@MJG-AE-SVR002:/home/MJGDev/production/StoneView/.env
```

Then lock it down and add the new variables:

```bash
chmod 600 /home/MJGDev/production/StoneView/.env
```

```
DJANGO_SECRET_KEY=<the key from 1.3>
DJANGO_DEBUG=0
DJANGO_HTTPS=0
DJANGO_ALLOWED_HOSTS=yourdomain.com.au,www.yourdomain.com.au
```

Hostnames only in `DJANGO_ALLOWED_HOSTS` — no scheme, no trailing slash, no port. Add the server's IP to
the same comma-separated list if you're testing before DNS is pointed at the box.

### 5.1 Check the whole set at once

Fourteen variables are read with `os.environ[...]`, so any one missing stops the app at import. Don't walk
down them one traceback at a time:

```bash
cd /home/MJGDev/production/StoneView
for v in DJANGO_SECRET_KEY DJANGO_ALLOWED_HOSTS PGHOST PGDATABASE PGUSER PGPASSWORD \
         JWT_SECRET_KEY MONGOHOST MONGOUSER MONGOPASSWORD \
         SHAREPOINT_URL TENANT_ID CLIENT_ID SECRET_VALUE; do
  grep -q "^[[:space:]]*$v[[:space:]]*=" .env || echo "MISSING: $v"
done
```

Everything else in `settings.py` (`PGPORT`, `MONGOPORT`, `MONGOAUTH`, `MONGODATABASE`,
`MONGOQUOTESDATABASE`, `MONGOSECURITYDATABASE`, `SHAREPOINT_LIBRARY`, `SHAREPOINT_QUOTE_FOLDER`,
`SHAREPOINT_GENERATED_QUOTES_FOLDER`, `JWT_ALGORITHM`, `TOKEN_IDLE_MINUTES`, `TOKEN_MAX_MINUTES`) uses
`.get()` with a default and won't block startup — but check they match the real environment before go-live.

### 5.2 Outside the code

- MongoDB and PostgreSQL have to accept connections from this server's IP — add it to the Atlas /
  Postgres allow-list.
- The Entra app registration needs Graph `Sites.ReadWrite.All` (or `Sites.Selected` with write). Not
  per-host, so nothing changes.

---

## 6. Static files

Nothing to run. All images, CSS and JavaScript are kept in `StoneView/staticfiles/`, which comes with
the repository and is the folder nginx serves at `/static/`. There is no `STATIC_ROOT` and no
`collectstatic` step. No `migrate` step follows.

Confirm settings load cleanly:

```bash
../.venv/bin/python manage.py check --deploy
```

With `DJANGO_HTTPS=0` you'll get warnings about HSTS, SSL redirect and cookie flags. All expected; they
clear when you flip the toggle in Appendix A.

What this check does **not** do is open a connection. With no ORM there's nothing for Django to dial, so a
wrong `MONGOHOST` or an unreachable Postgres still passes clean here — that only surfaces at step 7, or on
the first page load that touches Mongo.

---

## 7. Smoke test before systemd

```bash
cd /home/MJGDev/production/StoneView/StoneView
../.venv/bin/gunicorn --bind 127.0.0.1:8001 StoneView.wsgi:application
```

From another shell, `curl -I http://127.0.0.1:8001/` should return 200. If gunicorn exits immediately, the
traceback is almost always a missing `.env` key or an unreachable Mongo/Postgres host.

Don't be fooled by the catch-all route: a nonsense path also returns 200, with the Nice Try page. That's
the app working.

---

## 8. Gunicorn under systemd

### 8.1 `/etc/systemd/system/stoneview.socket`

```ini
[Unit]
Description=StoneView gunicorn socket

[Socket]
ListenStream=/run/stoneview/gunicorn.sock
SocketUser=www-data
SocketMode=0660

[Install]
WantedBy=sockets.target
```

### 8.2 `/etc/systemd/system/stoneview.service`

```ini
[Unit]
Description=StoneView Django site (gunicorn)
Requires=stoneview.socket
After=network-online.target

[Service]
User=MJGDev
Group=www-data
WorkingDirectory=/home/MJGDev/production/StoneView/StoneView
RuntimeDirectory=stoneview
ExecStart=/home/MJGDev/production/StoneView/.venv/bin/gunicorn \
    --workers 3 \
    --threads 2 \
    --timeout 120 \
    --access-logfile - \
    --error-logfile - \
    --bind unix:/run/stoneview/gunicorn.sock \
    StoneView.wsgi:application
ExecReload=/bin/kill -s HUP $MAINPID
Restart=on-failure
RestartSec=5s

NoNewPrivileges=true
PrivateTmp=true
PrivateDevices=true
ProtectSystem=strict
ProtectHome=false
ReadWritePaths=/home/MJGDev/production/StoneView

[Install]
WantedBy=multi-user.target
```

Four things about that unit:

- **`ProtectHome=false` is mandatory here.** The project lives under `/home`. With `ProtectHome=true`,
  systemd hides `/home` from the service, gunicorn can't read its own code, and the unit fails at startup
  with an error that looks nothing like a permissions problem. Only set it `true` if the project moves
  outside `/home`.
- **No `EnvironmentFile=`.** `settings.py` calls `load_dotenv()` itself, so the app reads `.env` directly.
  Adding it here as well gives you two copies of the config to keep in sync.
- **`--timeout 120`, not the 30s default.** Submitting a quote uploads attachments to SharePoint, and
  `quote_pdf` builds a PDF with reportlab. Both can exceed 30s on a slow link.
- **3 workers suits a 2-vCPU box** (`2 × cores + 1`). Scale with core count, not traffic.

### 8.3 Start it

```bash
sudo systemctl daemon-reload
sudo systemctl enable --now stoneview.socket
sudo systemctl start stoneview.service
sudo systemctl status stoneview.service
```

---

## 9. nginx (HTTP only)

`/etc/nginx/sites-available/stoneview`:

```nginx
server {
    listen 80;
    listen [::]:80;
    server_name yourdomain.com.au www.yourdomain.com.au;

    # The quote form allows 5 files at 10 MB each
    client_max_body_size 60M;

    access_log /var/log/nginx/stoneview.access.log;
    error_log  /var/log/nginx/stoneview.error.log;

    # Serve these here, or every miss is logged as a security incident by the
    # catch-all route in urls.py. Note: alias, NOT root — root would expose
    # the whole project tree, Certificates/ included.
    location /static/ {
        alias /home/MJGDev/production/StoneView/StoneView/staticfiles/;
        expires 30d;
        access_log off;
    }

    location / {
        proxy_pass http://unix:/run/stoneview/gunicorn.sock;
        proxy_set_header Host              $host;
        proxy_set_header X-Real-IP         $remote_addr;
        proxy_set_header X-Forwarded-For   $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_redirect off;
        proxy_read_timeout 120s;
    }
}
```

```bash
sudo ln -s /etc/nginx/sites-available/stoneview /etc/nginx/sites-enabled/
sudo rm -f /etc/nginx/sites-enabled/default
sudo nginx -t && sudo systemctl reload nginx
```

`X-Forwarded-Proto` is what makes `SECURE_PROXY_SSL_HEADER` work. It reports `http` honestly today and
`https` correctly once TLS is on, with nothing to remember to add later. Don't drop it.

---

## 10. Firewall

```bash
sudo ufw allow OpenSSH
sudo ufw allow 'Nginx Full'
sudo ufw enable
```

`Nginx Full` opens 80 and 443, so there's nothing to change when TLS arrives. Gunicorn is on a unix
socket, so there's no app port to expose — check 8001 isn't left open from the smoke test.

---

## 11. Verify

- `curl -I http://yourdomain.com.au/` → 200
- `curl -I http://yourdomain.com.au/static/css/style.css` → 200, served by nginx
- `/kitchens/` and `/bathrooms/` render — confirms MongoDB
- Sign in — confirms PostgreSQL and the JWT path. The `mjg_customer` cookie will be `HttpOnly` but **not**
  `Secure`; that's correct over HTTP and is the main reason this pass isn't for real customers
- Submit a quote with an attachment; it should land in SharePoint under
  `AI Works/Website-Quote-Requests/<email>/` — confirms Graph. A saved request with `upload_failed: true`
  means Django is fine but Graph isn't
- A nonsense URL returns Nice Try and writes an `incidents` document to the `security` database

### Security caveat for this pass

Over HTTP the `mjg_customer` JWT travels in cleartext, and anyone on the network path can lift a signed-in
customer's token and replay it until it expires. Quote submissions carry names, phone numbers and emails
in the clear too. Fine for testing against the box; don't point real customers at it. Get TLS on before
go-live, not as a follow-up.

---

## 12. Redeploying a change

```bash
cd /home/MJGDev/production/StoneView
git pull
.venv/bin/pip install -r requirements.txt
sudo systemctl restart stoneview.service
```

No migrations, ever. A template or Python change needs the restart; a change under `staticfiles/` is live
as soon as it is pulled.

---

## 13. Logs and the failures you'll actually hit

```bash
journalctl -u stoneview -f                      # app + gunicorn
tail -f /var/log/nginx/stoneview.error.log      # nginx
```

| Symptom | Usual cause |
| --- | --- |
| 502 from nginx | gunicorn is down — `journalctl -u stoneview -n 50`; nearly always a missing `.env` key or an unreachable Mongo/Postgres |
| Service fails instantly, no Python traceback | `ProtectHome=true` with the project under `/home` |
| `KeyError: '<SOMETHING>'` at startup | that variable is missing from `.env`, or `.env` isn't at the repo root (§5.1) |
| 400 Bad Request on every page | the hostname isn't in `DJANGO_ALLOWED_HOSTS` |
| Homepage loads, every form fails CSRF | `CSRF_COOKIE_SECURE` is `True` while serving HTTP, or `CSRF_TRUSTED_ORIGINS` has the wrong scheme |
| Browser can't connect at all, no nginx log | `SECURE_SSL_REDIRECT` is `True` with no TLS listener |
| Static files 404 | the nginx `alias` path/trailing slash is wrong, or the file is not in `staticfiles/` |
| Flood of incidents in the `security` DB | static requests reaching Django instead of nginx |
| `upload_failed: true` on saved quotes | Graph credentials or SharePoint permissions |

---

## 14. Optional: the Instagram script

`scripts/instagramer.py` uses instaloader and is nothing to do with the web app. If it should run on a
schedule, a systemd timer is tidier than cron — same service user, logs to journalctl. Give it its own
unit; don't fold it into the web service.

---

## Appendix A — switching HTTPS on for www.mjgstone.com.au

**How it fits together.** Port 443 on this server belongs to `stoneworks.mjgstone.com.au`, which is not
served by nginx, so nginx cannot listen there. This site listens on **8443** instead, and a Cloudflare
Origin Rule sends `www.mjgstone.com.au` to that port. Visitors only ever see
`https://www.mjgstone.com.au`; stoneworks is not touched.

```
visitor ──https :443──> Cloudflare ──https :8443──> nginx ──> gunicorn socket ──> Django
```

The certificate in `StoneView/Certificates/` is a **Cloudflare Origin CA** pair for `mjgstone.com.au`
and `*.mjgstone.com.au`, valid to October 2041. Only Cloudflare trusts it, so the DNS records must be
proxied (orange cloud). The nginx site is in the repository at `StoneView/deploy/stoneview.nginx.conf`.

Do the steps in this order. Nothing changes for visitors until step 5.

### A.1 Put the certificate where only root can read the key

The pair lives outside the project folder, in the system's certificate directories. The Django process
runs as `MJGDev` and cannot read `/etc/ssl/private`, so a compromise of the website does not hand over
the private key, and the key does not travel with a backup or copy of the project. nginx's master runs
as root and reads it before dropping to `www-data`.

Copy `OriginCertificate.pem` and `PrivateKey.key` to the server (they are in `.gitignore`, so they do
not arrive with `git pull`), then from the folder they are in:

```bash
sudo install -o root -g root -m 600 PrivateKey.key /etc/ssl/private/mjgstone-origin.key
sudo install -o root -g root -m 644 OriginCertificate.pem /etc/ssl/certs/mjgstone-origin.pem
```

Check that the two belong together; the fingerprints must be identical:

```bash
openssl x509 -in /etc/ssl/certs/mjgstone-origin.pem -noout -pubkey | openssl sha256
sudo openssl pkey -in /etc/ssl/private/mjgstone-origin.key -pubout | openssl sha256
```

Once nginx is serving from these paths (A.2), remove the copy that was uploaded:
`shred -u PrivateKey.key`. Leave alone any copy that stoneworks reads.

### A.2 Install the nginx site

```bash
sudo cp /home/MJGDev/production/StoneView/StoneView/deploy/stoneview.nginx.conf /etc/nginx/sites-available/stoneview
sudo ln -sf /etc/nginx/sites-available/stoneview /etc/nginx/sites-enabled/stoneview
sudo nginx -t && sudo systemctl reload nginx
```

This replaces the HTTP-only site from section 9. If `nginx -t` complains about `ssl_reject_handshake`,
the nginx is older than 1.19.4: delete the first `server { ... }` block in the file and try again.

### A.3 Open port 8443 to Cloudflare only

Opening it to Cloudflare's ranges alone means nobody can reach the site around Cloudflare. The list is
<https://www.cloudflare.com/ips/>:

```bash
for range in $(curl -s https://www.cloudflare.com/ips-v4; echo; curl -s https://www.cloudflare.com/ips-v6); do
    sudo ufw allow proto tcp from "$range" to any port 8443 comment 'Cloudflare to StoneView'
done
sudo ufw status | grep 8443
```

If the server sits behind a cloud firewall as well (an Azure network security group, for example), add
an inbound rule for TCP 8443 there too, from the same ranges.

Check from the server itself that nginx answers with the right certificate:

```bash
curl -sk --resolve www.mjgstone.com.au:8443:127.0.0.1 https://www.mjgstone.com.au:8443/ -o /dev/null -w '%{http_code}\n'
```

`200` is what you want (a `301` to `https://` means `DJANGO_HTTPS` is already 1 and the forwarded
scheme is not arriving).

### A.4 Turn Django's HTTPS settings on

In `.env`:

```
DJANGO_HTTPS=1
```

```bash
sudo systemctl restart stoneview
```

This turns on the redirect to HTTPS, the `Secure` flag on cookies and a five-minute HSTS header.

### A.5 Cloudflare

In the Cloudflare dashboard for `mjgstone.com.au`:

1. **DNS** — `www` and the bare domain point at this server and are **Proxied** (orange cloud).
2. **SSL/TLS → Overview** — encryption mode **Full (strict)**. With "Flexible", Cloudflare would talk
   to the server over plain HTTP on port 80 and never reach this site.
3. **Rules → Origin Rules → Create rule**
   - When incoming requests match: *Hostname* is in `www.mjgstone.com.au`, `mjgstone.com.au`
   - Then: *Destination Port* → **Rewrite to** `8443`

   The rule must name only these two hosts. `stoneworks.mjgstone.com.au` stays on 443.
4. **SSL/TLS → Edge Certificates** — turn on **Always Use HTTPS**, so `http://` visitors are redirected
   by Cloudflare. Nothing on the server needs to listen on port 80 for this site.

### A.6 Verify

- `https://www.mjgstone.com.au` opens with a padlock; `https://mjgstone.com.au` lands on the `www`
  address; `http://www.mjgstone.com.au` is redirected to `https://`.
- Sign in: the `mjg_customer` cookie is now `Secure`.
- `https://stoneworks.mjgstone.com.au` still works exactly as before.
- **Open one nonsense address, then look at the newest document in `security.incidents`. Its `ip` must
  be your own public address** (compare with a "what is my IP" page). If it is a Cloudflare address
  (`172.64.x.x`, `104.16.x.x`, `162.158.x.x` ...) the `real_ip` lines in the nginx site are not taking
  effect, and the culprit blocking would shut out Cloudflare, and every visitor with it. Fix that
  before anything else; `python manage.py unblock_ip` lists and clears wrong blocks.

### A.7 Afterwards: HSTS

HSTS tells browsers to refuse plain HTTP for the site, and it cannot be taken back from a browser that
has already seen it. It starts at five minutes. After a week or so without trouble, raise it in `.env`
and restart:

```
DJANGO_HSTS_SECONDS=31536000
```

`DJANGO_HSTS_SUBDOMAINS=1` extends it to **every** name under `mjgstone.com.au`, on any server. Leave
it off unless every one of them (webmail, anything legacy) is served over HTTPS. Leave
`SECURE_HSTS_PRELOAD` off altogether: preloading is effectively irreversible.

### To go back

Set `DJANGO_HTTPS=0`, restart `stoneview`, and disable the Origin Rule in Cloudflare.

---

## Appendix B — loose ends in the codebase

Worth knowing before this is public:

- The `manage-gallery` routes are commented out in `urls.py`, so the gallery editor isn't reachable. The
  README notes it has no server-side authentication — leave it commented until it does.
- The 5-file / 10 MB limit on the quote form is enforced only in the browser. `client_max_body_size` is
  the only server-side limit.
- Sign-in is server-side via `security_token.py`, but `README.md` still describes it as a front-end demo
  and documents only the Mongo variables — the Postgres and JWT ones aren't listed. Worth updating.
- The old hard-coded `SECRET_KEY` is in git history. Rotating it via `.env` is step 1.3; purging history
  is separate work.
