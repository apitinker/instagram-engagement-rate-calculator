#!/usr/bin/env python3
"""Instagram Engagement Calculator.

Command line tool that reads the latest posts of a public Instagram or
TikTok profile through the SocialLens API (https://sociallens.dev) and
prints the average engagement rate.

Formula:
    engagement rate (%) = (likes + comments of the counted posts)
                          / followers / number of counted posts * 100

The API key is read from the SOCIALLENS_API_KEY environment variable.
It is never stored in this file.
"""

import argparse
import os
import sys

import requests

API_BASE = "https://api.sociallens.dev/v1"
API_KEY_ENV = "SOCIALLENS_API_KEY"

# Only the networks where likes and comments come exact for every post.
SUPPORTED_PLATFORMS = ("instagram", "tiktok")

# The posts endpoint accepts a limit from 1 to 50.
MAX_LIMIT = 50
TIMEOUT_SECONDS = 30


class CliError(Exception):
    """An error whose message is safe to show to the user as is."""


def is_number(value):
    """Return True for real numbers (bool is not accepted as a number)."""
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def error_message(response):
    """Return the human readable message of an API error body, if any."""
    try:
        body = response.json()
    except ValueError:
        return ""
    if isinstance(body, dict):
        return str(body.get("message") or body.get("error") or "")
    return ""


def api_get(endpoint, params, api_key):
    """Call one SocialLens endpoint and return the decoded JSON object.

    Every request carries the key in the Authorization header.
    Known error statuses are turned into short, actionable messages.
    """
    url = f"{API_BASE}/{endpoint}"
    headers = {"Authorization": f"Bearer {api_key}"}

    try:
        response = requests.get(
            url, params=params, headers=headers, timeout=TIMEOUT_SECONDS
        )
    except requests.RequestException as exc:
        raise CliError(f"could not reach the SocialLens API: {exc}")

    if response.status_code == 401:
        raise CliError("invalid API key, check your SOCIALLENS_API_KEY")
    if response.status_code == 402:
        raise CliError("no credits left, get more at https://sociallens.dev")
    if response.status_code == 503:
        raise CliError("the data source is temporarily down, try again later")
    if response.status_code != 200:
        detail = error_message(response)
        suffix = f": {detail}" if detail else ""
        raise CliError(f"API error (HTTP {response.status_code}){suffix}")

    try:
        data = response.json()
    except ValueError:
        raise CliError("the API returned a response that is not valid JSON")
    if not isinstance(data, dict):
        raise CliError("the API returned an unexpected response")
    return data


def fetch_followers(username, platform, api_key):
    """Read the profile and return its follower count."""
    profile = api_get(
        "profile", {"username": username, "platform": platform}, api_key
    )

    # A profile that does not exist comes back as HTTP 200 with exists false.
    if profile.get("exists") is False:
        raise CliError(f"profile @{username} was not found on {platform}")

    followers = profile.get("followers")
    if not is_number(followers):
        raise CliError(
            f"the follower count of @{username} is not public, "
            "so the engagement rate cannot be calculated"
        )
    if followers <= 0:
        raise CliError(
            f"@{username} has 0 followers, "
            "so the engagement rate cannot be calculated"
        )
    return followers


def fetch_posts(username, platform, api_key, limit=None):
    """Read the latest posts of the profile and return them as a list."""
    params = {"username": username, "platform": platform}
    if limit is not None:
        params["limit"] = limit

    data = api_get("profile-posts", params, api_key)

    posts = data.get("posts")
    if not isinstance(posts, list) or not posts:
        raise CliError(
            f"no posts found for @{username} on {platform} "
            "(the profile may be private or have no posts)"
        )

    # Keep only well formed items, and never use more posts than requested.
    posts = [post for post in posts if isinstance(post, dict)]
    if limit is not None:
        posts = posts[:limit]
    return posts


