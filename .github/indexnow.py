#!/usr/bin/env python3
"""Tell IndexNow (Bing, Yandex, Seznam, Naver, Yep) which pages a push changed.

Run by .github/workflows/indexnow.yml after every push to main. It:

1. lists the .html files that changed between two commits,
2. turns them into URLs and keeps only those listed in the sitemap
   (so noindexed pages, redirect stubs and 404.html are never sent),
3. waits until GitHub Pages has deployed that commit and the key file is live,
4. POSTs the URLs to https://api.indexnow.org/indexnow.

Google does not use IndexNow; the sitemap still covers Google.

    python3 .github/indexnow.py --host example.com --key KEY --diff BEFORE AFTER
    python3 .github/indexnow.py --host example.com --key KEY --all      # whole sitemap
    python3 .github/indexnow.py ... --dry-run                           # print, send nothing
    python3 .github/indexnow.py ... --paths /a/ /b/                     # just these

Options --root (folder GitHub Pages serves, default ".") and --sitemap
(default ROOT/sitemap.xml) cover sites that publish from docs/.
"""
import argparse
import json
import os
import re
import subprocess
import sys
import time
import urllib.error
import urllib.request

ENDPOINT = "https://api.indexnow.org/indexnow"
BATCH = 10000            # protocol maximum per request
WAIT_SECONDS = 20 * 60   # how long to wait for the Pages deploy
POLL = 20


def log(msg):
    print(msg, flush=True)


def sitemap_urls(path):
    with open(path, encoding="utf-8") as f:
        return [u.strip() for u in re.findall(r"<loc>\s*([^<]+?)\s*</loc>", f.read())]


def changed_files(before, after):
    out = subprocess.run(
        ["git", "diff", "--name-only", "--diff-filter=AMR", "--no-renames", before, after],
        check=True, capture_output=True, text=True).stdout
    return [line for line in out.splitlines() if line]


def file_to_paths(rel):
    """Candidate URL paths for a published .html file."""
    rel = rel.replace(os.sep, "/")
    if rel.endswith("/index.html") or rel == "index.html":
        d = rel[: -len("index.html")]
        return ["/" + d, "/" + rel]
    return ["/" + rel, "/" + rel[: -len(".html")]]


def urls_for_files(files, root, site, allowed):
    root = os.path.normpath(root).replace(os.sep, "/")
    prefix = "" if root in ("", ".") else root + "/"
    allowed_set = set(allowed)
    urls = []
    for f in files:
        if not f.endswith(".html") or not f.startswith(prefix):
            continue
        rel = f[len(prefix):]
        if rel.startswith(".") or "/." in rel:
            continue
        for p in file_to_paths(rel):
            u = site + p
            if u in allowed_set:
                urls.append(u)
                break
    return sorted(set(urls))


def api(path, token):
    req = urllib.request.Request(
        "https://api.github.com" + path,
        headers={"Authorization": f"Bearer {token}",
                 "Accept": "application/vnd.github+json"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)


def includes(repo, token, deployed, sha):
    """True if the deployed commit is `sha` or a descendant of it."""
    if deployed == sha:
        return True
    try:
        cmp = api(f"/repos/{repo}/compare/{sha}...{deployed}", token)
        return cmp.get("status") in ("ahead", "identical")
    except urllib.error.HTTPError:
        return False


def wait_for_pages(sha):
    repo = os.environ.get("GITHUB_REPOSITORY")
    token = os.environ.get("GITHUB_TOKEN")
    if not (repo and token and sha):
        log("No GitHub context; waiting 3 minutes for the deploy instead.")
        time.sleep(180)
        return
    deadline = time.time() + WAIT_SECONDS
    while time.time() < deadline:
        try:
            b = api(f"/repos/{repo}/pages/builds/latest", token)
        except urllib.error.HTTPError as e:
            log(f"Pages API answered {e.code}; waiting 3 minutes instead.")
            time.sleep(180)
            return
        status, commit = b.get("status"), b.get("commit")
        if status == "built" and commit and includes(repo, token, commit, sha):
            log(f"GitHub Pages has deployed {commit[:9]}.")
            # Cloudflare / the Pages CDN can lag a little behind the build.
            time.sleep(30)
            return
        if status == "errored" and commit == sha:
            sys.exit(f"GitHub Pages build for {sha[:9]} failed; not pinging.")
        log(f"Pages build: {status} ({(commit or '?')[:9]}); waiting for {sha[:9]}...")
        time.sleep(POLL)
    sys.exit("Timed out waiting for GitHub Pages to deploy; not pinging.")


def key_is_live(site, key):
    req = urllib.request.Request(f"{site}/{key}.txt",
                                 headers={"User-Agent": "indexnow-ping (GitHub Actions)"})
    for _ in range(10):
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                if r.read().decode("utf-8", "replace").strip() == key:
                    return True
        except (urllib.error.URLError, TimeoutError):
            pass
        time.sleep(30)
    return False


def submit(host, key, urls):
    site = f"https://{host}"
    for i in range(0, len(urls), BATCH):
        chunk = urls[i:i + BATCH]
        body = json.dumps({"host": host, "key": key,
                           "keyLocation": f"{site}/{key}.txt",
                           "urlList": chunk}).encode()
        req = urllib.request.Request(
            ENDPOINT, data=body, method="POST",
            headers={"Content-Type": "application/json; charset=utf-8"})
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                log(f"{len(chunk)} URLs -> HTTP {r.status}")
        except urllib.error.HTTPError as e:
            sys.exit(f"{len(chunk)} URLs -> HTTP {e.code}: {e.read().decode()[:300]}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--host", required=True)
    ap.add_argument("--key", required=True)
    ap.add_argument("--root", default=".")
    ap.add_argument("--sitemap")
    ap.add_argument("--diff", nargs=2, metavar=("BEFORE", "AFTER"))
    ap.add_argument("--all", action="store_true")
    ap.add_argument("--paths", nargs="+")
    ap.add_argument("--wait-sha", help="wait until GitHub Pages has deployed this commit")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()

    site = f"https://{a.host}"
    allowed = sitemap_urls(a.sitemap or os.path.join(a.root, "sitemap.xml"))

    if a.all:
        urls = allowed
    elif a.paths:
        urls = [site + (p if p.startswith("/") else "/" + p) for p in a.paths]
    elif a.diff:
        urls = urls_for_files(changed_files(*a.diff), a.root, site, allowed)
    else:
        ap.error("give --diff, --all or --paths")

    log(f"{len(urls)} URL(s) to submit for {a.host}.")
    for u in urls[:25]:
        log("  " + u)
    if len(urls) > 25:
        log(f"  ... and {len(urls) - 25} more")
    if not urls or a.dry_run:
        return

    if a.wait_sha:
        wait_for_pages(a.wait_sha)
    if not key_is_live(site, a.key):
        sys.exit(f"{site}/{a.key}.txt is not serving the key; not pinging.")
    submit(a.host, a.key, urls)


if __name__ == "__main__":
    main()
