"""Render GitHub statistics for public, non-fork repositories."""

import json
import os
import subprocess
from collections import Counter
from pathlib import Path
from xml.sax.saxutils import escape

QUERY = """
query($login: String!, $endCursor: String) {
  user(login: $login) {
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


def public_repositories(login):
    response = subprocess.check_output(
        ["gh", "api", "graphql", "--paginate", "--slurp",
         "-f", f"query={QUERY}", "-f", f"login={login}"],
        text=True,
    )
    return [
        repo
        for page in json.loads(response)
        for repo in page["data"]["user"]["repositories"]["nodes"]
    ]


def render(repositories):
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
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 520 322" '
        'role="img" aria-labelledby="title description">',
        '<title id="title">GitHub statistics</title>',
        '<desc id="description">Public, non-fork repository counts and language '
        'shares by bytes as reported by GitHub.</desc>',
        '<rect x="1" y="1" width="518" height="320" rx="16" '
        'fill="#0b1731" stroke="#35527c"/>',
        '<g font-family="system-ui, sans-serif">',
        '<text x="24" y="37" fill="#e4f2ff" font-size="22" font-weight="700">'
        'GitHub statistics</text>',
    ]
    metrics = [
        ("Public repositories", len(repositories)),
        ("Stars received", sum(repo["stargazerCount"] for repo in repositories)),
        ("Forks received", sum(repo["forkCount"] for repo in repositories)),
    ]
    for index, (label, count) in enumerate(metrics):
        x = 24 + index * 164
        items.extend([
            f'<text x="{x}" y="79" fill="#99d2ff" font-size="25" '
            f'font-weight="700">{count:,}</text>',
            f'<text x="{x}" y="101" fill="#bdcee7" font-size="14">{label}</text>',
        ])

    items.extend([
        '<path d="M24 122H496" stroke="#35527c"/>',
        '<text x="24" y="154" fill="#e4f2ff" font-size="18" font-weight="700">'
        'Programming languages</text>',
        '<text x="24" y="176" fill="#bdcee7" font-size="13">'
        'Share of bytes in public, non-fork repositories</text>',
    ])
    bar_x = 24
    for index, (language, size) in enumerate(languages):
        share = size / total_bytes
        color = COLORS[index]
        width = 472 * share
        x = 24 + (index % 2) * 248
        y = 239 + (index // 2) * 25
        items.extend([
            f'<rect x="{bar_x:.3f}" y="193" width="{width:.3f}" height="10" fill="{color}"/>',
            f'<circle cx="{x + 5}" cy="{y - 5}" r="5" fill="{color}"/>',
            f'<text x="{x + 16}" y="{y}" fill="#e4f2ff" font-size="15">'
            f'{escape(language)} · {share:.1%}</text>',
        ])
        bar_x += width
    if not languages:
        items.append('<text x="24" y="220" fill="#bdcee7">No language data</text>')
    items.append('</g></svg>')
    return "\n".join(items) + "\n"


if __name__ == "__main__":
    output = Path("img/profile/statistics.svg")
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(render(public_repositories(os.environ["PROFILE_LOGIN"])), encoding="utf-8")
