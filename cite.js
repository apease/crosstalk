const citation = document.querySelector("#citation");
const formats = citation.querySelector(".formats");
const copy = citation.querySelector(".exports button");
const statusLine = citation.querySelector("[role=status]");
const versions = [...citation.querySelectorAll("[data-style]")];
let current;

function select(index) {
  current = versions[index].querySelector("span");
  versions.forEach((version, i) => {
    version.hidden = i !== index;
    formats.children[i].setAttribute("aria-pressed", String(i === index));
  });
  statusLine.textContent = "";
}

formats.setAttribute("role", "group");
formats.setAttribute("aria-label", "Citation style");
versions.forEach((version, index) => {
  const button = document.createElement("button");
  button.textContent = version.dataset.style;
  button.addEventListener("click", () => select(index));
  formats.append(button);
  version.querySelector("strong").hidden = true;
});
select(0);
formats.hidden = copy.hidden = false;

copy.addEventListener("click", async () => {
  try {
    await navigator.clipboard.writeText(current.textContent);
    statusLine.textContent = "Citation copied.";
  } catch {
    const selection = window.getSelection();
    selection.selectAllChildren(current);
    statusLine.textContent = "Citation selected. Use your device’s Copy command.";
  }
});
