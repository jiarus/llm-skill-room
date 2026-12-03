const scriptDirectory = new URL(".", document.currentScript.src);
const siteUrl = new URL("../", scriptDirectory);
const catalogUrl = new URL("catalog/", siteUrl);
const currentUrl = new URL(location.href);

if (document.body.dataset.page === "home" && (currentUrl.hash === "#catalog" || currentUrl.searchParams.has("repo"))) {
  const destination = new URL(catalogUrl);
  destination.search = currentUrl.search;
  location.replace(destination);
}
const skillCards = [...document.querySelectorAll(".skill-card[data-category]")];
const sortSelect = document.querySelector("#catalog-sort");
const skillGrid = document.querySelector("#skill-grid");
const originalPositions = new Map(skillCards.map((card, index) => [card, index]));
const input = document.querySelector("#search-input");
const categoryButtons = [...document.querySelectorAll("[data-filter]")];
const batchSize = 12;
let visibleLimit = batchSize;
let selectedRepo = currentUrl.searchParams.get("repo")?.toLowerCase() || "";

function normalize(value) {
  return value.normalize("NFKC").toLocaleLowerCase("zh-CN").trim();
}

function applyFilters(category) {
  const terms = normalize(input.value).split(/\s+/).filter(Boolean);
  let count = 0;
  for (const card of skillCards) {
    const matches = (!category || card.dataset.category === category)
      && (!selectedRepo || card.dataset.repo === selectedRepo)
      && terms.every((term) => normalize(card.dataset.search).includes(term));
    if (matches) count++;
    card.hidden = !matches || count > visibleLimit;
  }
  for (const button of categoryButtons) {
    button.setAttribute("aria-pressed", String(button.dataset.filter === category));
  }
  document.querySelector("#result-count").textContent = `共 ${count} 个技能`;
  document.querySelector("#search-empty").hidden = count > 0;
  document.querySelector("#show-more").hidden = count <= visibleLimit;
  const repoFilter = document.querySelector("#repo-filter");
  repoFilter.hidden = !selectedRepo;
  repoFilter.querySelector("p").textContent = selectedRepo ? `仓库：${selectedRepo}` : "";
}

function sortCards() {
  const field = sortSelect.value === "newest" ? "addedAt" : "updatedAt";
  skillCards.sort((a, b) => {
    if (sortSelect.value === "default") return originalPositions.get(a) - originalPositions.get(b);
    return (b.dataset[field] || "").localeCompare(a.dataset[field] || "")
      || originalPositions.get(a) - originalPositions.get(b);
  });
  skillGrid.append(...skillCards);
}

function resetLimit(category) {
  visibleLimit = batchSize;
  applyFilters(category);
}

function clearRepo() {
  selectedRepo = "";
  updateSearchUrl();
}

function updateSearchUrl() {
  const url = new URL(location.href);
  const query = input.value.trim();
  if (selectedRepo) url.searchParams.set("repo", selectedRepo);
  else url.searchParams.delete("repo");
  if (query) url.searchParams.set("q", query);
  else url.searchParams.delete("q");
  if (sortSelect?.value && sortSelect.value !== "default") url.searchParams.set("sort", sortSelect.value);
  else url.searchParams.delete("sort");
  history.replaceState(null, "", url);
}

function focusResults() {
  document.querySelector("#result-count").focus();
}

if (input) {
  input.value = currentUrl.searchParams.get("q") || "";
  const initialSort = currentUrl.searchParams.get("sort");
  if (["newest", "updated"].includes(initialSort)) sortSelect.value = initialSort;
  sortCards();
  sortSelect.addEventListener("change", () => {
    sortCards();
    updateSearchUrl();
    resetLimit(activeCategory());
  });
  const activeCategory = () => document.querySelector('[data-filter][aria-pressed="true"]').dataset.filter;
  input.addEventListener("input", () => resetLimit(activeCategory()));
  document.querySelector("#show-more").addEventListener("click", () => {
    visibleLimit += batchSize;
    applyFilters(activeCategory());
  });
  document.querySelector("[data-clear-repo]").addEventListener("click", () => {
    clearRepo();
    resetLimit(activeCategory());
  });
  document.querySelector("#skill-search").addEventListener("submit", (event) => {
    event.preventDefault();
    updateSearchUrl();
    resetLimit(activeCategory());
    focusResults();
  });
  for (const button of categoryButtons) {
    button.addEventListener("click", () => resetLimit(button.dataset.filter));
  }
  document.querySelector("[data-reset]").addEventListener("click", () => {
    input.value = "";
    clearRepo();
    resetLimit("");
    focusResults();
  });
  applyFilters("");
}

