"""Update the editor's homepage picks from a repository-owner GitHub Issue."""
import argparse
import json
import os
import re
from pathlib import Path
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
SITE_LINK = re.compile(r"https://jiarus\.github\.io/llm-skill-room/skills/([a-z0-9-]+)/?", re.I)


def update(results):
    event = json.loads(Path(os.environ["GITHUB_EVENT_PATH"]).read_text(encoding="utf-8"))
    issue = event["issue"]
    owner = os.environ["GITHUB_REPOSITORY"].split("/", 1)[0]
    if issue["user"]["login"].casefold() != owner.casefold():
        raise ValueError("Only the repository owner can update featured skills.")
    ids = SITE_LINK.findall(issue.get("body") or "")
    available = set(json.loads((ROOT / "data/imported.json").read_text(encoding="utf-8"))["skills"])
    if not 1 <= len(ids) <= 4:
        message = "请按展示顺序粘贴 1～4 条本站技能详情页链接，每行一条。"
        accepted = False
    elif len(set(ids)) != len(ids):
        message = "有重复的技能链接，请每个技能只填一次。"
        accepted = False
    elif any(skill_id not in available for skill_id in ids):
        message = "有链接尚未同步为可长期保留的技能。请先在技能库提交收录，成功后再加入精选。"
        accepted = False
    else:
        target = ROOT / "data/featured.json"
        target.write_text(json.dumps({"ids": ids}, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        message = f"已设置首页精选 {len(ids)} 条，页面发布后生效。"
        accepted = True
    results.write_text(json.dumps({"number": issue["number"], "message": message, "close": accepted}, ensure_ascii=False), encoding="utf-8")
    print(message)


def report(results):
    result = json.loads(results.read_text(encoding="utf-8"))
    endpoint = f"https://api.github.com/repos/{os.environ['GITHUB_REPOSITORY']}/issues/{result['number']}"
    requests = [("POST", endpoint + "/comments", {"body": result["message"]})]
    if result["close"]:
        requests.append(("PATCH", endpoint, {"state": "closed"}))
    for method, url, payload in requests:
        request = Request(url, method=method, data=json.dumps(payload).encode("utf-8"), headers={
            "Authorization": f"Bearer {os.environ['GITHUB_TOKEN']}",
            "Content-Type": "application/json",
            "Accept": "application/vnd.github+json",
            "User-Agent": "llm-skill-room-featured",
            "X-GitHub-Api-Version": "2022-11-28",
        })
        with urlopen(request, timeout=20) as response:
            response.read()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--report", action="store_true")
    parser.add_argument("results", type=Path)
    args = parser.parse_args()
    report(args.results) if args.report else update(args.results)
