let launches = [];
const $ = (selector, parent = document) => parent.querySelector(selector);
const $$ = (selector, parent = document) => [...parent.querySelectorAll(selector)];
const grid = $("#launchGrid");
let visibleCount = 6;

function formatDate(value) {
  return new Intl.DateTimeFormat("ru-RU", {
    day: "2-digit", month: "long", year: "numeric", hour: "2-digit", minute: "2-digit"
  }).format(new Date(value));
}

function escapeHtml(value = "") {
  const node = document.createElement("div");
  node.textContent = value;
  return node.innerHTML;
}

function cardTemplate(item, index) {
  return `<article class="launch-card reveal">
    <span class="launch-index">MISSION / ${String(index + 1).padStart(3, "0")}</span>
    <span class="status ${item.status}">${escapeHtml(item.statusText)}</span>
    <h3>${escapeHtml(item.name)}</h3>
    <span class="date">${formatDate(item.date)} · ${escapeHtml(item.provider)}</span>
    <p>${escapeHtml(item.description)}</p>
    <a class="launch-detail-link" href="/launch/${encodeURIComponent(item.id)}">Подробнее о миссии <span>→</span></a>
  </article>`;
}

async function loadLaunches() {
  if (!grid) return;
  grid.classList.add("is-fetching");
  const query = $("#launchSearch")?.value.trim() || "";
  const status = $("#statusFilter")?.value || "all";
  const period = $("#dateFilter")?.value || "all";
  try {
    const response = await fetch(`/api/launches?q=${encodeURIComponent(query)}&status=${status}&period=${period}&limit=100`);
    if (!response.ok) throw new Error("Ошибка загрузки");
    const payload = await response.json();
    launches = payload.results;
    render();
    updateHero();
  } catch (error) {
    grid.innerHTML = `<p class="api-error">Не удалось получить данные. Попробуйте обновить страницу позже.</p>`;
    $("#emptyState").style.display = "none";
    $("#showMore").style.display = "none";
  } finally {
    grid.classList.remove("is-fetching");
  }
}

function render() {
  if (!grid) return;
  const shown = launches.slice(0, visibleCount);
  grid.innerHTML = shown.map(cardTemplate).join("");
  $("#emptyState").style.display = launches.length ? "none" : "block";
  $("#showMore").style.display = launches.length > visibleCount ? "flex" : "none";
  observeReveals();
}

function updateHero() {
  const item = launches.find(launch => new Date(launch.date).getTime() > Date.now());
  if (!item) {
    $(".launch-provider").textContent = "РАСПИСАНИЕ ОБНОВЛЯЕТСЯ";
    $(".next-launch-card h2").textContent = "Ожидаем следующий запуск";
    $$(".countdown strong").forEach(element => element.textContent = "00");
    return;
  }
  $("#launchCount").textContent = String(launches.length).padStart(2, "0");
  $(".launch-provider").textContent = `${item.provider} · ${item.location}`;
  $(".next-launch-card h2").textContent = item.name;
  $(".card-detail").onclick = () => location.href = `/launch/${encodeURIComponent(item.id)}`;
  startCountdown(item.date);
}

function formatNewsDate(value) {
  return new Intl.DateTimeFormat("ru-RU", {
    day: "2-digit", month: "long", year: "numeric"
  }).format(new Date(value));
}

async function loadNews() {
  const featured = $("#newsFeatured");
  const stack = $("#newsStack");
  if (!featured || !stack) return;
  try {
    const response = await fetch("/api/news?limit=4");
    if (!response.ok) throw new Error("Ошибка загрузки новостей");
    const { results } = await response.json();
    if (!results.length) return;
    const main = results[0];
    featured.innerHTML = `
      <div class="news-art moon-art"><img src="${escapeHtml(main.image || "/images/moon.jpg")}" alt="${escapeHtml(main.title)}"><span class="scan-line"></span></div>
      <div class="news-content"><span class="tag">${escapeHtml(main.newsSite)}</span><time>${formatNewsDate(main.publishedAt)}</time>
      <h3>${escapeHtml(main.title)}</h3><p>${escapeHtml(main.summary)}</p>
      <a href="${escapeHtml(main.url)}" target="_blank" rel="noopener">Читать в источнике <span>→</span></a></div>`;
    stack.innerHTML = results.slice(1).map((article, index) => `
      <a class="news-small reveal" href="${escapeHtml(article.url)}" target="_blank" rel="noopener">
        <div class="news-number">${String(index + 1).padStart(2, "0")}</div>
        <div><span class="tag">${escapeHtml(article.newsSite)}</span><h3>${escapeHtml(article.title)}</h3>
        <time>${formatNewsDate(article.publishedAt)}</time></div><span class="round-arrow">↗</span>
      </a>`).join("");
    observeReveals();
  } catch (_error) {
    // Оставляем редакционную подборку из HTML как резервный вариант.
  }
}

