const scriptDirectory = new URL(".", document.currentScript.src);
const catalogUrl = new URL("../", scriptDirectory);
const skillCards = [...document.querySelectorAll("[data-category]")];
const input = document.querySelector("#search-input");
const categoryButtons = [...document.querySelectorAll("[data-filter]")];

function normalize(value) {
  return value.normalize("NFKC").toLocaleLowerCase("zh-CN").trim();
}

function applyFilters(category) {
  const terms = normalize(input.value).split(/\s+/).filter(Boolean);
  let count = 0;
  for (const card of skillCards) {
    const matches = (!category || card.dataset.category === category)
      && terms.every((term) => normalize(card.dataset.search).includes(term));
    card.hidden = !matches;
    if (matches) count++;
  }
  for (const button of categoryButtons) {
    button.setAttribute("aria-pressed", String(button.dataset.filter === category));
  }
  document.querySelector("#result-count").textContent = `共 ${count} 个技能`;
  document.querySelector("#search-empty").hidden = count > 0;
}

function focusResults() {
  document.querySelector("#catalog-heading").focus();
}

if (input) {
  const activeCategory = () => document.querySelector('[data-filter][aria-pressed="true"]').dataset.filter;
  input.addEventListener("input", () => applyFilters(activeCategory()));
  document.querySelector("#skill-search").addEventListener("submit", (event) => {
    event.preventDefault();
    applyFilters(activeCategory());
    focusResults();
  });
  for (const button of categoryButtons) {
    button.addEventListener("click", () => applyFilters(button.dataset.filter));
  }
  for (const button of document.querySelectorAll("[data-query]")) {
    button.addEventListener("click", () => {
      input.value = button.dataset.query;
      applyFilters("");
      focusResults();
    });
  }
  document.querySelector("[data-reset]").addEventListener("click", () => {
    input.value = "";
    applyFilters("");
    focusResults();
  });
}

const dialog = document.querySelector("#link-dialog");
const linkInput = document.querySelector("#github-link");
const linkResult = document.querySelector("#link-result");

document.querySelector("[data-open-links]").addEventListener("click", () => {
  dialog.showModal();
  linkInput.focus();
});
document.querySelector("[data-close-links]").addEventListener("click", () => dialog.close());

function parseGitHubLink(value) {
  const url = new URL(value.includes("://") ? value : `https://${value}`);
  const parts = url.pathname.split("/").filter(Boolean).map(decodeURIComponent);
  if (url.protocol !== "https:" || url.hostname !== "github.com" || url.port
      || url.username || url.password || parts.length < 2
      || !/^[\w.-]+$/.test(parts[0]) || !/^[\w.-]+$/.test(parts[1])) {
    throw new Error("Invalid GitHub URL");
  }
  const repo = `${parts[0]}/${parts[1].replace(/\.git$/i, "")}`.toLowerCase();
  const path = parts.slice(4).join("/").toLowerCase();
  if (parts.length > 2 && (!["tree", "blob"].includes(parts[2]) || !path)) {
    throw new Error("Only repository and skill URLs are supported");
  }
  return { repo, path, url: url.href };
}

async function listedSkills() {
  if (input) return [...document.querySelectorAll("[data-repo]")];
  const response = await fetch(catalogUrl);
  if (!response.ok) throw new Error("Could not load catalog");
  const page = new DOMParser().parseFromString(await response.text(), "text/html");
  return [...page.querySelectorAll("[data-repo]")];
}

function link(text, href) {
  const anchor = document.createElement("a");
  anchor.textContent = text;
  anchor.href = href;
  return anchor;
}

let lookup = 0;
document.querySelector("#link-form").addEventListener("submit", async (event) => {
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
    const matches = (await listedSkills()).filter((item) => {
      const path = item.dataset.sourcePath.toLowerCase();
      return item.dataset.repo.toLowerCase() === parsed.repo
        && (!parsed.path || parsed.path === path || parsed.path.startsWith(`${path}/`));
    });
    if (request !== lookup) return;
    if (!matches.length) {
      const message = document.createElement("p");
      message.textContent = "本站还没有收录这个技能，暂时没有可下载的镜像包。";
      linkResult.replaceChildren(
        message,
        link("在 GitHub 查看原链接", parsed.url),
        document.createTextNode(" · "),
        link("建议收录", `https://github.com/jiarus/llm-skill-room/issues/new?title=${encodeURIComponent("技能收录建议")}&body=${encodeURIComponent(parsed.url)}`),
      );
      return;
    }
    const list = document.createElement("ul");
    for (const match of matches) {
      const item = document.createElement("li");
      item.append(link(match.textContent, new URL(match.getAttribute("href"), catalogUrl)));
      list.append(item);
    }
    linkResult.replaceChildren(list);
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