def calculate_engagement(posts, followers):
    """Compute the engagement numbers from a list of posts.

    Data honesty rules:
    - likes is null (hidden likes): the post is skipped, never counted as 0.
    - comments is null: the likes are kept and comments count as 0.
    Both cases are reported back so the user knows what happened.
    """
    total_likes = 0
    total_comments = 0
    counted = 0
    skipped_hidden_likes = 0
    missing_comments = 0
    dates = []

    for post in posts:
        likes = post.get("likes")
        if not is_number(likes):
            # Counting a hidden value as 0 would drag the average down.
            skipped_hidden_likes += 1
            continue

        comments = post.get("comments")
        if not is_number(comments):
            missing_comments += 1
            comments = 0

        total_likes += likes
        total_comments += comments
        counted += 1

        # published_at is ISO 8601 in UTC, the first 10 chars are the date.
        published_at = post.get("published_at")
        if isinstance(published_at, str) and len(published_at) >= 10:
            dates.append(published_at[:10])

    if counted == 0:
        raise CliError(
            f"all {skipped_hidden_likes} posts have hidden likes, "
            "so there is nothing to calculate"
        )

    engagement_rate = (total_likes + total_comments) / followers / counted * 100

    return {
        "engagement_rate": engagement_rate,
        "avg_likes": total_likes / counted,
        "avg_comments": total_comments / counted,
        "posts_counted": counted,
        "skipped_hidden_likes": skipped_hidden_likes,
        "missing_comments": missing_comments,
        "oldest_post": min(dates) if dates else None,
        "newest_post": max(dates) if dates else None,
    }


def print_report(username, platform, followers, stats):
    """Print the result as an aligned table, followed by any data notes."""
    rows = [
        ("Profile", f"@{username} ({platform})"),
        ("Followers", f"{followers:,}"),
        ("Posts used", str(stats["posts_counted"])),
    ]
    if stats["oldest_post"] and stats["newest_post"]:
        rows.append(
            ("Posts period", f"{stats['oldest_post']} to {stats['newest_post']}")
        )
    rows += [
        ("Avg likes per post", f"{stats['avg_likes']:,.1f}"),
        ("Avg comments per post", f"{stats['avg_comments']:,.1f}"),
        ("Engagement rate", f"{stats['engagement_rate']:.2f}%"),
    ]

    width = max(len(label) for label, _ in rows) + 1
    for label, value in rows:
        print(f"{label + ':':<{width}} {value}")

    notes = []
    if stats["skipped_hidden_likes"]:
        notes.append(
            f"Note: skipped {stats['skipped_hidden_likes']} post(s) with "
            "hidden likes (not counted as 0)."
        )
    if stats["missing_comments"]:
        notes.append(
            f"Note: {stats['missing_comments']} post(s) had no comment count, "
            "counted as 0 comments."
        )
    if notes:
        print()
        for note in notes:
            print(note)


def parse_args(argv=None):
    """Define and parse the command line arguments."""
    parser = argparse.ArgumentParser(
        description=(
            "Calculate the average engagement rate of a public Instagram "
            "or TikTok profile using the SocialLens API."
        )
    )
    parser.add_argument(
        "--username", required=True, help="profile handle, with or without @"
    )
    parser.add_argument(
        "--platform", required=True, help="instagram or tiktok"
    )
    parser.add_argument(
        "--limit",
        type=int,
        default=None,
        help=(
            "use up to this many latest posts (1 to 50). "
            "If omitted, the default page of the API is used"
        ),
    )
    return parser.parse_args(argv)


def run(args):
    """Validate the input, then run the flow: profile, posts, calculation."""
    # All local checks happen first, so a typo never spends a credit.
    platform = args.platform.strip().lower()
    if platform not in SUPPORTED_PLATFORMS:
        raise CliError("only instagram and tiktok are supported")

    username = args.username.strip().lstrip("@")
    if not username:
        raise CliError("--username cannot be empty")

    if args.limit is not None and not 1 <= args.limit <= MAX_LIMIT:
        raise CliError(f"--limit must be between 1 and {MAX_LIMIT}")

    api_key = os.environ.get(API_KEY_ENV, "").strip()
    if not api_key:
        raise CliError(
            f"{API_KEY_ENV} is not set. "
            "Get a free key at https://sociallens.dev/register"
        )

    followers = fetch_followers(username, platform, api_key)
    posts = fetch_posts(username, platform, api_key, args.limit)
    stats = calculate_engagement(posts, followers)
    print_report(username, platform, followers, stats)


def main(argv=None):
    """Entry point. Returns the process exit code."""
    args = parse_args(argv)
    try:
        run(args)
    except CliError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
