(() => {
  "use strict";
  for (const thumbnail of document.querySelectorAll(".authorial-thumbnail")) {
    const image = new Image();
    image.alt = "";
    image.decoding = "async";
    image.loading = thumbnail.hasAttribute("data-lazy") ? "lazy" : "eager";
    image.addEventListener("error", () => image.remove(), { once: true });
    image.src = thumbnail.dataset.cover;
    thumbnail.append(image);
  }

  const search = document.querySelector("#article-search");
  const topic = document.querySelector("#article-tag");
  const controls = document.querySelector(".authorial-controls");
  const empty = document.querySelector(".authorial-no-results");
  const cards = [...document.querySelectorAll(".authorial-list .authorial-card")];
  const fold = (value) => value.normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLocaleLowerCase();
  if (search && topic && controls && empty && cards.length) {
    const haystacks = cards.map((card) => fold(card.textContent || ""));
    const filter = () => {
      const query = fold(search.value.trim());
      const tag = topic.value;
      let visible = 0;
      cards.forEach((card, index) => {
        const tags = (card.dataset.tags || "").split(" ");
        card.hidden = Boolean(query && !haystacks[index].includes(query)) || Boolean(tag && !tags.includes(tag));
        if (!card.hidden) visible += 1;
      });
      empty.hidden = visible !== 0;
    };
    controls.hidden = false;
    search.addEventListener("input", filter);
    topic.addEventListener("change", filter);
  }

  for (const button of document.querySelectorAll("[data-copy-code]")) {
    const block = button.closest(".authorial-code");
    const status = block.querySelector("[role='status']");
    const code = block.querySelector("pre > code");
    button.hidden = false;
    button.addEventListener("click", async () => {
      status.textContent = "";
      try {
        await navigator.clipboard.writeText(code.textContent);
        status.textContent = status.dataset.copied;
      } catch {
        code.parentElement.focus({ preventScroll: true });
        const selection = window.getSelection();
        const range = document.createRange();
        range.selectNodeContents(code);
        selection.removeAllRanges();
        selection.addRange(range);
        status.textContent = status.dataset.copyHelp;
      }
    });
  }

  const share = document.querySelector("[data-share]");
  const copy = document.querySelector("[data-copy]");
  const url = document.querySelector("#share-url");
  const status = document.querySelector("[data-share-status]");
  if (!copy || !url || !status) return;
  copy.hidden = false;
  if (share && typeof navigator.share === "function") {
    share.hidden = false;
    share.addEventListener("click", async () => {
      try { await navigator.share({ title: document.title, url: url.value }); }
      catch { /* A dismissed native share dialog needs no error message. */ }
    });
  }
  copy.addEventListener("click", async () => {
    try {
      if (!navigator.clipboard?.writeText) throw new Error("Clipboard unavailable");
      await navigator.clipboard.writeText(url.value);
      status.textContent = status.dataset.copied;
    } catch {
      url.focus();
      url.select();
      status.textContent = status.dataset.copyHelp;
    }
  });
})();
