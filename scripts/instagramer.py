"""Copies new images from an Instagram profile into SharePoint and records them in MongoDB.

For every image on the profile, the script looks in the MongoDB collection
stoneview.mediarecords. Only images with no record there are downloaded from
Instagram, uploaded to the SharePoint folder "AI Works / Media / Instagram" and
then added to the collection. Nothing is saved on this computer.

Setup (once):
    pip install instaloader

Run (from anywhere; connection details are read from the project's .env):
    python scripts/instagramer.py                  check every post
    python scripts/instagramer.py --recent 30      check only the 30 newest posts
    python scripts/instagramer.py --dry-run        show what would be copied, change nothing
    python scripts/instagramer.py --login YOUR_INSTAGRAM_USERNAME

Instagram often blocks or slows anonymous access to a whole profile. If the run
stops with a "login required" or "please wait" error, run it again with --login;
the password is asked for in the terminal and is not stored.

Videos are skipped.
"""

import argparse
import getpass
import os
import sys
from itertools import islice
from pathlib import Path
from urllib.parse import quote

import instaloader
import requests

# The website's own SharePoint and MongoDB helpers are reused, so the connection
# details come from the same .env and settings as the site
PROJECT = Path(__file__).resolve().parent.parent / "StoneView"
sys.path.insert(0, str(PROJECT))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "StoneView.settings")

import django  # noqa: E402

django.setup()

from website import sharepoint  # noqa: E402
from website.mongo import get_collection  # noqa: E402

PROFILE = "mjgstone"
SHAREPOINT_FOLDER = "Media/Instagram"  # inside the "AI Works" library
COLLECTION = "mediarecords"  # in the stoneview database
SOURCE = "instagram"
UPLOAD_TIMEOUT = 120


def post_images(post):
    """Returns [(file name, image URL)] for a post; a multi-photo post has several."""
    if post.typename == "GraphSidecar":
        urls = [node.display_url for node in post.get_sidecar_nodes() if not node.is_video]
    else:
        urls = [] if post.is_video else [post.url]
    # The same names the first download used: <post date>_<post code>_<n>.jpg
    return [(f"{post.date_utc:%Y-%m-%d}_{post.shortcode}_{number}.jpg", url) for number, url in enumerate(urls, start=1)]


def upload_to_sharepoint(drive_id, file_name, content):
    """Uploads the image and returns SharePoint's description of the file.

    A file of that name already in the folder is left as it is and described instead.
    """
    path = quote(f"{SHAREPOINT_FOLDER}/{file_name}")
    response = requests.put(
        f"{sharepoint.GRAPH}/drives/{drive_id}/root:/{path}:/content",
        params={"@microsoft.graph.conflictBehavior": "fail"},
        headers={**sharepoint._headers(), "Content-Type": "image/jpeg"},
        data=content,
        timeout=UPLOAD_TIMEOUT,
    )
    if response.status_code == 409:
        # Already in SharePoint but missing from MongoDB: only the record is needed
        response = requests.get(
            f"{sharepoint.GRAPH}/drives/{drive_id}/root:/{path}",
            headers=sharepoint._headers(),
            timeout=sharepoint.TIMEOUT,
        )
    response.raise_for_status()
    return response.json()


def media_record(drive_id, item, posted_on):
    """The mediarecords document for a SharePoint file."""
    return {
        "file_name": item["name"],
        "storage": "sharepoint",
        "sharepoint": {
            "item_id": item["id"],
            "drive_id": drive_id,
            "path": f"{SHAREPOINT_FOLDER}/{item['name']}",
            "web_url": item["webUrl"],
        },
        "mime_type": item.get("file", {}).get("mimeType"),
        "size": item.get("size"),
        "source": SOURCE,
        "posted_on": posted_on,
        "created_at": item["createdDateTime"],
    }


def copy_new_images(loader, profile_name, recent=None, limit=None, dry_run=False):
    """Copies the images that have no record yet. Returns (copied, already recorded)."""
    records = get_collection(COLLECTION)
    recorded = set(records.distinct("file_name", {"source": SOURCE}))
    drive_id = sharepoint._get_drive_id()
    profile = instaloader.Profile.from_username(loader.context, profile_name)
    print(f"{profile.username}: {len(recorded)} images already recorded")

    copied = skipped = 0
    for post in islice(profile.get_posts(), recent):
        for file_name, url in post_images(post):
            if file_name in recorded:
                skipped += 1
                continue
            if dry_run:
                print(f"  would copy {file_name}")
            else:
                image = loader.context.get_raw(url).content
                item = upload_to_sharepoint(drive_id, file_name, image)
                # Keyed on the SharePoint item, so a repeated run never duplicates a record
                records.update_one(
                    {"sharepoint.item_id": item["id"]},
                    {"$set": media_record(drive_id, item, f"{post.date_utc:%Y-%m-%d}")},
                    upsert=True,
                )
                print(f"  copied {file_name}")
            recorded.add(file_name)
            copied += 1
            if limit and copied >= limit:
                return copied, skipped
    return copied, skipped


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--profile", default=PROFILE, help=f"Instagram profile (default: {PROFILE})")
    parser.add_argument("--login", metavar="USERNAME", help="sign in as this Instagram user first")
    parser.add_argument("--recent", type=int, metavar="N", help="check only the N newest posts")
    parser.add_argument("--limit", type=int, metavar="N", help="stop after copying N images")
    parser.add_argument("--dry-run", action="store_true", help="list what would be copied without changing anything")
    args = parser.parse_args()

    loader = instaloader.Instaloader(quiet=True)
    try:
        if args.login:
            loader.login(args.login, getpass.getpass(f"Instagram password for {args.login}: "))
        copied, skipped = copy_new_images(loader, args.profile, args.recent, args.limit, args.dry_run)
    except instaloader.exceptions.InstaloaderException as error:
        # Blocked, rate-limited, wrong password, private or missing profile
        sys.exit(f"Instagram refused the request: {error}\nTry again later, or run with --login USERNAME.")
    except requests.HTTPError as error:
        sys.exit(f"SharePoint refused the request: {error}")
    verb = "would be copied" if args.dry_run else "copied to SharePoint and recorded"
    print(f"Done: {copied} {verb}, {skipped} already recorded.")


if __name__ == "__main__":
    main()
