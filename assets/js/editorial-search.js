(() => {
  "use strict";
  const field = document.querySelector("#publication-search");
  const wrapper = document.querySelector(".editorial-search");
  const empty = document.querySelector(".editorial-no-results");
  const entries = [...document.querySelectorAll(".editorial-list .editorial-entry")];
  if (!field || !wrapper || !empty || !entries.length) return;
  const fold = (value) => value.normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLocaleLowerCase();
  const haystacks = entries.map((entry) => fold([
    entry.querySelector("h2")?.textContent || "",
    entry.querySelector(".editorial-meta span")?.textContent || "",
    entry.querySelector("h2 + p")?.textContent || ""
  ].join(" ")));
  wrapper.hidden = false;
  field.addEventListener("input", () => {
    const query = fold(field.value.trim());
    let visible = 0;
    entries.forEach((entry, index) => {
      entry.hidden = Boolean(query) && !haystacks[index].includes(query);
      if (!entry.hidden) visible += 1;
    });
    empty.hidden = visible !== 0;
  });
})();
