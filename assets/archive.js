(() => {
  const root = document.documentElement;
  const book = document.querySelector(".reading-log");
  const bar = document.querySelector(".archive-bar");
  const nav = document.querySelector(".book-nav");
  const catalog = bar.querySelector("details");
  const prev = nav.querySelector(".prev"), next = nav.querySelector(".next");
  const expand = bar.querySelector(".expand");
  const frames = Array.from(book.children);
  const last = frames.length - 1;
  const pages = frames.map(f => f.firstElementChild);
  const reduced = matchMedia("(prefers-reduced-motion: reduce)");
  const narrow = matchMedia("(max-width:950px)");
  const mobile = matchMedia("(max-width:620px)");
  const number = i => pages[i].dataset.page;
  const board = i => i === 0 || i === last;
  let logIndex = 0;
  const links = pages.map((page, i) => {
    page.id = "page-" + number(i);
    page.tabIndex = -1;
    const li = document.createElement("li");
    const link = document.createElement("a");
    const folio = document.createElement("span");
    folio.textContent = board(i) ? "—" : "P." + number(i);
    if (board(i)) link.className = "toc-board";
    const label = page.classList.contains("all-books-page")
      ? "阅读记录 " + (++logIndex)
      : page.getAttribute("aria-label") || page.querySelector("h2")?.firstChild.textContent;
    link.href = "#" + page.id;
    link.append(folio, document.createTextNode(i === 1 ? "书架与统计" : label));
    li.append(link);
    catalog.querySelector("ol").append(li);
    return link;
  });
  let current = 0, visible = [], zoom = false, single, animations = [];
  const fromHash = () => Math.max(0,pages.findIndex(p => "#"+p.id === location.hash));
  function group(index) {
    if (single || board(index)) return [index];
    const left = index % 2 ? index : index - 1;
    return left === last-1 ? [left] : [left,left + 1];
  }
  function finish() {
    for (const animation of animations) animation.cancel();
    animations = [];
    frames.forEach((frame,i) => {
      const place = visible.indexOf(i);
      if (place === -1) delete frame.dataset.side;
      else frame.dataset.side = visible.length === 1 ? "solo" : place ? "right" : "left";
      frame.inert = place === -1;
    });
  }
  function animate(frame, steps, duration) {
    animations.push(frame.animate(steps, {duration, easing:"cubic-bezier(.32,.06,.22,1)",fill:"both"}));
  }
  function turn(old) {
    const forward = visible[0] > old[0];
    if (single) {
      if (document.hidden) return;
      animate(frames[current], [{opacity:.72},{opacity:1}],180);
    } else {
      // Both paper faces pivot around the same translating spine, including the covers.
      const spine = group => group.length === 2 ? 0 : group[0] === 0 ? -50 : 50;
      const direction = forward ? -1 : 1;
      for (const pair of [old,visible]) {
        for (const i of pair) {
          const frame = frames[i];
          const left = i === last || i % 2 === 1;
          const outgoing = pair === old;
          const rotating = outgoing ? left !== forward : left === forward;
          frame.dataset.side = left ? "left" : "right";
          const face = (shift,angle) => ({
            transform:"translateX("+shift+"%) rotateY("+angle+"deg)",
            zIndex:rotating ? 4 : 1,
            transformOrigin:left ? "right center" : "left center"
          });
          animate(frame,[face(spine(old),rotating && !outgoing ? -180*direction : 0),
            face(spine(visible),rotating && outgoing ? 180*direction : 0)],730);
        }
      }
    }
    const active = animations;
    Promise.all(active.map(a => a.finished)).then(() => {
      if (animations === active) finish();
    }).catch(() => {}); // A resize or another page turn cancels this transition.
  }
  function show(index, motion=true, update=true) {
    if (index < 0 || index > last) return;
    const old = visible;
    current = index;
    visible = group(index);
    document.body.classList.toggle("showing-board", board(index));
    finish();
    for (const i of visible) fitTypography(frames[i],mobile.matches);
    prev.disabled = visible[0] === 0;
    next.disabled = visible[visible.length-1] === last;
    nav.querySelector("output").textContent = board(index) ? pages[index].getAttribute("aria-label") :
      visible.map(number).join(" — ") + " / " + number(last-1);
    links.forEach((link,i) => {
      if (visible.includes(i)) link.setAttribute("aria-current","page");
      else link.removeAttribute("aria-current");
    });
    catalog.open = false;
    if (update && location.hash !== links[index].hash) {
      try { history.replaceState(null,"",links[index].hash); } catch {}
    }
    if (motion) window.scrollTo(0,0);
    const unmatched = (last % 2 === 0 && (index === last || old.includes(last)));
    if (old.length && motion && old[0] !== visible[0] && !reduced.matches && Element.prototype.animate && !unmatched) turn(old);
  }
  function layout() {
    single = narrow.matches || zoom;
    document.body.classList.add("bound");
    document.body.classList.toggle("single",single);
    const width = single ? Math.min(1080,innerWidth, narrow.matches?1080:innerWidth*.86) :
      Math.min(1080,Math.floor(innerWidth*.435),Math.floor((innerHeight-bar.offsetHeight-nav.offsetHeight-12)*.75));
    const viewport = window.visualViewport;
    const visibleHeight = viewport && Math.abs(viewport.scale-1)<.01 ? Math.min(viewport.height,innerHeight) : innerHeight;
    const available = Math.max(1,visibleHeight - bar.offsetHeight - nav.offsetHeight);
    const coverWidth = Math.max(1,Math.floor(Math.min(innerWidth*.90, (available - 28)*.75,1080)));
    const coverHeight = coverWidth * 4 / 3;
    root.style.setProperty("--board-width",coverWidth+"px");
    root.style.setProperty("--board-height",coverHeight+"px");
    root.style.setProperty("--board-top",bar.offsetHeight + Math.max(0,(available-coverHeight)/2)+"px");
    root.style.setProperty("--w",width+"px");
    root.style.setProperty("--h",width*4/3+"px");
    root.style.setProperty("--scale",width/1080);
    show(current,false,false);
  }
  function step(forward) {
    show(forward ? visible[visible.length-1] + 1 : visible[0] - 1);
  }
  function setZoom(index) {
    zoom = !zoom;
    current = index;
    layout();
    show(current,false);
    window.scrollTo(0,0);
  }
  prev.onclick = () => step(false);
  next.onclick = () => step(true);
  bar.addEventListener("click",e => {
    const a = e.target.closest("a");
    if (!a) return;
    e.preventDefault();
    const i = Math.max(0,links.indexOf(a));
    show(i);
    pages[i].focus({preventScroll:true});
  });
  document.addEventListener("pointerdown", e => {
    if (!catalog.contains(e.target)) catalog.open = false;
  });
  window.addEventListener("hashchange",() => show(fromHash(),true,false));
  window.addEventListener("keydown",e => {
    if (e.ctrlKey || e.altKey || e.metaKey || e.shiftKey) return;
    if (catalog.open) {
      if (e.key === "Escape") {catalog.open=false; catalog.querySelector("summary").focus();}
      return;
    }
    if (e.key === "ArrowRight" || e.key === "ArrowLeft") step(e.key === "ArrowRight");
    else if (e.key === "Home" && !single) show(0);
    else if (e.key === "End" && !single) show(last);
    else if (e.key === "Escape" && zoom) setZoom(current);
    else return;
    e.preventDefault();
  });
  let start, swiped = 0;
  book.addEventListener("touchstart",e => {start=e.touches.length === 1 ? e.touches[0] : null},{passive:true});
  book.addEventListener("touchend",e => {
    if (!start || e.touches.length || window.visualViewport?.scale>1) return;
    const dx = e.changedTouches[0].clientX-start.clientX, dy=e.changedTouches[0].clientY-start.clientY;
    if (Math.abs(dx)>65 && Math.abs(dx)>Math.abs(dy)*1.6) {
      swiped=Date.now(); step(dx<0);
    }
    start = null;
  },{passive:true});
  book.addEventListener("click",e => {
    if (e.target.closest("a")) return;
    const cover = e.target.closest(".board");
    if (cover && Date.now()-swiped>=450 && !animations.length && getSelection().isCollapsed) {
      step(cover === pages[0]); return;
    }
    const page = e.target.closest(".sheet");
    if (!page || narrow.matches || Date.now()-swiped<450 || !getSelection().isCollapsed || animations.length) return;
    setZoom(pages.indexOf(page));
  });
  expand.hidden = !document.fullscreenEnabled;
  expand.onclick = async () => {
    try {
      if (document.fullscreenElement) await document.exitFullscreen();
      else await root.requestFullscreen();
    } catch { expand.hidden = true; }
  };
  document.addEventListener("fullscreenchange",() => {
    expand.setAttribute("aria-pressed",String(!!document.fullscreenElement));
    expand.title = document.fullscreenElement ? "退出全屏" : "全屏";
    expand.setAttribute("aria-label",expand.title);
  });
  current=fromHash();
  bar.hidden = nav.hidden = false;
  layout();
  window.addEventListener("resize",layout);
  window.addEventListener("pageshow",layout);
  if (window.visualViewport) window.visualViewport.addEventListener("resize", () => {
    if (single && board(current) && Math.abs(window.visualViewport.scale-1)<.01) layout();
  });
  window.addEventListener("beforeprint",() => {finish();fitTypography(book,false)});
  window.addEventListener("afterprint",layout);
  document.fonts.ready.then(() => {layout();root.dataset.layoutReady="true"});
})();
