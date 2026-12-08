"""Uploads files to the MJG Stone SharePoint site through Microsoft Graph.

Authentication is app-only (client credentials), so the app registration needs
the Graph application permission Sites.ReadWrite.All (or Sites.Selected with
write access to the site).
"""

import re
import time
from functools import lru_cache
from urllib.parse import quote, urlparse

import requests
from django.conf import settings

GRAPH = "https://graph.microsoft.com/v1.0"
TIMEOUT = 30

_token = {"value": None, "expires_at": 0}


def _get_token():
    # Reuse the token until a minute before it expires
    if _token["value"] and time.time() < _token["expires_at"] - 60:
        return _token["value"]
    response = requests.post(
        f"https://login.microsoftonline.com/{settings.SHAREPOINT_TENANT_ID}/oauth2/v2.0/token",
        data={
            "grant_type": "client_credentials",
            "client_id": settings.SHAREPOINT_CLIENT_ID,
            "client_secret": settings.SHAREPOINT_CLIENT_SECRET,
            "scope": "https://graph.microsoft.com/.default",
        },
        timeout=TIMEOUT,
    )
    response.raise_for_status()
    payload = response.json()
    _token["value"] = payload["access_token"]
    _token["expires_at"] = time.time() + int(payload.get("expires_in", 3600))
    return _token["value"]


def _headers():
    return {"Authorization": f"Bearer {_get_token()}"}


@lru_cache(maxsize=1)
def _get_drive_id():
    """Finds the document library (settings.SHAREPOINT_LIBRARY) on the site."""
    site_url = urlparse(settings.SHAREPOINT_URL)
    site_path = site_url.path.strip("/")
    site_ref = f"{site_url.netloc}:/{site_path}" if site_path else site_url.netloc

    response = requests.get(f"{GRAPH}/sites/{site_ref}", headers=_headers(), timeout=TIMEOUT)
    response.raise_for_status()
    site_id = response.json()["id"]

    response = requests.get(f"{GRAPH}/sites/{site_id}/drives", headers=_headers(), timeout=TIMEOUT)
    response.raise_for_status()
    for drive in response.json()["value"]:
        if drive["name"].lower() == settings.SHAREPOINT_LIBRARY.lower():
            return drive["id"]
    raise LookupError(f"SharePoint library '{settings.SHAREPOINT_LIBRARY}' was not found")


def _safe_name(name, fallback):
    """Removes the characters SharePoint does not allow in file and folder names."""
    name = re.sub(r'["*:<>?/\\|#%~]', "_", name or "").strip(" .")
    return name or fallback


def _ensure_folder(drive_id, parent_path, name):
    """Creates the folder if it does not exist yet."""
    response = requests.post(
        f"{GRAPH}/drives/{drive_id}/root:/{quote(parent_path)}:/children",
        headers=_headers(),
        json={"name": name, "folder": {}, "@microsoft.graph.conflictBehavior": "fail"},
        timeout=TIMEOUT,
    )
    # 409 means the folder is already there
    if response.status_code != 409:
        response.raise_for_status()


def upload_quote_files(email, files):
    """Uploads the files into <quote folder>/<customer email>/ and returns their SharePoint links."""
    drive_id = _get_drive_id()
    folder = _safe_name(email.strip().lower(), "unknown-email")
    _ensure_folder(drive_id, settings.SHAREPOINT_QUOTE_FOLDER, folder)

    links = []
    for file in files:
        path = f"{settings.SHAREPOINT_QUOTE_FOLDER}/{folder}/{_safe_name(file.name, 'upload')}"
        response = requests.put(
            f"{GRAPH}/drives/{drive_id}/root:/{quote(path)}:/content",
            params={"@microsoft.graph.conflictBehavior": "rename"},
            headers={**_headers(), "Content-Type": file.content_type or "application/octet-stream"},
            data=file.read(),
            timeout=120,
        )
        response.raise_for_status()
        links.append(response.json()["webUrl"])
    return links


# Generated quote PDFs are named <quote name>_<quote id>_rev<revision>.pdf
# The signed copy of an accepted quote is saved beside it with this prefix
APPROVED_PREFIX = "approved-"
_QUOTE_FILE = re.compile(r"_(\d+)_rev(\d+)\.pdf$", re.IGNORECASE)


def _children(drive_id, path):
    """Lists a folder's items; an absent folder is treated as empty."""
    items = []
    url = f"{GRAPH}/drives/{drive_id}/root:/{quote(path)}:/children"
    params = {"$top": 200, "$select": "id,name,folder,file"}
    while url:
        response = requests.get(url, headers=_headers(), params=params, timeout=TIMEOUT)
        if response.status_code == 404:
            return []
        response.raise_for_status()
        payload = response.json()
        items.extend(payload["value"])
        # The next-page link already carries the query
        url, params = payload.get("@odata.nextLink"), None
    return items


def list_generated_quotes(customer_id):
    """Finds the customer's quote PDFs.

    Returns {quote_id: {revision: {"id", "name", "folder", "approved"}}}, where
    approved is the signed copy ("approved-<name>") once the quote is accepted.
    """
    drive_id = _get_drive_id()
    root = settings.SHAREPOINT_GENERATED_QUOTES_FOLDER
    # The folder is "<customer name> - <customer id>"; only the id is relied on
    suffix = f" - {customer_id}"
    found = {}
    for folder in _children(drive_id, root):
        if "folder" not in folder or not folder["name"].endswith(suffix):
            continue
        path = f"{root}/{folder['name']}"
        files = {item["name"].lower(): item for item in _children(drive_id, path) if "file" in item}
        for item in files.values():
            name = item["name"]
            match = _QUOTE_FILE.search(name)
            if not match or name.lower().startswith(APPROVED_PREFIX):
                continue
            approved = files.get((APPROVED_PREFIX + name).lower())
            quote_id, revision = int(match.group(1)), int(match.group(2))
            found.setdefault(quote_id, {})[revision] = {
                "id": item["id"],
                "name": name,
                "folder": path,
                "approved": {"id": approved["id"], "name": approved["name"]} if approved else None,
            }
    return found


def upload_approved_quote(pdf, content):
    """Saves the signed copy next to the quote as "approved-<name>". Never overwrites one.

    Returns its location relative to the generated-quotes folder: "<customer folder>/approved-<name>".
    """
    path = f"{pdf['folder']}/{APPROVED_PREFIX}{pdf['name']}"
    response = requests.put(
        f"{GRAPH}/drives/{_get_drive_id()}/root:/{quote(path)}:/content",
        params={"@microsoft.graph.conflictBehavior": "fail"},
        headers={**_headers(), "Content-Type": "application/pdf"},
        data=content,
        timeout=120,
    )
    response.raise_for_status()
    return approved_location(pdf, response.json()["name"])


def approved_location(pdf, approved_name):
    """The signed copy's path relative to the generated-quotes folder, the form the quote documents use."""
    customer_folder = pdf["folder"][len(settings.SHAREPOINT_GENERATED_QUOTES_FOLDER):].strip("/")
    return f"{customer_folder}/{approved_name}"


def open_file(item_id):
    """Starts downloading a file; the caller streams and closes the response."""
    response = requests.get(
        f"{GRAPH}/drives/{_get_drive_id()}/items/{item_id}/content",
        headers=_headers(),
        stream=True,
        timeout=120,
    )
    response.raise_for_status()
    return response
