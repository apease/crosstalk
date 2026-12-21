const search = document.querySelector(".search");
const input = search.querySelector("input");
const statusLine = search.querySelector("[role=status]");
const years = [...document.querySelectorAll("details")].map(group => ({
  group,
  initiallyOpen: group.open,
  rows: [...group.querySelectorAll("li")].map(row => ({
    row,
    text: [...row.querySelector("a").children].map(el => el.textContent).join(" ").toLowerCase()
  }))
}));

function filterIssues() {
  const query = input.value.trim().toLowerCase();
  let count = 0;
  for (const { group, rows, initiallyOpen } of years) {
    let matches = 0;
    for (const { row, text } of rows) {
      row.hidden = !text.includes(query);
      if (!row.hidden) matches++;
    }
    group.hidden = !matches;
    group.open = query ? matches > 0 : initiallyOpen;
    count += matches;
  }
  statusLine.textContent = count ? count + (count === 1 ? " issue" : " issues") : "No matches. Try another year or theme.";
}

search.hidden = false;
input.addEventListener("input", filterIssues);
filterIssues();
