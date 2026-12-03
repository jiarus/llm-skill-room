# 大模型技能合集

面向中文用户的 AI 技能合集，持续追踪 GitHub 热门技能，提供中文说明、技能包下载、豆包安装指南和自动收录。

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

- **技能库**默认展示按 GitHub Star 排序、仓库中确实包含 `SKILL.md` 的前 100 个技能，也可选择“最新收录”或“最近更新”。收录日期从启用记录后开始保留；此前的旧记录保持原顺序。“最近更新”使用 GitHub 仓库最近推送时间，并不保证每次都是技能文件变化。
- **周榜**按来源仓库在当前与 7 天前快照之间的净增 Star 排序。首页展示前五项。首周数据积累期间，先展示近期发现的技能并注明口径。
- **自动发现**只索引包含 `SKILL.md` 的公开仓库。每日尝试同步前 100 个技能。符合 MIT 或 Apache-2.0 许可且在容量范围内的技能会镜像为本站下载包，其他技能保留上游链接。

## 原文与中文项目说明

技能详情中的“技能原文”来自该技能自己的 `SKILL.md`，仓库的 `README.cn.md` 等中文版 README 属于项目介绍，两者不会混作同一篇文档。同步时优先识别作者提供的中文版 README，在技能详情显示原作者的中文项目简介，并链接到对应版本的完整文件。没有中文版时显示 GitHub About。所有已收录技能都会保留自己的 `SKILL.md` 正文；每次发布将覆盖情况写入 `data/source-audit.json`，方便核查缺失项。

## 使用链接自动收录

在技能库点“搜索 GitHub 技能”，粘贴公开仓库、技能目录或 `SKILL.md` 链接并提交收录请求。登录 GitHub 后，工作流会自动检查、同步、重建并发布页面；新提交的技能会进入技能库，无需手动改代码或重新部署。一个仓库里的多个技能会分别出现在目录里。

维护者可在工作流 **Update skills and publish Pages** 中填写 `skill_url`，或将固定来源写入 `site/sync-sources.json`。自动导入的目录和来源记录保存在 `data/imported.json`。定时运行会检查已收录来源有无新版本。

## 管理首页精选

首页“小屋精选”由站长手动挑选，与自动计算的近 7 天 Star 增长榜分开。仓库所有者打开 [更新首页精选](https://github.com/jiarus/llm-skill-room/issues/new?template=featured.yml)，从已收录技能的详情页复制 1～4 个本站链接，每行一个并按展示顺序填写，提交 Issue 后工作流会自动更新、发布并回复结果。每次提交会整体替换当前精选，无须后台或修改代码。其他人的同名请求不会改动精选。

本站尚未采集可核实的下载计数，因此不使用“下载最多”作为排行。

## 访问量统计

项目支持 GoatCounter 的免费托管统计。创建 GoatCounter 站点并打开 **Allow adding visitor counts on your website** 后，在 GitHub 仓库的 **Settings → Secrets and variables → Actions → Variables** 添加 `GOATCOUNTER_CODE`，值填写账号子域名（例如 `my-site`，不含 `.goatcounter.com`）。下次自动发布时会启用全站访问计数；没有配置时不加载统计脚本。统计服务暂时不可用时，网页内容仍可正常访问。

自动镜像限可识别的 MIT 和 Apache-2.0 技能，保留上游许可和固定版本。其他技能保留可搜索的来源链接。同步只读取上游 ZIP，技能文件在构建期间不执行。

豆包工作电脑版可通过「技能·连接器·伙伴」上传技能包。其它工具须支持 Agent Skills 格式；安装位置按对应工具说明配置。
## 自动翻译

榜单更新时可选调用 Cloudflare Workers AI，为新发现或内容有变化的技能生成中文标题和用途说明。翻译结果按技能内容缓存，每次最多处理 25 个技能。未配置、调用失败或额度用尽时，网站仍会照常发布，并保留原有说明。

启用翻译：

1. 在 Cloudflare 创建 API Token，将权限限制为目标账户的 **Workers AI Read**。
2. 在 GitHub 仓库 **Settings → Secrets and variables → Actions** 中：
   - 在 **Secrets** 添加 `CLOUDFLARE_API_TOKEN`。
   - 在 **Variables** 添加 `CLOUDFLARE_ACCOUNT_ID`。
3. 后续每日自动更新会使用模型 `@cf/qwen/qwen3.8-27b`。

Workers AI 免费计划每日有 10,000 Neurons 额度，按 UTC 00:00 重置；免费额度耗尽后，免费计划的请求会失败，翻译跳过且页面仍正常发布。升级到付费计划后，超出免费额度的用量会按模型价格计费。创建 API Token 时不设置过期时间，可避免固定 90 天后失效；请仅保存到 GitHub Secret，不要提交到仓库。