const dialog = document.querySelector("#link-dialog");
const linkInput = document.querySelector("#github-link");
const linkResult = document.querySelector("#link-result");
const githubSearchInput = document.querySelector("#github-search-input");
const githubSearchResults = document.querySelector("#github-search-results");

function selectDialogTab(name) {
  for (const button of dialog.querySelectorAll("[data-dialog-tab]")) {
    const selected = button.dataset.dialogTab === name;
    button.setAttribute("aria-selected", String(selected));
    dialog.querySelector(`[data-dialog-panel="${button.dataset.dialogTab}"]`).hidden = !selected;
  }
  (name === "search" ? githubSearchInput : linkInput)?.focus();
}

dialog?.querySelectorAll("[data-dialog-tab]").forEach((button) => button.addEventListener("click", () => {
  selectDialogTab(button.dataset.dialogTab);
}));

document.querySelectorAll("[data-open-links]").forEach((button) => button.addEventListener("click", () => {
  dialog.showModal();
  selectDialogTab("search");
}));
document.querySelector("[data-close-links]")?.addEventListener("click", () => dialog.close());
if (dialog && currentUrl.searchParams.get("import") === "1") {
  dialog.showModal();
  selectDialogTab("link");
}

function parseGitHubLink(value) {
  const url = new URL(value.includes("://") ? value : `https://${value}`);
  const parts = url.pathname.split("/").filter(Boolean).map(decodeURIComponent);
  if (url.protocol !== "https:" || url.hostname !== "github.com" || url.port
      || url.username || url.password || parts.length < 2
      || !/^[\w.-]+$/.test(parts[0]) || !/^[\w.-]+$/.test(parts[1])) {
    throw new Error("Invalid GitHub URL");
  }
  const repo = `${parts[0]}/${parts[1].replace(/\.git$/i, "")}`.toLowerCase();
  const suffix = parts.slice(2);
  if (suffix.length && (!["tree", "blob"].includes(suffix[0]) || suffix.length < 2
      || (suffix[0] === "blob" && suffix.at(-1) !== "SKILL.md")
      || suffix.slice(1).some((part) => part.includes("/") || part.includes("\\") || part === "." || part === ".."))) {
    throw new Error("Only repository and skill URLs are supported");
  }
  return {repo, suffix, url: `https://github.com/${[repo, ...suffix.map(encodeURIComponent)].join("/")}`};
}

async function listedSkills() {
  const response = await fetch(new URL("skills-index.json", siteUrl));
  if (!response.ok) throw new Error("Could not load catalog");
  return response.json();
}

function matchesSource(item, parsed) {
  if (item.repo !== parsed.repo) return false;
  if (!parsed.suffix.length) return true;
  const [kind, ...rest] = parsed.suffix;
  if (kind === "blob") rest.pop();
  const remote = rest.join("/");
  const refs = [item.ref || item.default_branch, item.commit];
  return refs.some((ref) => {
    if (remote === ref) return true;
    if (!remote.startsWith(`${ref}/`)) return false;
    const path = remote.slice(ref.length + 1);
    return path === item.path || item.path.startsWith(`${path}/`) || path.startsWith(`${item.path}/`);
  });
}

function link(text, href) {
  const anchor = document.createElement("a");
  anchor.textContent = text;
  anchor.href = href;
  return anchor;
}

let lookup = 0;
document.querySelector("#link-form")?.addEventListener("submit", async (event) => {
  event.preventDefault();
  const request = ++lookup;
  linkResult.replaceChildren();
  let parsed;
  try {
    parsed = parseGitHubLink(linkInput.value.trim());
  } catch {
    linkResult.textContent = "请输入 GitHub 仓库主页或技能目录的链接。";
    return;
  }
  linkResult.textContent = "正在查找…";
  try {
    const matches = (await listedSkills()).filter((item) => matchesSource(item, parsed));
    if (request !== lookup) return;
    if (!matches.length) {
      const message = document.createElement("p");
      message.textContent = "小屋还没有这个技能。提交链接后，我们会自动检查并尝试同步。";
      const note = document.createElement("p");
      note.className = "sync-note";
      note.textContent = "需要登录 GitHub；处理结果会回复在提交页。";
      const submit = link("提交收录请求", `https://github.com/jiarus/llm-skill-room/issues/new?title=${encodeURIComponent("自动收录技能")}&body=${encodeURIComponent(parsed.url)}`);
      submit.className = "button button-primary";
      linkResult.replaceChildren(message, submit, note);
      return;
    }
    const caption = document.createElement("p");
    caption.textContent = `找到 ${matches.length} 个技能`;
    const list = document.createElement("ul");
    list.className = "sync-matches";
    for (const match of matches) {
      const item = document.createElement("li");
      item.append(link(match.title, new URL(`skills/${match.id}/`, siteUrl)));
      list.append(item);
    }
    linkResult.replaceChildren(caption, list);
    if (matches.length > 6 && parsed.suffix.length === 0) {
      const collectionUrl = new URL(catalogUrl);
      collectionUrl.searchParams.set("repo", parsed.repo);
      const all = link("浏览整个仓库", collectionUrl);
      all.className = "button button-outline sync-collection";
      linkResult.append(all);
    }
  } catch {
    if (request === lookup) linkResult.textContent = "技能目录加载失败，请稍后再试。";
  }
});

