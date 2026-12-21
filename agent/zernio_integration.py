"""Manual Zernio account lookup and social-post drafting/scheduling.

This module is deliberately separate from LOCENIX research workflows. It never
publishes immediately: callers can create a draft or schedule a future post.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import datetime, timezone
from typing import Any

from dotenv import load_dotenv
from zernio import Zernio


SOCIAL_PLATFORMS = (
    "googlebusiness",
    "pinterest",
)


def _client() -> Zernio:
    load_dotenv()
    if not os.getenv("ZERNIO_API_KEY", "").strip():
        raise RuntimeError(
            "ZERNIO_API_KEY is missing. Set it in the environment or as a "
            "GitHub Actions secret; never commit the key."
        )
    return Zernio()


def list_accounts() -> list[dict[str, Any]]:
    """Return connected Zernio accounts using the read-only v2 endpoint."""
    client = _client()
    return list(client.v2.accounts.list_accounts_all())


def list_destinations(account_id: str) -> list[dict[str, Any]]:
    """List publish destinations, including Pinterest boards, for an account."""
    if not account_id.strip():
        raise ValueError("account-id is required.")
    client = _client()
    return list(
        client.v2.accounts.list_account_destinations_all(
            account_id=account_id.strip()
        )
    )


def _validated_schedule_time(value: str) -> str:
    raw = value.strip()
    normalized = raw[:-1] + "+00:00" if raw.endswith("Z") else raw
    try:
        scheduled = datetime.fromisoformat(normalized)
    except ValueError as exc:
        raise ValueError("scheduled-for must be an ISO 8601 date/time.") from exc
    if scheduled.tzinfo is None:
        raise ValueError(
            "scheduled-for must include a timezone, for example "
            "2027-01-15T09:00:00+01:00 or 2027-01-15T08:00:00Z."
        )
    if scheduled <= datetime.now(timezone.utc):
        raise ValueError("scheduled-for must be a future time.")
    return scheduled.isoformat()


def create_post(
    *,
    mode: str,
    platform: str,
    account_id: str,
    content: str,
    scheduled_for: str | None = None,
    media_urls: list[str] | None = None,
    title: str | None = None,
    board_id: str | None = None,
    link: str | None = None,
) -> dict[str, Any]:
    """Create a draft or schedule a post; immediate publishing is not exposed."""
    if mode not in {"draft", "schedule"}:
        raise ValueError("mode must be 'draft' or 'schedule'.")
    if platform not in SOCIAL_PLATFORMS:
        raise ValueError(f"platform must be one of: {', '.join(SOCIAL_PLATFORMS)}.")
    if not account_id.strip():
        raise ValueError("account-id is required.")
    if not content.strip():
        raise ValueError("content is required.")

    urls = [url.strip() for url in (media_urls or []) if url.strip()]
    if platform == "pinterest":
        if len(urls) != 1:
            raise ValueError("A Pinterest Pin needs exactly one image URL.")
        if not title or not title.strip():
            raise ValueError("Pinterest Pins need a title.")
        if not board_id or not board_id.strip():
            raise ValueError("Pinterest Pins need a board-id.")
    elif title or board_id or link:
        raise ValueError("title, board-id and link are Pinterest-only options.")
    if platform == "googlebusiness" and len(urls) > 1:
        raise ValueError("Google Business Profile posts accept at most one image.")

    body: dict[str, Any] = {
        "content": content.strip(),
        "platforms": [{"platform": platform, "accountId": account_id.strip()}],
    }
    if urls:
        body["mediaItems"] = [{"type": "image", "url": url} for url in urls]
    if platform == "pinterest":
        pinterest_data: dict[str, str] = {
            "title": title.strip(),
            "boardId": board_id.strip(),
        }
        if link and link.strip():
            pinterest_data["link"] = link.strip()
        body["platforms"][0]["platformSpecificData"] = pinterest_data

    if mode == "draft":
        if scheduled_for:
            raise ValueError("Do not pass scheduled-for when creating a draft.")
        body["isDraft"] = True
    else:
        if not scheduled_for:
            raise ValueError("scheduled-for is required when mode is 'schedule'.")
        body["scheduledFor"] = _validated_schedule_time(scheduled_for)

    client = _client()
    return client.v2.posts.create_post(body=body)


def _print_accounts() -> None:
    accounts = list_accounts()
    for account in accounts:
        print(
            json.dumps(
                {
                    "id": account.get("id"),
                    "platform": account.get("platform"),
                    "name": account.get("name") or account.get("username"),
                    "profileId": account.get("profileId"),
                },
                ensure_ascii=False,
            )
        )
    if not accounts:
        print("No connected Zernio accounts found.")


def _print_destinations(account_id: str) -> None:
    destinations = list_destinations(account_id)
    for destination in destinations:
        print(
            json.dumps(
                {
                    "id": destination.get("id"),
                    "name": destination.get("name"),
                    "url": destination.get("url"),
                    "isDefault": destination.get("isDefault"),
                },
                ensure_ascii=False,
            )
        )
    if not destinations:
        print("No publish destinations found for this account.")


def _print_post(post: dict[str, Any], mode: str) -> None:
    print(
        json.dumps(
            {
                "id": post.get("id"),
                "status": post.get("status"),
                "mode": mode,
                "scheduledFor": post.get("scheduledFor"),
            },
            ensure_ascii=False,
        )
    )


def _add_post_arguments(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--platform", required=True, choices=SOCIAL_PLATFORMS)
    parser.add_argument("--account-id", required=True)
    parser.add_argument("--content", required=True)
    parser.add_argument("--media-url", action="append", default=[])
    parser.add_argument("--scheduled-for")
    parser.add_argument("--title", help="Pinterest Pin title.")
    parser.add_argument("--board-id", help="Pinterest board ID.")
    parser.add_argument("--link", help="Destination URL for a Pinterest Pin.")


def _dispatch_from_environment() -> None:
    mode = os.getenv("ZERNIO_MODE", "").strip()
    post = create_post(
        mode=mode,
        platform=os.getenv("ZERNIO_PLATFORM", "").strip(),
        account_id=os.getenv("ZERNIO_ACCOUNT_ID", "").strip(),
        content=os.getenv("ZERNIO_CONTENT", ""),
        scheduled_for=os.getenv("ZERNIO_SCHEDULED_FOR") or None,
        media_urls=[os.getenv("ZERNIO_MEDIA_URL", "")],
        title=os.getenv("ZERNIO_TITLE") or None,
        board_id=os.getenv("ZERNIO_BOARD_ID") or None,
        link=os.getenv("ZERNIO_LINK") or None,
    )
    _print_post(post, mode)


def _dispatch_from_issue() -> None:
    """Schedule a Pinterest Pin submitted as a structured GitHub issue."""
    event_path = os.getenv("GITHUB_EVENT_PATH", "").strip()
    if not event_path:
        raise RuntimeError("GITHUB_EVENT_PATH is missing; this command is for GitHub Actions.")
    with open(event_path, encoding="utf-8") as event_file:
        event = json.load(event_file)

    issue = event.get("issue") or {}
    repository = event.get("repository") or {}
    owner = (repository.get("owner") or {}).get("login", "")
    author = (issue.get("user") or {}).get("login", "")
    if not owner or author.casefold() != owner.casefold():
        raise ValueError("Only issues created by the repository owner can schedule Pins.")
    if not (issue.get("title") or "").startswith("[PIN-SCHEDULE] "):
        raise ValueError("Issue title must start with '[PIN-SCHEDULE] '.")

    try:
        details = json.loads(issue.get("body") or "")
    except json.JSONDecodeError as exc:
        raise ValueError("Issue body must contain the Pin details as a JSON object.") from exc
    if not isinstance(details, dict):
        raise ValueError("Issue body must contain a JSON object.")
    mode = details.get("mode", "schedule")
    if details.get("platform", "pinterest") != "pinterest":
        raise ValueError("This GitHub issue route only accepts Pinterest Pins.")

    post = create_post(
        mode=mode,
        platform="pinterest",
        account_id=str(details.get("account_id", "")),
        content=str(details.get("content", "")),
        scheduled_for=details.get("scheduled_for"),
        media_urls=[str(details.get("image_url", ""))],
        title=details.get("title"),
        board_id=details.get("board_id"),
        link=details.get("link"),
    )
    _print_post(post, mode)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("accounts", help="List connected Zernio accounts (read-only).")
    boards = commands.add_parser(
        "destinations",
        help="List boards or other publish destinations for an account (read-only).",
    )
    boards.add_argument("--account-id", required=True)
    draft = commands.add_parser("draft", help="Create a draft without publishing it.")
    _add_post_arguments(draft)
    schedule = commands.add_parser("schedule", help="Schedule a post for a future time.")
    _add_post_arguments(schedule)
    commands.add_parser(
        "dispatch-env",
        help="Create a draft or future post from ZERNIO_* environment variables.",
    )
    commands.add_parser(
        "dispatch-issue",
        help="Schedule a Pinterest Pin from a repository-owner GitHub issue.",
    )
    args = parser.parse_args(argv)

    try:
        if args.command == "accounts":
            _print_accounts()
        elif args.command == "destinations":
            _print_destinations(args.account_id)
        elif args.command == "dispatch-env":
            _dispatch_from_environment()
        elif args.command == "dispatch-issue":
            _dispatch_from_issue()
        else:
            mode = args.command
            post = create_post(
                mode=mode,
                platform=args.platform,
                account_id=args.account_id,
                content=args.content,
                scheduled_for=args.scheduled_for,
                media_urls=args.media_url,
                title=args.title,
                board_id=args.board_id,
                link=args.link,
            )
            _print_post(post, mode)
    except Exception as exc:
        print(f"Zernio integration failed: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
