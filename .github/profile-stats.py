"""Render GitHub repository statistics and recent activity."""

import json
import os
import subprocess
from collections import Counter
from pathlib import Path
from xml.sax.saxutils import escape

QUERY = """
query($login: String!, $endCursor: String) {
  user(login: $login) {
    contributionsCollection {
      totalCommitContributions
      totalPullRequestContributions
      totalRepositoriesWithContributedCommits
    }
    repositories(first: 50, after: $endCursor, privacy: PUBLIC, isFork: false,
                 ownerAffiliations: [OWNER]) {
      pageInfo { hasNextPage endCursor }
      nodes {
        stargazerCount
        forkCount
        languages(first: 100) { edges { size node { name } } }
      }
    }
  }
}
"""
COLORS = ["#80c8ff", "#559cf0", "#9cafff", "#72e0db", "#c0bcfc", "#6796bb"]


def profile_data(login):
    response = subprocess.check_output(
        ["gh", "api", "graphql", "--paginate", "--slurp",
         "-f", f"query={QUERY}", "-f", f"login={login}"],
        text=True,
    )
    users = [page["data"]["user"] for page in json.loads(response)]
    repositories = [repo for user in users for repo in user["repositories"]["nodes"]]
    return repositories, users[0]["contributionsCollection"]


def metric_row(metrics, baseline):
    items = []
    for index, (label, count) in enumerate(metrics):
        x = 28 + index * 186
        items.extend([
            f'<text x="{x}" y="{baseline}" fill="#99d2ff" font-size="27" '
            f'font-weight="700">{count:,}</text>',
            f'<text x="{x}" y="{baseline + 22}" fill="#bdcee7" '
            f'font-size="16">{label}</text>',
        ])
    return items


def render(repositories, activity):
    language_sizes = Counter()
    for repo in repositories:
        if repo["languages"]:
            for edge in repo["languages"]["edges"]:
                language_sizes[edge["node"]["name"]] += edge["size"]

    total_bytes = language_sizes.total()
    languages = language_sizes.most_common(5)
    other_bytes = total_bytes - sum(size for _, size in languages)
    if other_bytes:
        languages.append(("Other languages", other_bytes))

    items = [
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 600 372" '
        'role="img" aria-labelledby="title description">',
        '<title id="title">GitHub statistics</title>',
        '<desc id="description">Public repository totals, contribution activity '
        'over the past year, and programming language shares by bytes.</desc>',
        '<rect x="1" y="1" width="598" height="370" rx="16" '
        'fill="#0b1731" stroke="#35527c"/>',
        '<g font-family="system-ui, sans-serif">',
        '<text x="28" y="39" fill="#e4f2ff" font-size="24" font-weight="700">'
        'GitHub statistics</text>',
    ]
    repository_totals = [
        ("Public repositories", len(repositories)),
        ("Stars received", sum(repo["stargazerCount"] for repo in repositories)),
        ("Forks received", sum(repo["forkCount"] for repo in repositories)),
    ]
    items.extend(metric_row(repository_totals, 76))

    items.append(
        '<text x="28" y="138" fill="#e4f2ff" font-size="20" font-weight="700">'
        'Activity over the past year</text>'
    )
    recent_activity = [
        ("Commits contributed", activity["totalCommitContributions"]),
        ("Pull requests opened", activity["totalPullRequestContributions"]),
        ("Repos with commits", activity["totalRepositoriesWithContributedCommits"]),
    ]
    items.extend(metric_row(recent_activity, 173))

    items.extend([
        '<text x="28" y="235" fill="#e4f2ff" font-size="20" font-weight="700">'
        'Programming languages</text>',
        '<text x="28" y="257" fill="#bdcee7" font-size="15">'
        'Share of bytes in public, non-fork repositories</text>',
    ])
    bar_x = 28
    for index, (language, size) in enumerate(languages):
        share = size / total_bytes
        color = COLORS[index]
        width = 544 * share
        x = 28 + (index % 2) * 282
        y = 306 + (index // 2) * 24
        items.extend([
            f'<rect x="{bar_x:.3f}" y="271" width="{width:.3f}" height="11" fill="{color}"/>',
            f'<circle cx="{x + 5}" cy="{y - 5}" r="5" fill="{color}"/>',
            f'<text x="{x + 16}" y="{y}" fill="#e4f2ff" font-size="17">'
            f'{escape(language)} · {share:.1%}</text>',
        ])
        bar_x += width
    if not languages:
        items.append('<text x="28" y="300" fill="#bdcee7">No language data</text>')
    items.append('</g></svg>')
    return "\n".join(items) + "\n"


if __name__ == "__main__":
    output = Path("img/profile/statistics.svg")
    output.parent.mkdir(parents=True, exist_ok=True)
    repositories, activity = profile_data(os.environ["PROFILE_LOGIN"])
    output.write_text(render(repositories, activity), encoding="utf-8")
