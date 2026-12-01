const tryControls = document.querySelector(".try-controls");
const tryTabs = [...tryControls.querySelectorAll('[role="tab"]')];

function selectTask(selected) {
  for (const tab of tryTabs) {
    const active = tab === selected;
    tab.setAttribute("aria-selected", String(active));
    tab.tabIndex = active ? 0 : -1;
    document.getElementById(tab.getAttribute("aria-controls")).hidden = !active;
  }
}

for (const [index, tab] of tryTabs.entries()) {
  tab.addEventListener("click", () => selectTask(tab));
  tab.addEventListener("keydown", (event) => {
    const targetIndex = {
      ArrowLeft: (index + tryTabs.length - 1) % tryTabs.length,
      ArrowRight: (index + 1) % tryTabs.length,
      Home: 0,
      End: tryTabs.length - 1,
    }[event.key];
    if (typeof targetIndex !== "number") return;
    event.preventDefault();
    selectTask(tryTabs[targetIndex]);
    tryTabs[targetIndex].focus();
  });
}

for (const form of tryControls.querySelectorAll(".try-form")) {
  const material = form.querySelector("textarea[required]");
  const option = form.querySelector("select");
  const note = form.querySelector(".try-status");
  const fallback = form.querySelector(".try-fallback");
  const manualPrompt = fallback.querySelector("textarea");
  const preview = form.querySelector(".try-preview");
  const previewText = preview.querySelector("p");
  let revision = 0;

  function composePrompt() {
    return `${option.value}\n\n【我的素材】\n${material.value.trim()}`;
  }

  function refreshPrompt() {
    revision++;
    material.setCustomValidity("");
    fallback.hidden = true;
    note.textContent = "";
    preview.hidden = !material.value.trim();
    previewText.textContent = preview.hidden ? "" : composePrompt();
  }

  form.addEventListener("input", refreshPrompt);
  form.querySelector("[data-use-sample]").addEventListener("click", () => {
    material.value = form.querySelector(".try-sample").content.textContent.trim();
    refreshPrompt();
    material.focus();
  });
  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    const text = material.value.trim();
    if (!text) {
      material.setCustomValidity("请先填写素材，或点击「填入示例」。");
      material.reportValidity();
      return;
    }

    const request = ++revision;
    const prompt = composePrompt();
    try {
      await navigator.clipboard.writeText(prompt);
      if (request !== revision) return;
      fallback.hidden = true;
      note.textContent = "已复制。打开豆包，粘贴并发送。";
    } catch {
      if (request !== revision) return;
      fallback.hidden = false;
      manualPrompt.value = prompt;
      manualPrompt.focus();
      manualPrompt.select();
      note.textContent = "自动复制未成功，请手动复制下方指令。";
    }
  });
  refreshPrompt();
}

const requestedTask = new URLSearchParams(location.search).get("task");
selectTask(tryTabs.find((tab) => tab.id === `tab-${requestedTask}`) ?? tryTabs[0]);
tryControls.hidden = false;