let githubSearchRequest = 0;

async function githubJson(url) {
  const response = await fetch(url, {headers: {Accept: "application/vnd.github+json"}});
  if (!response.ok) {
    const error = new Error(`GitHub API returned ${response.status}`);
    error.status = response.status;
    throw error;
  }
  return response.json();
}

function skillFolderUrl(repository, branch, folder) {
  const branchPath = encodeURIComponent(branch).split("%2F").join("/");
  const folderPath = folder ? `/${folder.split("/").map(encodeURIComponent).join("/")}` : "";
  return `https://github.com/${repository}/tree/${branchPath}${folderPath}`;
}

function skillDocumentUrl(repository, branch, skillPath) {
  const branchPath = encodeURIComponent(branch || "main").split("%2F").join("/");
  const filePath = skillPath.split("/").map(encodeURIComponent).join("/");
  return `https://github.com/${repository}/blob/${branchPath}/${filePath}`;
}

function copySkillButton(url) {
  const button = document.createElement("button");
  button.type = "button";
  button.className = "button button-outline";
  button.textContent = "发给 AI";
  button.dataset.copySkillUrl = url;
  button.dataset.copySuccess = "已复制安装说明和技能地址，可粘贴给豆包或任意 AI。";
  return button;
}

function skillFolderName(path, repository) {
  const folder = path === "SKILL.md" ? repository.split("/").at(-1) : path.slice(0, -"/SKILL.md".length).split("/").at(-1);
  return folder.replace(/[-_]+/g, " ").replace(/\b\w/g, (letter) => letter.toUpperCase());
}

function decodeBase64Utf8(value) {
  const binary = atob(value.replace(/\s/g, ""));
  return new TextDecoder().decode(Uint8Array.from(binary, (character) => character.charCodeAt(0)));
}

