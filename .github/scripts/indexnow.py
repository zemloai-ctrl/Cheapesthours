"""Tell IndexNow (Bing and others) which pages were added, changed or removed.

Based on Botcentrum's script. Runs in GitHub Actions after Cloudflare has published a push
to main, and never affects the site or the publication. Only addresses in sitemap.xml count.

Found automatically: changed index.html files, and pages added to or removed from sitemap.xml.
Pages built in _worker.js have no file of their own. Name them in the commit message:
    [indexnow: /fi/sahkosopimukset/ /it/confronto/]
Price updates are not sent.

By hand (no GitHub Actions needed):
    python3 .github/scripts/indexnow.py /fi/ /sv/      these pages
    python3 .github/scripts/indexnow.py --all          the whole sitemap, for exceptions only
    add --links to print addresses to open in a browser instead of sending
"""
import json
import os
import re
import subprocess
import sys
import time
import urllib.error
import urllib.request

HOST = "cheapesthours.com"
KEY = "eb27eb7fe5a6d9a2a790a145961b173c"
SITE = f"https://{HOST}"
KEY_LOCATION = f"{SITE}/{KEY}.txt"
ENDPOINT = "https://api.indexnow.org/indexnow"
PUBLISH_CHECK = "Cloudflare Pages"
ATTEMPTS, PAUSE = 30, 10


def git(*args):
    return subprocess.run(["git", *args], check=True, capture_output=True, text=True).stdout


def locations(xml):
    return set(re.findall(r"<loc>\s*([^<\s]+)\s*</loc>", xml))


def page_url(path):
    """Public address of an index.html file, or None for any other file."""
    if path == "index.html":
        return SITE + "/"
    if path.endswith("/index.html") and not path.startswith("."):
        return f"{SITE}/{path.removesuffix('index.html')}"
    return None


def named_urls(messages):
    """Pages named in commit messages as [indexnow: /a/ /b/]."""
    return {SITE + path for block in re.findall(r"\[indexnow:([^\]]*)\]", messages)
            for path in re.split(r"[\s,]+", block) if path.startswith("/") and not path.startswith("//")}


def select(before_xml, after_xml, files, messages):
    """Added, changed and removed public pages, and nothing outside the two sitemaps."""
    old, new = locations(before_xml), locations(after_xml)
    changed = {page_url(path) for path in files} | named_urls(messages)
    return sorted((old ^ new) | (changed & (old | new)))


def changed_urls(before, after):
    files = git("diff", "--name-only", "--no-renames", before, after).splitlines()
    urls = select(git("show", f"{before}:sitemap.xml"), git("show", f"{after}:sitemap.xml"),
                  files, git("log", "--format=%B", f"{before}..{after}"))
    if "_worker.js" in files and not urls:
        print("_worker.js changed, but no page was named in the commit message.")
    return urls


def fetch(url, headers=None):
    request = urllib.request.Request(url, headers={"User-Agent": f"{HOST}-indexnow", **(headers or {})})
    with urllib.request.urlopen(request, timeout=20) as response:
        return response.read().decode()


def published(sha):
    """Wait until Cloudflare reports this commit as published."""
    url = f"https://api.github.com/repos/{os.environ['GITHUB_REPOSITORY']}/commits/{sha}/check-runs"
    for _ in range(ATTEMPTS):
        try:
            runs = json.loads(fetch(url, {"Authorization": f"Bearer {os.environ['GITHUB_TOKEN']}"}))["check_runs"]
            for run in runs:
                if run["name"] == PUBLISH_CHECK and run["status"] == "completed":
                    return run["conclusion"] == "success"
        except (OSError, ValueError, KeyError) as error:
            print("publication not confirmed yet:", type(error).__name__)
        time.sleep(PAUSE)
    return False


def send(urls):
    try:
        if fetch(KEY_LOCATION).strip() != KEY:
            raise ValueError("wrong content")
    except (OSError, ValueError) as error:
        print("Key file is not available, nothing sent:", error)
        return
    body = json.dumps({"host": HOST, "key": KEY, "keyLocation": KEY_LOCATION, "urlList": urls}).encode()
    request = urllib.request.Request(ENDPOINT, data=body, method="POST",
                                     headers={"Content-Type": "application/json; charset=utf-8"})
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            print("IndexNow response:", response.status)
    except urllib.error.HTTPError as error:
        print("IndexNow error:", error.code, error.read().decode(errors="replace")[:300])
    except OSError as error:
        print("IndexNow not reached:", error)


def main(arguments):
    paths = [a for a in arguments if not a.startswith("--")]
    after = os.environ.get("AFTER_SHA")
    with open("sitemap.xml", encoding="utf-8") as file:
        sitemap = locations(file.read())
    if "--all" in arguments:
        urls = sorted(sitemap)
    elif paths:
        urls = sorted({SITE + path for path in paths if path.startswith("/") and not path.startswith("//")})
    else:
        before = os.environ.get("BEFORE_SHA", "")
        if not after or not before.strip("0"):
            print("No earlier version to compare with; nothing sent.")
            return
        urls = changed_urls(before, after)
    if not urls:
        print("No changed pages; nothing sent.")
        return
    if "--links" in arguments:
        from urllib.parse import quote
        for url in urls:
            print(f"{ENDPOINT}?url={quote(url, safe='')}&key={KEY}")
        return
    print(*urls, sep="\n")
    if after and not published(after):
        print("Publication was not confirmed; nothing sent.")
        return
    send(urls)


if __name__ == "__main__":
    try:
        main(sys.argv[1:])
    except Exception as error:  # a notification must never turn a publication red
        print("IndexNow skipped:", type(error).__name__, error)
