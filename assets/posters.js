function fitTypography(root, mobile) {
  for (const info of root.querySelectorAll(".book-info")) {
    const title = info.querySelector(".book-title");
    title.style.removeProperty("font-size");
    if (mobile) continue;
    const available = info.parentElement.clientHeight - 16;
    const length = [...title.textContent.trim()].length;
    const sizes = length > 13 ? [32,28,25,22,19] : [36,34,32,30,28,26,25];
    const lines = length <= 11 ? 1 : 2;
    for (const size of sizes) {
      title.style.fontSize = size+"px";
      if (info.offsetHeight <= available && title.offsetHeight <= size * (lines * 1.26 + .04)) break;
    }
  }
  for (const q of root.querySelectorAll(".quote")) {
    q.style.removeProperty("font-size");
    if (mobile) continue;
    for (const size of [25,24,23,22,21,20,19,18]) {
      q.style.fontSize = size+"px";
      if (q.scrollHeight <= q.clientHeight + 1) break;
    }
  }
  for (const stat of root.querySelectorAll(".stat dd")) {
    const value = stat.querySelector(".stat-value");
    value.style.removeProperty("font-size");
    let size = parseFloat(getComputedStyle(value).fontSize);
    while (stat.scrollWidth > stat.clientWidth && size > 15) value.style.fontSize = (--size)+"px";
  }
}
