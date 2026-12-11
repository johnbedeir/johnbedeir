#!/usr/bin/env python3
"""Refresh the checked-in profile card with an authenticated `gh` session."""

import json
import subprocess
from pathlib import Path

LOGIN = "johnbedeir"
OUTPUT = Path(__file__).resolve().parents[1] / "icons" / "github-stats.svg"


def api(endpoint, *args):
    return json.loads(subprocess.check_output(["gh", "api", endpoint, *args]))


def user_query(fields, *, cursor=None):
    parameters = ["-F", f"login={LOGIN}"]
    cursor_variable = ""
    if "$cursor" in fields:
        cursor_variable = ", $cursor: String"
        if cursor is not None:
            parameters.extend(["-f", f"cursor={cursor}"])
    query = f"query($login: String!{cursor_variable}) {{ user(login: $login) {{ {fields} }} }}"
    return api("graphql", "-f", f"query={query}", *parameters)["data"]["user"]


def public_stars():
    total, cursor = 0, None
    while True:
        repos = user_query(
            """
            repositories(first: 100, after: $cursor, ownerAffiliations: [OWNER], privacy: PUBLIC) {
              nodes { stargazerCount }
              pageInfo { hasNextPage endCursor }
            }
            """,
            cursor=cursor,
        )["repositories"]
        total += sum(repo["stargazerCount"] for repo in repos["nodes"])
        if not repos["pageInfo"]["hasNextPage"]:
            return total
        cursor = repos["pageInfo"]["endCursor"]


def lifetime_contributions(years):
    # GitHub limits a contribution collection to one year. Keep these ranges
    # disjoint and use the calendar total, which already includes restricted activity.
    if not years:
        return 0
    fields = "\n".join(
        f'y{year}: contributionsCollection(from: "{year}-01-01T00:00:00Z", '
        f'to: "{year}-12-31T23:59:59Z") {{ contributionCalendar {{ totalContributions }} }}'
        for year in years
    )
    return sum(
        collection["contributionCalendar"]["totalContributions"]
        for collection in user_query(fields).values()
    )


def indexed_commits():
    # Search covers default branches of repositories the token can access.
    result = api("search/commits", "-X", "GET", "-f", f"q=author:{LOGIN}", "-F", "per_page=1")
    if result["incomplete_results"]:
        raise RuntimeError("GitHub returned an incomplete commit count; the card was not changed.")
    return result["total_count"]


def render_card(stats, since):
    description = "; ".join(f"{label}: {count:,}" for label, count in stats)
    rows = "\n".join(
        f'  <text class="label" x="28" y="{y}">{label}</text>\n'
        f'  <text class="value" x="472" y="{y}" text-anchor="end">{count:,}</text>'
        for (label, count), y in zip(stats, range(104, 225, 30))
    )
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="500" height="250" viewBox="0 0 500 250" role="img" aria-labelledby="title description">
  <title id="title">JohnyDev's lifetime GitHub stats</title>
  <desc id="description">{description}</desc>
  <style>
    text {{ font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif; }}
    .title {{ fill: #7aa2f7; font-size: 23px; font-weight: 700; }}
    .subtitle {{ fill: #a9b1d6; font-size: 14px; }}
    .label, .value {{ font-size: 17px; font-weight: 600; }}
    .label {{ fill: #c0caf5; }}
    .value {{ fill: #7dcfff; }}
  </style>
  <rect x="0" y="0" width="500" height="250" rx="8" fill="#1a1b26"/>
  <text class="title" x="28" y="38">JohnyDev's GitHub Stats</text>
  <text class="subtitle" x="28" y="62">Lifetime activity since {since}</text>
{rows}
</svg>
"""


def main():
    user = user_query(
        "createdAt pullRequests { totalCount } issues { totalCount } "
        "contributionsCollection { contributionYears }"
    )
    stats = [
        ("Commits", indexed_commits()),
        ("Pull requests opened", user["pullRequests"]["totalCount"]),
        ("GitHub contributions", lifetime_contributions(user["contributionsCollection"]["contributionYears"])),
        ("Stars earned", public_stars()),
        ("Issues opened", user["issues"]["totalCount"]),
    ]
    OUTPUT.write_text(render_card(stats, user["createdAt"][:4]), encoding="utf-8")
    for label, count in stats:
        print(f"{label}: {count:,}")


if __name__ == "__main__":
    main()
