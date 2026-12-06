#!/usr/bin/env python3
"""Direct-upload deploy of the Probols static site to Cloudflare Pages.

Flow (same contract wrangler uses, no wrangler login needed):
  1. Export committed HEAD to a staging dir (only the site files).
  2. Hash every file with blake3 (first 32 hex chars).
  3. GET an upload JWT for the project (API token via the registered
     custom.cloudflare connector — the token value is never read).
  4. POST /pages/assets/check-missing, upload only the missing files
     to /pages/assets/upload (Bearer JWT).
  5. POST the manifest to .../pages/projects/probols/deployments
     (multipart form-data, API token) and poll until deploy/success.

Usage:
    /tmp/cfdeploy-venv/bin/python deploy/pages_deploy.py [--dry-run]

The venv needs blake3 (`python3 -m venv /tmp/cfdeploy-venv &&
/tmp/cfdeploy-venv/bin/pip install blake3`). The script never prints
tokens or the upload JWT.
"""
import argparse
import atexit
import base64
import hashlib
import importlib.util
import json
import mimetypes
import os
import subprocess
import sys
import tarfile
import tempfile
import shutil
import time
import urllib.error
import urllib.request
from pathlib import Path

import blake3

sys.path.insert(0, "/opt/muse/skills/custom-connector-setup/bin")
from dynamic_credentials import add_surrogate_to_request  # noqa: E402

REPO = Path(__file__).resolve().parent.parent
CONNECTION = "custom.cloudflare"
HOSTS = ["api.cloudflare.com"]
BASE = "https://api.cloudflare.com/client/v4"
ACCOUNT_ID = "514d1c99594fcf20d94e7f164a3e1caf"
PROJECT = "probols"

# Only the files the site actually serves (verified against the live
# Pages deployment: /assets/logo-variants/* returns 404 there, so the
# variant library and generator scripts are NOT deployed).
# Root favicon paths come from assets/favicon.* in the repo.
ROOT_FILES = {
    "/favicon.svg": "assets/favicon.svg",
    "/favicon.ico": "assets/favicon.ico",
}
PREFIXES = (
    "index.html",
    "static/",
    "fonts/",
    "assets/og-probols.png",
    "assets/og-probols-v2.png",
    "assets/og-probols-v7-grad.png",
    "assets/og-probols-v7-grad.jpg",
    "assets/source-logos/",
    "assets/token-logos/",
)


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args):
        raise RuntimeError("redirect refused, verify the endpoint")


def _surrogate_request(method, path, body=None):
    """API-token request via the connector (surrogate, never the value)."""
    req = urllib.request.Request(BASE + path, method=method)
    if body is not None:
        req.add_header("Content-Type", "application/json")
        req.data = json.dumps(body).encode()
    add_surrogate_to_request(req, CONNECTION, allowed_hosts=HOSTS)
    with urllib.request.build_opener(NoRedirect()).open(req, timeout=60) as resp:
        return resp.status, json.loads(resp.read())


def _jwt_request(method, path, body=None, jwt=None):
    """Upload-token request: Bearer JWT, no API token attached."""
    req = urllib.request.Request(BASE + path, method=method)
    req.add_header("Authorization", f"Bearer {jwt}")
    if body is not None:
        req.add_header("Content-Type", "application/json")
        req.data = json.dumps(body).encode()
    with urllib.request.build_opener(NoRedirect()).open(req, timeout=120) as resp:
        return resp.status, json.loads(resp.read())


def _multipart(fields):
    boundary = "----probolsdeploy" + hashlib.sha256(os.urandom(16)).hexdigest()[:16]
    body = b""
    for name, value, ctype in fields:
        body += f"--{boundary}\r\n".encode()
        if ctype:
            body += (
                f'Content-Disposition: form-data; name="{name}"; '
                f'filename="{name}"\r\nContent-Type: {ctype}\r\n\r\n'
            ).encode()
        else:
            body += f'Content-Disposition: form-data; name="{name}"\r\n\r\n'.encode()
        body += value if isinstance(value, bytes) else value.encode()
        body += b"\r\n"
    body += f"--{boundary}--\r\n".encode()
    return f"multipart/form-data; boundary={boundary}", body


def stage_from_head():
    tmp = Path(tempfile.mkdtemp(prefix="probols-pages-"))
    out = subprocess.run(
        ["git", "archive", "HEAD"], cwd=REPO, check=True, capture_output=True
    )
    with tarfile.open(fileobj=__import__("io").BytesIO(out.stdout)) as tf:
        tf.extractall(tmp)
    files = {}
    for p in sorted(tmp.rglob("*")):
        if not p.is_file():
            continue
        rel = p.relative_to(tmp).as_posix()
        if not any(rel == pre or rel.startswith(pre) for pre in PREFIXES):
            continue
        data = p.read_bytes()
        files["/" + rel] = (data, blake3.blake3(data).hexdigest()[:32])
    for public, repo_path in ROOT_FILES.items():
        src = tmp / repo_path
        data = src.read_bytes()
        files[public] = (data, blake3.blake3(data).hexdigest()[:32])
    return tmp, files


