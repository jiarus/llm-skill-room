const scriptDirectory = new URL(".", document.currentScript.src);
const siteUrl = new URL("../", scriptDirectory);
const catalogUrl = new URL("catalog/", siteUrl);
const currentUrl = new URL(location.href);

if (document.body.dataset.page === "home" && (currentUrl.hash === "#catalog" || currentUrl.searchParams.has("repo"))) {
  const destination = new URL(catalogUrl);
  destination.search = currentUrl.search;
  location.replace(destination);
}
const skillCards = [...document.querySelectorAll("[data-category]")];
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
  history.replaceState(null, "", url);
}

function focusResults() {
  document.querySelector("#result-count").focus();
}

if (input) {
  input.value = currentUrl.searchParams.get("q") || "";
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

document.querySelectorAll("[data-open-links]").forEach((button) => button.addEventListener("click", () => {
  dialog.showModal();
  linkInput.focus();
}));
document.querySelector("[data-close-links]")?.addEventListener("click", () => dialog.close());
if (dialog && currentUrl.searchParams.get("import") === "1") {
  dialog.showModal();
  linkInput.focus();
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

for (const button of document.querySelectorAll("[data-copy-text]")) {
  button.addEventListener("click", async () => {
    const status = document.querySelector("#copy-status");
    const original = button.textContent;
    const openDoubao = button.hasAttribute("data-open-doubao");
    if (openDoubao) window.open("https://www.doubao.com/work", "_blank", "noopener,noreferrer");
    let copied = false;
    try {
      await navigator.clipboard.writeText(button.dataset.copyText);
      copied = true;
    } catch {
      try {
        const field = document.createElement("textarea");
        field.value = button.dataset.copyText;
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
      if (status) status.textContent = openDoubao
        ? "本站技能地址已复制。请在豆包输入框粘贴并发送，再按提示添加。"
        : "已复制技能链接，可以发给豆包。";
    } else {
      button.textContent = openDoubao ? "请手动复制" : original;
      if (status) status.textContent = "链接复制失败，请点击旁边的复制链接按钮后再粘贴。";
    }
    window.setTimeout(() => { button.textContent = original; }, 1600);
  });
}

const starHistoryCharts = [...document.querySelectorAll("[data-star-history]")];
const svgNamespace = "http://www.w3.org/2000/svg";
const starHistoryCacheMaxAge = 12 * 60 * 60 * 1000;

function cachedStarHistory(repo) {
  try {
    const cached = JSON.parse(localStorage.getItem(`star-history:${repo}`) || "null");
    if (cached && Date.now() - cached.savedAt < starHistoryCacheMaxAge && Array.isArray(cached.data)) {
      return cached.data;
    }
  } catch {
    // Storage may be disabled; the live endpoint still works without it.
  }
  return null;
}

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
    for (const count of week.days) daily.push(Math.max(0, Number(count) || 0));
  }
  const cumulative = [0];
  for (const count of daily) cumulative.push(cumulative.at(-1) + count);
  const maximum = cumulative.at(-1);
  if (cumulative.length < 2) return;

  const left = 9;
  const right = 351;
  const top = 13;
  const bottom = 78;
  const lastIndex = cumulative.length - 1;
  const points = cumulative.map((count, index) => ({
    x: left + (right - left) * index / lastIndex,
    y: maximum > 0 ? bottom - (bottom - top) * count / maximum : 53,
  }));
  const path = smoothPath(points);
  const endpoint = points.at(-1);
  const area = svgElement("path", {
    class: "pick-chart-area",
    d: `${path} L${right} ${bottom + 5} L${left} ${bottom + 5} Z`,
    fill: `url(#${svg.querySelector("linearGradient")?.id || "star-area"})`,
  });
  const line = svgElement("path", {class: "pick-chart-line", d: path});
  const halo = svgElement("circle", {
    class: "pick-chart-dot-halo", cx: endpoint.x, cy: endpoint.y, r: 6,
  });
  const dot = svgElement("circle", {
    class: "pick-chart-dot", cx: endpoint.x, cy: endpoint.y, r: 3.2,
  });
  svg.querySelector(".pick-chart-track")?.remove();
  svg.append(area, line, halo, dot);
  svg.setAttribute("aria-label", `${container.dataset.starHistory} 近 30 周 GitHub 星标变化`);
}

async function loadStarHistory(container) {
  const repo = container.dataset.starHistory || "";
  if (!/^[\w.-]+\/[\w.-]+$/.test(repo)) return;
  try {
    let data = cachedStarHistory(repo);
    if (!data) {
      const response = await fetch(`https://api.github.com/repos/${repo}/stargazers/history?per_page=30`);
      if (!response.ok) throw new Error(`GitHub API returned ${response.status}`);
      data = await response.json();
      if (!Array.isArray(data)) throw new Error("Invalid star history response");
      try {
        localStorage.setItem(`star-history:${repo}`, JSON.stringify({savedAt: Date.now(), data}));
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
