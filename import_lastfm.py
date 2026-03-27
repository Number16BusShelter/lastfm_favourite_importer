#!/usr/bin/env python3
"""
Import loved tracks into Last.fm from a text file.

Supported input line formats:
- Artist - Track
- Artist – Track
- Artist | Track
- Artist<TAB>Track

Usage with an existing session key:
    python import_lastfm_loves.py tracks.txt \
        --api-key YOUR_API_KEY \
        --api-secret YOUR_API_SECRET \
        --session-key YOUR_SESSION_KEY

Usage with username/password mobile auth:
    python import_lastfm_loves.py tracks.txt \
        --api-key YOUR_API_KEY \
        --api-secret YOUR_API_SECRET \
        --username YOUR_LASTFM_USERNAME_OR_EMAIL \
        --password YOUR_LASTFM_PASSWORD

Notes:
- Last.fm mobile auth is documented for standalone mobile devices.
- All authenticated write calls use POST.
- Parameters should be UTF-8 encoded.
"""

from __future__ import annotations

import argparse
import hashlib
import sys
import time
from dataclasses import dataclass
from pathlib import Path

import requests

API_URL = "https://ws.audioscrobbler.com/2.0/"
USER_AGENT = "lastfm-fav-importer/1.1 (+https://localhost)"


@dataclass(frozen=True)
class TrackEntry:
    artist: str
    track: str


def build_api_sig(params: dict[str, str], api_secret: str) -> str:
    """
    Build Last.fm API signature:
    1. Sort parameters alphabetically by name
    2. Concatenate as <name><value><name><value>...
    3. Append shared secret
    4. MD5 hash the result
    """
    payload = "".join(f"{k}{v}" for k, v in sorted(params.items()))
    payload += api_secret
    return hashlib.md5(payload.encode("utf-8")).hexdigest()


def post_lastfm(
    params: dict[str, str],
    timeout: int = 30,
) -> requests.Response:
    response = requests.post(
        API_URL,
        data=params,
        headers={"User-Agent": USER_AGENT},
        timeout=timeout,
    )
    return response


def parse_lastfm_response(response: requests.Response) -> dict:
    """
    Last.fm defaults to XML, but we request JSON where useful.
    This helper raises a readable error on HTTP or API failure.
    """
    text = response.text.strip()

    try:
        response.raise_for_status()
    except requests.HTTPError as exc:
        raise RuntimeError(
            f"HTTP {response.status_code} from Last.fm: {text}"
        ) from exc

    # JSON path
    if text.startswith("{"):
        data = response.json()
        if "error" in data:
            raise RuntimeError(
                f"Last.fm API error {data['error']}: {data.get('message', 'Unknown error')}"
            )
        return data

    # XML success path for some write methods
    if 'status="ok"' in text or "status='ok'" in text:
        return {"status": "ok"}

    # XML error path
    if "<error code=" in text:
        raise RuntimeError(f"Last.fm API XML error: {text}")

    return {"raw": text}


def get_mobile_session(
    api_key: str,
    api_secret: str,
    username: str,
    password: str,
    timeout: int = 30,
) -> str:
    """
    auth.getMobileSession requires:
    - HTTPS
    - POST
    - username
    - password
    - api_key
    - api_sig

    Important:
    The signature is built from the actual signed method params:
    api_key, method, password, username
    """
    sign_params = {
        "api_key": api_key,
        "method": "auth.getMobileSession",
        "password": password,
        "username": username,
    }

    api_sig = build_api_sig(sign_params, api_secret)

    post_params = {
        **sign_params,
        "api_sig": api_sig,
        "format": "json",
    }

    response = post_lastfm(post_params, timeout=timeout)
    data = parse_lastfm_response(response)

    session = data.get("session", {})
    session_key = session.get("key")
    returned_username = session.get("name")

    if not session_key:
        raise RuntimeError(f"Could not retrieve session key. Response: {data}")

    if returned_username:
        print(f"[INFO] Authenticated as: {returned_username}")

    return session_key


def love_track(
    api_key: str,
    api_secret: str,
    session_key: str,
    artist: str,
    track: str,
    timeout: int = 30,
) -> None:
    """
    track.love requires:
    - artist
    - track
    - api_key
    - sk
    - api_sig
    and must be POSTed.
    """
    sign_params = {
        "api_key": api_key,
        "artist": artist,
        "method": "track.love",
        "sk": session_key,
        "track": track,
    }

    api_sig = build_api_sig(sign_params, api_secret)

    post_params = {
        **sign_params,
        "api_sig": api_sig,
        "format": "json",
    }

    response = post_lastfm(post_params, timeout=timeout)
    parse_lastfm_response(response)