def main(argv):
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args(argv)

    rev = subprocess.run(
        ["git", "rev-parse", "HEAD"], cwd=REPO, check=True,
        capture_output=True, text=True,
    ).stdout.strip()
    subject = subprocess.run(
        ["git", "log", "-1", "--format=%s"], cwd=REPO, check=True,
        capture_output=True, text=True,
    ).stdout.strip()

    tmp, files = stage_from_head()
    # /tmp is a 512 MB tmpfs: each staging dir is ~69 MB, and leaving
    # them behind filled /tmp to 100% and broke a deploy (6 Dec 2026).
    atexit.register(shutil.rmtree, tmp, ignore_errors=True)
    # Rebuild the Worker from committed HEAD so it matches the deploy.
    # _worker.js is REQUIRED, not optional: it serves /api/check,
    # /api/quote, /api/new-pools and /api/sol-price. A static-only
    # deployment returns index.html for /api/*, so the verdict card
    # hangs on loading forever (seen 6 Dec 2026).
    # It is sent as its own multipart field on the deployment create —
    # NOT as a manifest entry (a manifest entry just publishes the
    # source as a static file at /_worker.js and wires nothing).
    subprocess.run(
        [sys.executable, "deploy/build.py"], cwd=REPO, check=True,
    )
    worker = REPO / "deploy" / "worker.js"
    worker_bytes = worker.read_bytes()
    print(f"staged {len(files)} files from {rev[:7]} "
          f"({sum(len(d) for d, _ in files.values()) / 1024:.0f} KiB) "
          f"+ _worker.js ({len(worker_bytes) / 1024:.0f} KiB)")
    manifest = {path: h for path, (_, h) in files.items()}
    if args.dry_run:
        for path, h in manifest.items():
            print(f"  {h}  {path}")
        return 0

    status, data = _surrogate_request(
        "GET", f"/accounts/{ACCOUNT_ID}/pages/projects/{PROJECT}/upload-token"
    )
    if not data.get("success"):
        print("upload-token failed:", json.dumps(data.get("errors"))[:300])
        return 1
    jwt = data["result"]["jwt"]

    hashes = sorted(set(manifest.values()))
    status, data = _jwt_request(
        "POST", "/pages/assets/check-missing", {"hashes": hashes}, jwt
    )
    if not data.get("success"):
        print("check-missing failed:", json.dumps(data.get("errors"))[:300])
        return 1
    missing = set(data["result"])
    print(f"assets: {len(hashes)} hashes, {len(missing)} missing")

    to_upload = [
        (path, data_bytes, h)
        for path, (data_bytes, h) in files.items()
        if h in missing
    ]
    if to_upload:
        payload = []
        for path, data_bytes, h in to_upload:
            ctype = mimetypes.guess_type(path)[0] or "application/octet-stream"
            payload.append({
                "key": h,
                "value": base64.b64encode(data_bytes).decode(),
                "metadata": {"contentType": ctype},
                "base64": True,
            })
        status, data = _jwt_request("POST", "/pages/assets/upload", payload, jwt)
        if not data.get("success"):
            print("upload failed:", json.dumps(data.get("errors"))[:300])
            return 1
        print(f"uploaded {data['result'].get('successful_key_count', 0)} "
              f"of {len(to_upload)} files")

    ctype, body = _multipart([
        # manifest MUST be a plain form field (no filename/content-type);
        # sending it as a file part makes the API reject it (400/8000096).
        ("manifest", json.dumps(manifest), None),
        ("_worker.js", worker_bytes, "application/javascript"),
        ("branch", "main", None),
        ("commit_hash", rev, None),
        ("commit_message", subject, None),
    ])
    req = urllib.request.Request(
        f"{BASE}/accounts/{ACCOUNT_ID}/pages/projects/{PROJECT}/deployments",
        method="POST",
    )
    req.add_header("Content-Type", ctype)
    req.data = body
    add_surrogate_to_request(req, CONNECTION, allowed_hosts=HOSTS)
    try:
        with urllib.request.build_opener(NoRedirect()).open(req, timeout=120) as resp:
            data = json.loads(resp.read())
    except urllib.error.HTTPError as e:
        print(f"deployment create HTTP {e.code}:",
              e.read().decode(errors="replace")[:500])
        return 1
    if not data.get("success"):
        print("deployment create failed:", json.dumps(data.get("errors"))[:500])
        return 1
    dep = data["result"]
    dep_id, dep_url = dep["id"], dep["url"]
    print(f"deployment {dep_id} created: {dep_url}")

    deadline = time.time() + 300
    while time.time() < deadline:
        time.sleep(5)
        status, data = _surrogate_request(
            "GET",
            f"/accounts/{ACCOUNT_ID}/pages/projects/{PROJECT}/deployments/{dep_id}",
        )
        stage = (data.get("result") or {}).get("latest_stage") or {}
        print(f"  stage: {stage.get('name')} / {stage.get('status')}")
        if stage.get("name") == "deploy" and stage.get("status") == "success":
            print(f"LIVE: {dep_url}  (production: https://probols.pages.dev/)")
            return 0
        if stage.get("status") in ("failure", "canceled"):
            print("deployment failed:", json.dumps(stage)[:300])
            return 1
    print("timed out waiting for deploy/success")
    return 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
