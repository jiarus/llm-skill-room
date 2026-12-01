# 大模型技能小屋

面向中文用户的 Agent Skills 目录。支持用中文搜索和浏览，直接下载同站 ZIP，根据 GitHub 链接自动收录技能，以及浏览 GitHub 近 7 天热度。

## 本地预览

需要 Python 3.10 或更新版本。项目使用原生 HTML、CSS 和 JavaScript。

```bash
python3 site/build.py
python3 -m http.server 8000 --directory docs
```

打开 http://localhost:8000。发布目录为 `docs/`，资源和下载使用相对路径，兼容 GitHub Pages 项目子路径。

## GitHub Pages

在 [Settings → Pages](https://github.com/jiarus/llm-skill-room/settings/pages) 的 **Build and deployment** 将 **Source** 设为 **GitHub Actions**，然后从 Actions 手动运行 **Update skills and publish Pages**。网站地址为 https://jiarus.github.io/llm-skill-room/，首次成功部署后生效。

工作流每天北京时间约 09:23 启动，也支持手动启动。它使用仓库自带的 `GITHUB_TOKEN` 读取公开 GitHub 仓库，抓取通过 `SKILL.md` 识别的候选仓库，写入榜单和星标快照，构建并发布页面。任务的执行时间受 GitHub 调度影响。采集失败时继续用上次保存的数据构建和发布页面。

## 榜单和下载数据

- **目录**位于 `site/catalog.json`，分发文件位于 `skills/<id>/`。运行构建会重新生成一技能一 ZIP、页面与下载校验值。
- **周榜**按同一来源仓库在当前与 7 天前快照之间的净增 Star 排序。仓库只能代表其展示技能的来源热度。首周先展示收录列表，有两期可比快照后才生成名次。
- **自动发现**只索引包含 `SKILL.md` 的公开仓库，展示上游链接。周榜发现的仓库可以通过下述流程收录进下载目录。

## 使用链接自动收录

在首页选择「GitHub 链接」，粘贴公开仓库、技能目录或 `SKILL.md` 的链接。若未收录，点击「提交自动同步」，登录 GitHub 后提交预填 Issue。仓库会自动找出技能、记录来源和版本，并回复处理结果。一个仓库里的多个技能会分别出现在目录里。

维护者可在工作流 **Update skills and publish Pages** 中填写 `skill_url`，或将固定来源写入 `site/sync-sources.json`。自动导入的目录和来源记录保存在 `data/imported.json`。定时运行会检查已收录来源有无新版本。

自动镜像限可识别的 MIT 和 Apache-2.0 技能，保留上游许可和固定版本。其他技能保留可搜索的来源链接。同步只读取上游 ZIP，技能文件在构建期间不执行。
