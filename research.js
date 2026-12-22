const filters = document.querySelector("#filters");
const count = document.querySelector("#count");
const more = document.querySelector("#more");
const params = new URLSearchParams(location.search);
const batch = 20;
let limit = batch;

function normalize(value) {
  return value.normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase()
    .replace(/[^\p{L}\p{N}]+/gu, " ").trim();
}

const entries = [...document.querySelectorAll("#results li")].map(row => {
  const { year, topics = "", terms = "" } = row.dataset;
  const kind = row.hasAttribute("data-issue") ? "issue" : "article";
  const text = [...row.querySelectorAll("a, span, small")].map(el => el.textContent).join(" ");
  return { row, year, kind, subjects: topics.split(" "), text: normalize(text + " " + terms + " " + topics) };
});

for (const [name, value] of params) {
  const field = filters.elements.namedItem(name);
  if (field && (field.type === "search" || [...(field.options || [])].some(o => o.value === value))) {
    field.value = value;
  }
}

function search(expand = false) {
  const data = new FormData(filters);
  const words = normalize(data.get("q")).split(" ").filter(Boolean);
  const topic = data.get("topic");
  const year = data.get("year");
  const kind = data.get("kind");
  limit = expand ? limit + batch : batch;
  let hits = 0;
  let firstNew;
  for (const entry of entries) {
    const match = (!topic || entry.subjects.includes(topic)) && (!year || entry.year === year) &&
      (!kind || entry.kind === kind) && words.every(word =>
        word.length < 3 ? entry.text.split(" ").includes(word) : entry.text.includes(word));
    if (match) hits++;
    const hidden = !match || hits > limit;
    if (entry.row.hidden !== hidden) entry.row.hidden = hidden;
    if (!hidden && expand && hits === limit - batch + 1) firstNew = entry.row;
  }
  count.textContent = hits ? "Showing " + Math.min(limit, hits) + " of " + hits + (hits === 1 ? " result" : " results")
    : "No matches. Try fewer words or clear a filter.";
  more.hidden = hits <= limit;
  if (firstNew) firstNew.querySelector("a").focus();
  const next = new URL(location.href);
  next.search = new URLSearchParams([...data].filter(([, value]) => value));
  if (location.protocol !== "file:" && next.href !== location.href) history.replaceState(null, "", next);
}

filters.hidden = false;
filters.addEventListener("input", () => search());
filters.addEventListener("submit", event => {
  event.preventDefault();
  search();
  count.focus();
});
filters.addEventListener("reset", () => requestAnimationFrame(() => {
  search();
  filters.elements.q.focus();
}));
more.addEventListener("click", () => search(true));
search();