function initTicker() {
  const track = $(".ticker-track");
  const original = $(".ticker-group", track);
  if (!track || !original) return;
  const rebuild = () => {
    $$(".ticker-group:not(:first-child)", track).forEach(group => group.remove());
    const width = original.getBoundingClientRect().width;
    if (!width) return;
    const copies = Math.max(3, Math.ceil(innerWidth / width) + 2);
    for (let index = 1; index < copies; index++) {
      const clone = original.cloneNode(true);
      clone.setAttribute("aria-hidden", "true");
      track.appendChild(clone);
    }
    track.style.setProperty("--ticker-shift", `${width}px`);
    track.style.animationDuration = `${Math.max(14, width / 42)}s`;
  };
  rebuild();
  let resizeTimer;
  addEventListener("resize", () => {
    clearTimeout(resizeTimer);
    resizeTimer = setTimeout(rebuild, 160);
  });
}

let countdownTimer;
function startCountdown(date) {
  clearInterval(countdownTimer);
  const target = new Date(date);
  const tick = () => {
    const remaining = target.getTime() - Date.now();
    if (remaining <= 0) {
      clearInterval(countdownTimer);
      updateHero();
      return;
    }
    const diff = remaining;
    const values = [
      Math.floor(diff / 864e5), Math.floor(diff / 36e5) % 24,
      Math.floor(diff / 6e4) % 60, Math.floor(diff / 1e3) % 60
    ];
    $$(".countdown strong").forEach((element, index) => {
      element.textContent = String(values[index]).padStart(2, "0");
    });
  };
  tick();
  countdownTimer = setInterval(tick, 1000);
}

let searchTimer;
["launchSearch", "statusFilter", "dateFilter"].forEach(id => {
  const control = $("#" + id);
  if (!control) return;
  control.addEventListener(id === "launchSearch" ? "input" : "change", () => {
    clearTimeout(searchTimer);
    visibleCount = 6;
    searchTimer = setTimeout(loadLaunches, id === "launchSearch" ? 280 : 0);
  });
});

$("#resetFilters")?.addEventListener("click", () => {
  $("#launchSearch").value = "";
  $("#statusFilter").value = "all";
  $("#dateFilter").value = "all";
  visibleCount = 6;
  loadLaunches();
});
$("#showMore")?.addEventListener("click", () => {
  visibleCount += 6;
  render();
});

function observeReveals() {
  const observer = new IntersectionObserver(entries => entries.forEach(entry => {
    if (entry.isIntersecting) {
      entry.target.classList.add("visible");
      observer.unobserve(entry.target);
    }
  }), { threshold: .08 });
  $$(".reveal:not(.visible)").forEach(element => observer.observe(element));
}

function initStars() {
  const canvas = $("#starfield");
  if (!canvas) return;
  const context = canvas.getContext("2d");
  let stars = [];
  function resize() {
    const ratio = devicePixelRatio || 1;
    canvas.width = innerWidth * ratio;
    canvas.height = innerHeight * ratio;
    canvas.style.width = `${innerWidth}px`;
    canvas.style.height = `${innerHeight}px`;
    context.setTransform(ratio, 0, 0, ratio, 0, 0);
    stars = Array.from({ length: Math.min(180, innerWidth / 7) }, () => ({
      x: Math.random() * innerWidth, y: Math.random() * innerHeight,
      r: Math.random() * 1.2 + .15, a: Math.random() * .65 + .15, v: Math.random() * .08 + .02
    }));
  }
  function draw() {
    context.clearRect(0, 0, innerWidth, innerHeight);
    stars.forEach(star => {
      star.y += star.v;
      if (star.y > innerHeight) star.y = 0;
      context.beginPath();
      context.fillStyle = `rgba(255,242,207,${star.a})`;
      context.arc(star.x, star.y, star.r, 0, Math.PI * 2);
      context.fill();
    });
    requestAnimationFrame(draw);
  }
  resize();
  draw();
  addEventListener("resize", resize);
}

window.addEventListener("load", () => setTimeout(() => {
  $(".preloader")?.classList.add("hide");
  document.body.classList.remove("is-loading");
  observeReveals();
}, 850));
addEventListener("scroll", () => $(".site-header")?.classList.toggle("scrolled", scrollY > 40));
addEventListener("mousemove", event => {
  if (!$(".cursor-glow")) return;
  $(".cursor-glow").style.left = event.clientX + "px";
  $(".cursor-glow").style.top = event.clientY + "px";
});
$(".menu-toggle")?.addEventListener("click", () => $("#mainNav").classList.toggle("open"));
$$(".nav a").forEach(link => link.addEventListener("click", () => $("#mainNav").classList.remove("open")));
$(".search-toggle")?.addEventListener("click", () => {
  $(".search-overlay").classList.add("open");
  setTimeout(() => $("#globalSearch").focus(), 300);
});
$(".overlay-close")?.addEventListener("click", () => $(".search-overlay").classList.remove("open"));
$("#globalSearch")?.addEventListener("keydown", event => {
  if (event.key !== "Enter") return;
  event.preventDefault();
  $("#launchSearch").value = event.target.value;
  $(".search-overlay").classList.remove("open");
  visibleCount = 12;
  loadLaunches();
  $("#launches").scrollIntoView();
});
addEventListener("keydown", event => {
  if (event.key === "Escape") $(".search-overlay")?.classList.remove("open");
});

loadLaunches();
loadNews();
initTicker();
initStars();
observeReveals();
