import json
import os
import re
import urllib.request

START_MARKER = "<!-- PROJECTS:START -->"
END_MARKER = "<!-- PROJECTS:END -->"
MAX_PROJECTS = 8


def fetch_repos(owner: str, token: str | None) -> list[dict]:
    """Fetch public non-fork, non-empty repositories owned by the user."""
    url = f"https://api.github.com/users/{owner}/repos?type=owner&sort=pushed&per_page=100"
    headers = {
        "Accept": "application/vnd.github+json",
        "User-Agent": "profile-readme-updater",
    }
    if token:
        headers["Authorization"] = f"Bearer {token}"

    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=20) as resp:
        return json.loads(resp.read().decode("utf-8"))


def escape_cell(text: str) -> str:
    """Escape markdown table pipes and collapse newlines."""
    return " ".join(text.splitlines()).replace("|", "\\|").strip()


def format_tech(repo: dict) -> str:
    """Build compact tech stack tags from primary language and up to 2 topics."""
    tags: list[str] = []
    lang = repo.get("language")
    if lang:
        tags.append(f"`{lang}`")
    for topic in repo.get("topics") or []:
        if topic in ("featured", "hide"):
            continue
        if len(tags) >= 3:
            break
        tags.append(f"`{topic}`")
    return " · ".join(tags) if tags else "`—`"


def select_repos(repos: list[dict], owner: str) -> list[dict]:
    """Filter out profile repo, forks, archived, hidden, and empty repos."""
    candidates = []
    for r in repos:
        name = r.get("name", "")
        topics = set(r.get("topics") or [])
        if (
            r.get("private")
            or name.lower() == owner.lower()
            or r.get("fork")
            or r.get("archived")
            or r.get("size", 0) == 0
            or "hide" in topics
        ):
            continue
        candidates.append(r)

    # Sort: featured topic first, then stars desc, then pushed_at desc.
    candidates.sort(
        key=lambda r: (
            1 if "featured" in (r.get("topics") or []) else 0,
            r.get("stargazers_count", 0),
            r.get("pushed_at", ""),
        ),
        reverse=True,
    )
    return candidates[:MAX_PROJECTS]


def build_table(repos: list[dict]) -> str:
    """Render selected repositories as a Markdown table."""
    lines = [
        "| 项目 | 定位与亮点 | 核心技术 | 最近更新 |",
        "|---|---|---|---|",
    ]
    for r in repos:
        name = r["name"]
        url = r["html_url"]
        stars = r.get("stargazers_count", 0)
        star_badge = f" (★ {stars})" if stars > 0 else ""
        title = f"[**{name}**]({url}){star_badge}"
        desc = escape_cell(r.get("description") or "暂无简介")
        tech = format_tech(r)
        updated = (r.get("pushed_at") or "")[:10] or "—"
        lines.append(f"| {title} | {desc} | {tech} | `{updated}` |")
    return "\n".join(lines)


def main() -> None:
    owner = os.environ.get("GITHUB_REPOSITORY_OWNER") or "qwe12347df"
    token = os.environ.get("GITHUB_TOKEN")
    readme_path = os.environ.get("README_PATH", "README.md")

    with open(readme_path, "r", encoding="utf-8") as f:
        content = f.read()

    pattern = re.compile(
        rf"{re.escape(START_MARKER)}.*?{re.escape(END_MARKER)}",
        re.DOTALL,
    )
    if not pattern.search(content):
        raise ValueError("Project markers not found in README.md")

    repos = select_repos(fetch_repos(owner, token), owner)
    table = build_table(repos)
    replacement = f"{START_MARKER}\n{table}\n{END_MARKER}"
    updated_content = pattern.sub(replacement, content, count=1)

    if updated_content != content:
        with open(readme_path, "w", encoding="utf-8", newline="\n") as f:
            f.write(updated_content)
        print(f"Updated {readme_path} with {len(repos)} repositories.")
    else:
        print("No changes needed.")


if __name__ == "__main__":
    main()
