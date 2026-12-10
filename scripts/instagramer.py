"""Downloads every image from an Instagram profile into a folder called InstagramImages.

Setup (once):
    pip install instaloader

Run:
    python scripts/download_instagram_images.py
    python scripts/download_instagram_images.py --login YOUR_INSTAGRAM_USERNAME

Instagram often blocks or slows anonymous downloads of a whole profile. If the
run stops with a "login required" or "please wait" error, run it again with
--login; the password is asked for in the terminal and is not stored.

Images already in the folder are skipped, so the script can be re-run to pick up
new posts or to continue after an interruption. Videos are skipped.
"""

import argparse
import getpass
import sys
from pathlib import Path

import instaloader

PROFILE = "mjgstone"
# InstagramImages sits beside this script
OUTPUT_FOLDER = Path(__file__).resolve().parent / "InstagramImages"


def image_urls(post):
    """The URLs of a post's images; a multi-photo post has several."""
    if post.typename == "GraphSidecar":
        return [node.display_url for node in post.get_sidecar_nodes() if not node.is_video]
    return [] if post.is_video else [post.url]


def download_profile_images(loader, profile_name, folder, limit=None):
    """Saves the profile's images as <date>_<post code>_<n>.jpg. Returns (saved, skipped)."""
    folder.mkdir(parents=True, exist_ok=True)
    profile = instaloader.Profile.from_username(loader.context, profile_name)
    print(f"{profile.username}: {profile.mediacount} posts")

    saved = skipped = 0
    for post in profile.get_posts():
        for number, url in enumerate(image_urls(post), start=1):
            target = folder / f"{post.date_utc:%Y-%m-%d}_{post.shortcode}_{number}.jpg"
            if target.exists():
                skipped += 1
                continue
            response = loader.context.get_raw(url)
            target.write_bytes(response.content)
            saved += 1
            print(f"  saved {target.name}")
            if limit and saved >= limit:
                return saved, skipped
    return saved, skipped


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--profile", default=PROFILE, help=f"Instagram profile (default: {PROFILE})")
    parser.add_argument("--login", metavar="USERNAME", help="sign in as this Instagram user first")
    parser.add_argument("--limit", type=int, help="stop after saving this many images")
    args = parser.parse_args()

    loader = instaloader.Instaloader(quiet=True)
    try:
        if args.login:
            loader.login(args.login, getpass.getpass(f"Instagram password for {args.login}: "))
        saved, skipped = download_profile_images(loader, args.profile, OUTPUT_FOLDER, args.limit)
    except instaloader.exceptions.InstaloaderException as error:
        # Blocked, rate-limited, wrong password, private or missing profile
        sys.exit(f"Instagram refused the request: {error}\nTry again later, or run with --login USERNAME.")
    print(f"Done: {saved} saved, {skipped} already there. Folder: {OUTPUT_FOLDER}")


if __name__ == "__main__":
    main()
