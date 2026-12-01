"""Select every commit from a GitHub push, or the PR merge commit."""

import json
import os
import re
from pathlib import Path


def select_commits(event_name, event, github_sha):
    if event_name == "push":
        commits = event.get("commits")
        if not isinstance(commits, list):
            raise ValueError("Push event is missing its commit list.")
        hashes = list(dict.fromkeys(item["id"] for item in commits))
    else:
        hashes = [github_sha]
    if not hashes:
        hashes = [github_sha]
    if len(hashes) > 256:
        raise ValueError("GitHub matrix limit is 256 commits; split the push.")
    if any(not isinstance(sha, str) or not re.fullmatch(r"[0-9a-f]{40}|[0-9a-f]{64}", sha) for sha in hashes):
        raise ValueError("Invalid commit SHA in event.")
    return hashes


def main():
    event = json.loads(Path(os.environ["GITHUB_EVENT_PATH"]).read_text(encoding="utf-8"))
    commits = select_commits(os.environ["GITHUB_EVENT_NAME"], event, os.environ["GITHUB_SHA"])
    with Path(os.environ["GITHUB_OUTPUT"]).open("a", encoding="utf-8") as output:
        output.write("matrix=" + json.dumps({"sha": commits}, separators=(",", ":")) + "\n")
    print(f"Selected {len(commits)} commit(s) for CI.")


if __name__ == "__main__":
    main()
