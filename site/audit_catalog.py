"""Report whether every published skill has its own readable SKILL.md body."""
import json
from pathlib import Path

from build import ROOT, catalog_skills, load


def main():
    trending = load("data/trending.json")
    imported = load("data/imported.json")
    featured = load("data/featured.json").get("ids", [])
    skills = catalog_skills(trending, imported, featured)
    missing = []
    localized = {}
    for skill in skills:
        details_path = skill.get("details_path")
        has_path = bool(details_path and (ROOT / details_path).is_file())
        if not (skill.get("details") or has_path or skill.get("archive")):
            missing.append(skill["id"])
        if skill.get("repo_intro_zh") and skill.get("repo_readme_zh"):
            localized[skill["repo"].casefold()] = skill["repo_readme_zh"]
    report = {
        "repositories": len({skill["repo"].casefold() for skill in skills if skill.get("repo")}),
        "skills": len(skills),
        "missing_source_text": sorted(missing),
        "native_chinese_readmes": [
            {"repo": repo, "path": path} for repo, path in sorted(localized.items())
        ],
    }
    target = ROOT / "data/source-audit.json"
    target.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Audited {report['repositories']} repositories and {len(skills)} skills; "
          f"{len(missing)} missing source documents; {len(localized)} native Chinese project READMEs")
    for skill_id in missing[:20]:
        print(f"Missing SKILL.md body: {skill_id}")


if __name__ == "__main__":
    main()
