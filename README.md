# 大模型技能合集

面向中文用户的 AI 技能合集，持续追踪 GitHub 热门技能，提供中文说明、原仓库下载地址、豆包使用指南和自动收录。

## 本地预览

需要 Python 3.10 或更新版本。项目使用原生 HTML、CSS 和 JavaScript。

```bash
python3 site/build.py
python3 -m http.server 8000 --directory docs
```

打开 http://localhost:8000。发布目录为 `docs/`，站内静态资源使用相对路径，兼容 GitHub Pages 项目子路径。

## GitHub Pages

在 [Settings → Pages](https://github.com/jiarus/llm-skill-room/settings/pages) 的 **Build and deployment** 将 **Source** 设为 **GitHub Actions**，然后从 Actions 手动运行 **Update skills and publish Pages**。网站地址为 https://jiarus.github.io/llm-skill-room/，首次成功部署后生效。

工作流每天北京时间约 09:23 启动，也支持手动启动。它使用仓库自带的 `GITHUB_TOKEN` 读取公开 GitHub 仓库，抓取通过 `SKILL.md` 识别的候选仓库，写入榜单和星标快照，构建并发布页面。任务的执行时间受 GitHub 调度影响。采集失败时继续用上次保存的数据构建和发布页面。

## 榜单和下载方式

- **技能库**默认展示按 GitHub Star 排序、仓库中确实包含 `SKILL.md` 的前 100 个技能，也可选择“最新收录”或“最近更新”。收录日期从启用记录后开始保留；此前的旧记录保持原顺序。“最近更新”使用 GitHub 仓库最近推送时间，并不保证每次都是技能文件变化。
- **周榜**仅纳入能找到 `SKILL.md` 的公开仓库，并以 GitHub 返回的近 7 天每日新增 Star 总量排序。首页展示前五个代表技能。Star 属于整个仓库，不代表单个技能的使用量；多用途项目也可能因为仓库热度较高而上榜。
- **自动发现**只索引包含 `SKILL.md` 的公开仓库。周榜每个仓库优先选总入口作为代表技能；默认同步代表技能。需要完整收录多技能仓库时可将仓库根链接加入固定来源（如 `dreammis/social-auto-upload`）。本站不保存技能 ZIP；详情页和安装消息给出固定版本的 GitHub 原仓库 ZIP、技能目录和来源链接。

## 使用链接自动收录

在技能库点“搜索 GitHub 技能”，粘贴公开仓库、技能目录或 `SKILL.md` 链接并提交收录请求。登录 GitHub 后，工作流会自动检查、同步、重建并发布页面；新提交的技能会进入技能库，无需手动改代码或重新部署。一个仓库里的多个技能会分别出现在目录里。

维护者可在工作流 **Update skills and publish Pages** 中填写 `skill_url`，或将固定来源写入 `site/sync-sources.json`。自动导入的目录和来源记录保存在 `data/imported.json`。定时运行会检查已收录来源有无新版本。

## GitHub Trending 技能

首页 GitHub Trending 区域读取 GitHub 官方近一周 Trending 页面，按原榜顺序展示最多 4 个技能项目。仓库需要有真实的 `SKILL.md`（包含名称、用途和正文），同时以技能为主要用途或包含多个技能；测试样例目录不计入。普通开源项目即使顺带附有一个技能文件，也不会进入这块区域。GitHub 没有公开的 Trending API；页面结构变化或暂时不可访问时继续使用上次成功的快照，快照超过 7 天时首页不展示旧榜。已经收录的项目链接到本站技能详情，未收录的链接到 GitHub 技能原文；它与本站依据每日 Star 快照计算的「近 7 天热门技能」是两份不同的榜单。

仓库所有者可用 [固定收录技能](https://github.com/jiarus/llm-skill-room/issues/new?template=featured.yml) 从已收录的技能中保留最多 4 个，即使不在自动收录前 100 名仍留在技能库；该设置不改变 GitHub Trending 榜。其他人的同名请求不会修改固定列表。

本站尚未采集可核实的下载计数，因此不使用“下载最多”作为排行。

## 访问量统计

项目支持 GoatCounter 的免费托管统计。创建 GoatCounter 站点并打开 **Allow adding visitor counts on your website** 后，在 GitHub 仓库的 **Settings → Secrets and variables → Actions → Variables** 添加 `GOATCOUNTER_CODE`，值填写账号子域名（例如 `my-site`，不含 `.goatcounter.com`）。下次自动发布时会启用全站访问计数；没有配置时不加载统计脚本。统计服务暂时不可用时，网页内容仍可正常访问。

同步时会临时读取上游 ZIP 来识别技能目录和项目介绍，不把 ZIP 写入仓库或发布站点，也不执行其中的技能文件。下载直接使用 GitHub 的 `codeload.github.com` 文件域名；国内访问速度因网络而异，不保证加速。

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