function skillMetadata(markdown, skillPath, repository) {
  const lines = markdown.split(/\r?\n/);
  const fields = {};
  let bodyStart = 0;
  if (lines[0]?.trim() === "---") {
    const end = lines.findIndex((line, index) => index > 0 && line.trim() === "---");
    if (end > 0) {
      for (const line of lines.slice(1, end)) {
        const field = line.match(/^([a-z][\w-]*):\s*(.*)$/i);
        if (field) fields[field[1].toLowerCase()] = field[2].trim().replace(/^(?:"([\s\S]*)"|'([\s\S]*)')$/, "$1$2");
      }
      bodyStart = end + 1;
    }
  }
  const body = lines.slice(bodyStart);
  const headingIndex = body.findIndex((line) => /^#\s+\S/.test(line));
  const heading = headingIndex >= 0 ? body[headingIndex].replace(/^#\s+/, "").trim() : "";
  let description = fields.description || "";
  if (["|", ">"].includes(description)) description = "";
  if (!description) {
    const start = headingIndex >= 0 ? headingIndex + 1 : 0;
    description = body.slice(start).find((line) => line.trim() && !/^\s*(?:#|[-*+]|\d+[.)]|```|~~~)/.test(line))?.trim() || "";
  }
  description = description
    .replace(/\[([^\]]+)\]\([^)]+\)/g, "$1")
    .replace(/[`*_>#]/g, "")
    .replace(/\s+/g, " ")
    .trim();
  const title = heading || fields.name || skillFolderName(skillPath, repository);
  return {title, description: description.slice(0, 220)};
}

function addSkillIssue(sourceUrl) {
  const issue = new URL("https://github.com/jiarus/llm-skill-room/issues/new");
  issue.searchParams.set("title", "自动收录技能");
  issue.searchParams.set("body", sourceUrl);
  return issue.href;
}

function searchRepositoryCard(repository, skills) {
  const card = document.createElement("article");
  card.className = "github-repo-result";
  const header = document.createElement("header");
  const title = document.createElement("h3");
  const source = link(repository.full_name, `https://github.com/${repository.full_name}`);
  source.target = "_blank";
  source.rel = "noopener noreferrer";
  title.append(source);
  const meta = document.createElement("span");
  meta.className = "github-result-meta";
  meta.textContent = `★ ${Number(repository.stargazers_count || 0).toLocaleString("zh-CN")}`;
  header.append(title, meta);
  const summary = document.createElement("p");
  summary.textContent = repository.description || "已确认仓库包含 SKILL.md 技能文件。";
  const list = document.createElement("ul");
  list.className = "github-skill-list";
  for (const skill of skills) {
    const folder = skill.path === "SKILL.md" ? "" : skill.path.slice(0, -"/SKILL.md".length);
    const sourceUrl = skillFolderUrl(repository.full_name, repository.default_branch, folder);
    const item = document.createElement("li");
    item.className = "github-skill-item";
    const heading = document.createElement("div");
    heading.className = "github-skill-item-head";
    const skillLink = link(skill.title, sourceUrl);
    skillLink.target = "_blank";
    skillLink.rel = "noopener noreferrer";
    const path = document.createElement("span");
    path.textContent = skill.path === "SKILL.md" ? "仓库根目录" : folder;
    heading.append(skillLink, path);
    const description = document.createElement("p");
    description.textContent = skill.description || `技能目录：${folder || "仓库根目录"}`;
    const actions = document.createElement("div");
    actions.className = "github-skill-actions";
    const add = link("添加", addSkillIssue(sourceUrl));
    add.className = "button button-primary";
    add.target = "_blank";
    add.rel = "noopener noreferrer";
    const view = link("查看原文", sourceUrl);
    view.className = "button button-outline";
    view.target = "_blank";
    view.rel = "noopener noreferrer";
    const copy = copySkillButton(skillDocumentUrl(repository.full_name, repository.default_branch, skill.path));
    actions.append(add, view, copy);
    item.append(heading, description, actions);
    list.append(item);
  }
  card.append(header, summary, list);
  return card;
}

document.querySelector("#github-search-form")?.addEventListener("submit", async (event) => {
  event.preventDefault();
  const request = ++githubSearchRequest;
  const keyword = githubSearchInput.value.trim().slice(0, 100);
  githubSearchResults.replaceChildren();
  if (!keyword) {
    githubSearchResults.textContent = "输入一个关键词开始搜索。";
    return;
  }
  const loading = document.createElement("p");
  loading.textContent = "正在搜索 GitHub 并检查技能文件…";
  githubSearchResults.append(loading);

  try {
    const query = `${keyword} in:name,description,readme`;
    const searchUrl = new URL("https://api.github.com/search/repositories");
    searchUrl.searchParams.set("q", query);
    searchUrl.searchParams.set("sort", "stars");
    searchUrl.searchParams.set("order", "desc");
    searchUrl.searchParams.set("per_page", "6");
    const found = await githubJson(searchUrl);
    if (request !== githubSearchRequest) return;

    const repositories = [...new Map(
      found.items.filter((repo) => !repo.archived && !repo.fork)
        .map((repo) => [repo.full_name.toLowerCase(), repo]),
    ).values()].slice(0, 6);
    const verified = [];
    let failed = 0;
    let partial = false;
    let nextIndex = 0;
    const workers = Array.from({length: Math.min(4, repositories.length)}, async () => {
      while (nextIndex < repositories.length) {
        const repo = repositories[nextIndex++];
        const treeUrl = new URL(`https://api.github.com/repos/${repo.full_name}/git/trees/${encodeURIComponent(repo.default_branch)}`);
        treeUrl.searchParams.set("recursive", "1");
        try {
          const tree = await githubJson(treeUrl);
          if (tree.truncated) {
            partial = true;
            continue;
          }
          const files = [...new Map(tree.tree
            .filter((file) => file.type === "blob" && file.path.split("/").at(-1) === "SKILL.md")
            .map((file) => [file.path.toLowerCase(), file]),
          ).values()].slice(0, 3);
          for (const file of files) {
            const skill = {path: file.path, ...skillMetadata("", file.path, repo.full_name)};
            try {
              const blob = await githubJson(file.url);
              if (blob.encoding === "base64" && blob.content) {
                Object.assign(skill, skillMetadata(decodeBase64Utf8(blob.content), file.path, repo.full_name));
              }
            } catch {
              // The verified path remains useful if GitHub can't return its description.
            }
            verified.push({repo, ...skill});
          }
        } catch (error) {
          failed++;
        }
      }
    });
    await Promise.all(workers);
    if (request !== githubSearchRequest) return;

    githubSearchResults.replaceChildren();
    if (!verified.length) {
      const message = document.createElement("p");
      message.textContent = failed === repositories.length && failed > 0
        ? "GitHub 暂时无法完成验证，请稍后再试。"
        : partial
          ? "暂时没有确认到技能。部分大型仓库无法完整检查，换个关键词或粘贴技能目录链接试试。"
          : "这次没有找到含 SKILL.md 的技能，换个关键词试试。";
      githubSearchResults.append(message);
      const limitNote = document.createElement("p");
      limitNote.className = "github-result-note";
      limitNote.textContent = "搜索来自 GitHub 实时接口；网络或请求频率可能影响结果。";
      githubSearchResults.append(limitNote);
      return;
    }

    const grouped = new Map();
    for (const skill of verified) {
      const key = skill.repo.full_name.toLowerCase();
      if (!grouped.has(key)) grouped.set(key, {repo: skill.repo, skills: []});
      const group = grouped.get(key);
      if (!group.skills.some((item) => item.path.toLowerCase() === skill.path.toLowerCase())) group.skills.push(skill);
    }
    const caption = document.createElement("p");
    const skillCount = [...grouped.values()].reduce((total, group) => total + group.skills.length, 0);
    caption.textContent = `找到 ${grouped.size} 个技能仓库，包含 ${skillCount} 个技能`;
    const cards = document.createElement("div");
    cards.className = "github-skill-results";
    for (const group of grouped.values()) cards.append(searchRepositoryCard(group.repo, group.skills));
    const note = document.createElement("p");
    note.className = "github-result-note";
    note.textContent = partial
      ? "添加时会打开 GitHub 收录请求；登录并提交后，网站自动检查并同步。部分大型仓库可能无法完整检查。"
      : "添加时会打开 GitHub 收录请求；登录并提交后，网站自动检查并同步。";
    githubSearchResults.append(caption, cards, note);
  } catch (error) {
    if (request !== githubSearchRequest) return;
    githubSearchResults.replaceChildren();
    const message = document.createElement("p");
    message.textContent = error.status === 403
      ? "GitHub 搜索暂时达到请求上限，请稍后再试。"
      : "暂时连不上 GitHub，请检查网络后重试。";
    githubSearchResults.append(message);
  }
});

for (const button of document.querySelectorAll("[data-copy]")) {
  button.addEventListener("click", async () => {
    const source = document.getElementById(button.dataset.copy);
    const status = document.querySelector("#copy-status");
    try {
      await navigator.clipboard.writeText(source.textContent);
      button.textContent = "已复制";
      status.textContent = "已复制示例指令。";
    } catch {
      const range = document.createRange();
      range.selectNodeContents(source);
      window.getSelection().removeAllRanges();
      window.getSelection().addRange(range);
      status.textContent = "已选中示例指令，可以手动复制。";
    }
  });
}

let copyToastTimer;
function showCopyToast(message) {
  const toast = document.querySelector("#copy-toast");
  if (!toast) return;
  toast.textContent = message;
  toast.hidden = false;
  clearTimeout(copyToastTimer);
  copyToastTimer = setTimeout(() => { toast.hidden = true; }, 3600);
}

function skillInstallPrompt(button) {
  const page = button.dataset.copySkillUrl || "";
  const archive = button.dataset.packageUrl || "";
  const sourceArchive = button.dataset.sourceArchiveUrl || "";
  const folder = button.dataset.skillFolderUrl || "";
  const path = button.dataset.skillPath || "";
  const locations = [
    `技能页面或来源：${page}`,
    archive && `本站技能包：${archive}`,
    sourceArchive && `作者仓库完整 ZIP：${sourceArchive}`,
    path && `ZIP 内的技能目录：${path}`,
    folder && `作者的技能目录：${folder}`,
  ].filter(Boolean).join("\n");
  const sourceNote = archive
    ? "可用本站技能包；若引用了包外文件，再从作者仓库完整 ZIP 补齐。"
    : "从作者仓库完整 ZIP 提取指定技能目录及其依赖。";
  return `请安装并使用完整技能，保留 SKILL.md、脚本、参考资料、模板和素材的相对路径，不要只读取 SKILL.md。${sourceNote}若当前平台无法安装，请告诉我如何上传完整 ZIP。\n${locations}`;
}

document.addEventListener("click", async (event) => {
  const button = event.target instanceof Element
    ? event.target.closest("[data-copy-text], [data-copy-skill-url]")
    : null;
  if (!button) return;
  const status = button.closest("dialog")?.querySelector("[data-copy-status]")
    || document.querySelector("#copy-status");
  const original = button.textContent;
  const copyText = button.dataset.copyText || skillInstallPrompt(button);
  let copied = false;
  try {
    await navigator.clipboard.writeText(copyText);
    copied = true;
  } catch {
    try {
      const field = document.createElement("textarea");
      field.value = copyText;
      field.setAttribute("readonly", "");
      field.style.position = "fixed";
      field.style.opacity = "0";
      document.body.append(field);
      field.select();
      copied = document.execCommand("copy");
      field.remove();
    } catch {
      copied = false;
    }
  }
  if (copied) {
    button.textContent = "已复制";
    const message = button.dataset.copySuccess || "指令已复制，粘贴给豆包或任意 AI 即可。";
    if (status) status.textContent = message;
    showCopyToast(message);
  } else {
    button.textContent = original;
    const message = "复制失败，请检查浏览器剪贴板权限后重试。";
    if (status) status.textContent = message;
    showCopyToast(message);
  }
  window.setTimeout(() => { button.textContent = original; }, 1600);
});

const promptForm = document.querySelector("#skill-prompt-form");
const promptInput = document.querySelector("#skill-prompt-input");
const promptResult = document.querySelector("#skill-prompt-result");
const promptPreview = document.querySelector("[data-prompt-preview]");
const promptCopyButton = document.querySelector("[data-prompt-copy]");
const promptStatus = document.querySelector("#skill-prompt-status");
promptForm?.addEventListener("submit", (event) => {
  event.preventDefault();
  const value = promptInput?.value.trim() || "";
  let parsed;
  try {
    parsed = new URL(value);
  } catch {
    if (promptStatus) promptStatus.textContent = "请粘贴有效的技能网址。";
    return;
  }
  if (parsed.protocol !== "https:") {
    if (promptStatus) promptStatus.textContent = "请使用以 https:// 开头的技能网址。";
    return;
  }
  const message = skillInstallPrompt(value);
  if (promptPreview) promptPreview.textContent = message;
  if (promptCopyButton) {
    promptCopyButton.dataset.copyText = message;
    promptCopyButton.dataset.copySuccess = "指令已复制，粘贴给豆包或任意 AI 即可。";
  }
  if (promptResult) promptResult.hidden = false;
  if (promptStatus) promptStatus.textContent = "已生成消息，复制后发给豆包或任意 AI。";
});

const weeklyTabs = [...document.querySelectorAll("[data-weekly-tab]")];
const weeklyPanels = [...document.querySelectorAll("[data-weekly-panel]")];
function activateWeeklyTab(name, focus = false) {
  for (const tab of weeklyTabs) {
    const active = tab.dataset.weeklyTab === name;
    tab.setAttribute("aria-selected", String(active));
    tab.tabIndex = active ? 0 : -1;
    if (active && focus) tab.focus();
  }
  for (const panel of weeklyPanels) panel.hidden = panel.dataset.weeklyPanel !== name;
}
weeklyTabs.forEach((tab, index) => {
  tab.addEventListener("click", () => activateWeeklyTab(tab.dataset.weeklyTab));
  tab.addEventListener("keydown", (event) => {
    if (!["ArrowRight", "ArrowLeft", "Home", "End"].includes(event.key)) return;
    event.preventDefault();
    const next = event.key === "Home" ? 0
      : event.key === "End" ? weeklyTabs.length - 1
      : (index + (event.key === "ArrowRight" ? 1 : -1) + weeklyTabs.length) % weeklyTabs.length;
    activateWeeklyTab(weeklyTabs[next].dataset.weeklyTab, true);
  });
});

const randomData = document.querySelector("#random-skill-data");
const randomResults = document.querySelector("#random-results");
const randomList = randomResults?.querySelector("[data-random-list]");
let randomSkills = [];
try {
  randomSkills = JSON.parse(randomData?.textContent || "[]");
} catch {
  randomSkills = [];
}
function drawRandomSkills() {
  if (!randomList || randomSkills.length === 0) return;
  const shuffled = [...randomSkills];
  for (let index = shuffled.length - 1; index > 0; index--) {
    const other = Math.floor(Math.random() * (index + 1));
    [shuffled[index], shuffled[other]] = [shuffled[other], shuffled[index]];
  }
  randomList.replaceChildren(...shuffled.slice(0, 3).map((skill) => {
    const item = document.createElement("li");
    const link = document.createElement("a");
    link.href = `../skills/${encodeURIComponent(skill.id)}/`;
    const heading = document.createElement("strong");
    heading.textContent = skill.title;
    const category = document.createElement("span");
    category.textContent = skill.category;
    const summary = document.createElement("p");
    summary.textContent = skill.summary;
    link.append(heading, category, summary);
    item.append(link);
    return item;
  }));
  randomResults.hidden = false;
  const reducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  randomResults.scrollIntoView({behavior: reducedMotion ? "auto" : "smooth", block: "nearest"});
}
document.querySelectorAll("[data-random-pick], [data-random-again]")
  .forEach((button) => button.addEventListener("click", drawRandomSkills));

const starHistoryCharts = [...document.querySelectorAll("[data-star-history]")];
const svgNamespace = "http://www.w3.org/2000/svg";
const starHistoryCacheMaxAge = 12 * 60 * 60 * 1000;

function svgElement(name, attributes) {
  const element = document.createElementNS(svgNamespace, name);
  for (const [key, value] of Object.entries(attributes)) element.setAttribute(key, value);
  return element;
}

function smoothPath(points) {
  if (!points.length) return "";
  let path = `M${points[0].x.toFixed(1)},${points[0].y.toFixed(1)}`;
  for (let index = 1; index < points.length; index++) {
    const previous = points[index - 1];
    const current = points[index];
    const middleX = (previous.x + current.x) / 2;
    const middleY = (previous.y + current.y) / 2;
    path += ` Q${previous.x.toFixed(1)},${previous.y.toFixed(1)} ${middleX.toFixed(1)},${middleY.toFixed(1)}`;
  }
  const last = points.at(-1);
  return `${path} L${last.x.toFixed(1)},${last.y.toFixed(1)}`;
}

function drawStarHistory(container, history) {
  const svg = container.querySelector("svg");
  const weeks = history.filter((week) => week && Array.isArray(week.days) && week.days.length === 7).reverse();
  if (!svg || !weeks.length) throw new Error("No star history points");

  const daily = [];
  for (const week of weeks) {
    const weekStart = Number(week.week) * 1000;
    for (let index = 0; index < 7; index++) {
      const date = new Date(weekStart + index * 86400000);
      const count = Math.max(0, Number(week.days[index]) || 0);
      daily.push({date, count});
    }
  }
  const tomorrow = new Date();
  tomorrow.setHours(24, 0, 0, 0);
  const series = daily.filter((point) => point.date < tomorrow);
  if (series.length < 2) throw new Error("Not enough dated star points");

  const detailed = container.dataset.chartMode === "detail";
  const size = detailed
    ? {width: 760, height: 300, left: 78, right: 742, top: 22, bottom: 238, ticks: 4}
    : {width: 360, height: 150, left: 54, right: 350, top: 14, bottom: 112, ticks: 3};
  const cumulative = [];
  let running = 0;
  for (const point of series) {
    running += point.count;
    cumulative.push(running);
  }
  const maximum = cumulative.at(-1);
  const firstTime = series[0].date.getTime();
  const lastTime = series.at(-1).date.getTime();
  const timeRange = Math.max(1, lastTime - firstTime);
  const points = cumulative.map((count, index) => ({
    x: size.left + (size.right - size.left) * (series[index].date.getTime() - firstTime) / timeRange,
    y: maximum > 0 ? size.bottom - (size.bottom - size.top) * count / maximum : (size.top + size.bottom) / 2,
  }));
  const path = smoothPath(points);
  const endpoint = points.at(-1);
  const axes = svgElement("g", {class: "pick-chart-axes"});
  for (let index = 0; index < size.ticks; index++) {
    const fraction = index / (size.ticks - 1);
    const y = size.bottom - (size.bottom - size.top) * fraction;
    const value = maximum * fraction;
    axes.append(svgElement("line", {
      class: "pick-chart-grid", x1: size.left, x2: size.right, y1: y, y2: y,
    }));
    const label = svgElement("text", {
      class: "pick-chart-y-label", x: size.left - 9, y: y + (detailed ? 4 : 3), "text-anchor": "end",
    });
    label.textContent = Math.round(value).toLocaleString("en-US");
    axes.append(label);
  }
  const xIndices = [...new Set([0, Math.floor((series.length - 1) / 2), series.length - 1])];
  for (let index = 0; index < xIndices.length; index++) {
    const pointIndex = xIndices[index];
    const date = series[pointIndex].date;
    const label = svgElement("text", {
      class: "pick-chart-x-label",
      x: points[pointIndex].x,
      y: size.height - 5,
      "text-anchor": index === 0 ? "start" : index === xIndices.length - 1 ? "end" : "middle",
    });
    label.textContent = `${date.getFullYear()}.${String(date.getMonth() + 1).padStart(2, "0")}`;
    axes.append(label);
  }
  const area = svgElement("path", {
    class: "pick-chart-area",
    d: `${path} L${size.right} ${size.bottom + 1} L${size.left} ${size.bottom + 1} Z`,
    fill: `url(#${svg.querySelector("linearGradient")?.id || "star-area"})`,
  });
  const line = svgElement("path", {class: "pick-chart-line", d: path});
  const halo = svgElement("circle", {
    class: "pick-chart-dot-halo", cx: endpoint.x, cy: endpoint.y, r: detailed ? 7 : 5.5,
  });
  const dot = svgElement("circle", {
    class: "pick-chart-dot", cx: endpoint.x, cy: endpoint.y, r: detailed ? 4 : 3,
  });
  svg.querySelector(".pick-chart-track")?.remove();
  svg.append(area, axes, line, halo, dot);
  svg.setAttribute("aria-label", `${container.dataset.starHistory} 近 30 周累计新增 ${maximum.toLocaleString("en-US")} Star`);
  const growth = container.querySelector("[data-period-growth]");
  if (growth) growth.textContent = `近 30 周累计新增 +${maximum.toLocaleString("en-US")} Star`;
}

async function loadStarHistory(container) {
  const repo = container.dataset.starHistory || "";
  if (!/^[\w.-]+\/[\w.-]+$/.test(repo)) return;
  try {
    let cached;
    try {
      cached = JSON.parse(localStorage.getItem(`star-history:${repo}`) || "null");
      if (!cached || Date.now() - cached.savedAt >= starHistoryCacheMaxAge) cached = null;
    } catch {
      cached = null;
    }
    let data = cached?.data;
    let currentStars = (cached?.count ?? Number(container.dataset.starCount)) || null;
    const requests = [];
    if (!Array.isArray(data)) {
      requests.push(fetch(`https://api.github.com/repos/${repo}/stargazers/history?per_page=30`)
        .then((response) => {
          if (!response.ok) throw new Error(`GitHub history API returned ${response.status}`);
          return response.json();
        }).then((value) => { data = value; }));
    }
    if (container.dataset.chartMode === "detail" && !(cached?.count > 0)) {
      requests.push(fetch(`https://api.github.com/repos/${repo}/stargazers/count`)
        .then((response) => {
          if (!response.ok) throw new Error(`GitHub count API returned ${response.status}`);
          return response.json();
        }).then((value) => { currentStars = Number(value.count) || currentStars; }));
    }
    if (requests.length) await Promise.allSettled(requests);
    if (!Array.isArray(data)) throw new Error("Invalid star history response");
    if (currentStars > 0) {
      const current = container.querySelector("[data-current-stars]");
      if (current) current.textContent = currentStars.toLocaleString("en-US");
    }
    if (requests.length) {
      try {
        localStorage.setItem(`star-history:${repo}`, JSON.stringify({savedAt: Date.now(), data, count: currentStars}));
      } catch {
        // The chart remains usable when local storage is full or disabled.
      }
    }
    drawStarHistory(container, data);
  } catch {
    const svg = container.querySelector("svg");
    if (svg) svg.setAttribute("aria-label", `${repo} 的 GitHub 星标曲线暂时无法加载`);
  }
}

if (starHistoryCharts.length) {
  if ("IntersectionObserver" in window) {
    const observer = new IntersectionObserver((entries) => {
      for (const entry of entries) {
        if (!entry.isIntersecting) continue;
        observer.unobserve(entry.target);
        loadStarHistory(entry.target);
      }
    }, {rootMargin: "140px 0px"});
    starHistoryCharts.forEach((chart) => observer.observe(chart));
  } else {
    starHistoryCharts.forEach(loadStarHistory);
  }
}