def parse_line(line: str) -> TrackEntry | None:
    raw = line.strip()

    if not raw or raw.startswith("#"):
        return None

    for sep in ("\t", " | ", " – ", " - "):
        if sep in raw:
            left, right = raw.split(sep, 1)
            artist = left.strip()
            track = right.strip()
            if artist and track:
                return TrackEntry(artist=artist, track=track)

    # Fallback: split on the last hyphen
    if "-" in raw:
        artist, track = raw.rsplit("-", 1)
        artist = artist.strip()
        track = track.strip()
        if artist and track:
            return TrackEntry(artist=artist, track=track)

    raise ValueError(f"Could not parse line: {line.rstrip()}")


def load_tracks(path: Path) -> list[TrackEntry]:
    if not path.exists():
        raise FileNotFoundError(f"Input file not found: {path}")

    tracks: list[TrackEntry] = []
    seen: set[tuple[str, str]] = set()

    lines = path.read_text(encoding="utf-8").splitlines()

    for line_number, line in enumerate(lines, start=1):
        try:
            entry = parse_line(line)
        except ValueError as exc:
            print(f"[WARN] line {line_number}: {exc}", file=sys.stderr)
            continue

        if entry is None:
            continue

        key = (entry.artist.casefold(), entry.track.casefold())
        if key in seen:
            continue

        seen.add(key)
        tracks.append(entry)

    return tracks


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Import loved tracks into Last.fm from a text file."
    )
    parser.add_argument("file", type=Path, help="Path to input txt file")
    parser.add_argument("--api-key", required=True, help="Last.fm API key")
    parser.add_argument("--api-secret", required=True, help="Last.fm shared secret")
    parser.add_argument("--session-key", help="Existing Last.fm session key")
    parser.add_argument(
        "--username",
        help="Last.fm username or email address (for auth.getMobileSession)",
    )
    parser.add_argument(
        "--password",
        help="Last.fm password (for auth.getMobileSession)",
    )
    parser.add_argument(
        "--delay",
        type=float,
        default=0.25,
        help="Delay between write requests in seconds",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Parse file only; do not send requests",
    )
    args = parser.parse_args()

    try:
        tracks = load_tracks(args.file)
    except Exception as exc:
        print(f"[ERROR] Failed to load tracks: {exc}", file=sys.stderr)
        return 1

    if not tracks:
        print("[INFO] No valid tracks found.")
        return 0

    print(f"[INFO] Loaded {len(tracks)} unique track(s).")

    if args.dry_run:
        for entry in tracks:
            print(f"[DRY RUN] {entry.artist} - {entry.track}")
        return 0

    session_key = args.session_key

    if not session_key:
        if not args.username or not args.password:
            print(
                "[ERROR] Provide either --session-key or both --username and --password.",
                file=sys.stderr,
            )
            return 1

        try:
            print("[INFO] Requesting Last.fm session key...")
            session_key = get_mobile_session(
                api_key=args.api_key,
                api_secret=args.api_secret,
                username=args.username,
                password=args.password,
            )
            print("[INFO] Session key obtained successfully.")
        except Exception as exc:
            print(f"[ERROR] Authentication failed: {exc}", file=sys.stderr)
            return 1

    ok = 0
    failed = 0

    for idx, entry in enumerate(tracks, start=1):
        try:
            love_track(
                api_key=args.api_key,
                api_secret=args.api_secret,
                session_key=session_key,
                artist=entry.artist,
                track=entry.track,
            )
            ok += 1
            print(f"[OK] {idx}/{len(tracks)} {entry.artist} - {entry.track}")
        except Exception as exc:
            failed += 1
            print(
                f"[FAIL] {idx}/{len(tracks)} {entry.artist} - {entry.track} :: {exc}",
                file=sys.stderr,
            )

        if args.delay > 0:
            time.sleep(args.delay)

    print(f"\nDone. Success: {ok}, Failed: {failed}, Total: {len(tracks)}")
    return 0 if failed == 0 else 2


if __name__ == "__main__":
    raise SystemExit(main())