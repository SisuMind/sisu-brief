const $ = (id) => document.getElementById(id);
const data = JSON.parse($("issue").textContent);
let prefs = {};
try {
  prefs = JSON.parse(localStorage.getItem("sisu-brief-v1")) || {};
} catch {}
let lang = ["zh", "en", "fi"].includes(prefs.lang) ? prefs.lang : "zh";
const channels = ["all", "following", ...data.reports.map((r) => r.channel)];
if (channels.includes("finland"))
  channels.splice(channels.indexOf("finland") + 1, 0, "life");
let profile = Reading.defaults(channels);
try {
  profile = Reading.validate(
    JSON.parse(localStorage.getItem("sisu-profile")),
    channels,
  );
} catch {}
let current = channels.includes(prefs.channel) ? prefs.channel : "all";
let minimum = prefs.minimum === 70 ? 70 : 0;
$("language").value = lang;
function save() {
  try {
    localStorage.setItem(
      "sisu-brief-v1",
      JSON.stringify({ lang, minimum, channel: current, theme }),
    );
  } catch {}
}
function t(zh, en, fi) {
  return { zh, en, fi }[lang];
}
function el(parent, tag, text, cls) {
  const node = document.createElement(tag);
  if (text != null) node.textContent = text;
  if (cls) node.className = cls;
  parent.append(node);
  return node;
}
function channelLabel(c) {
  return (
    {
      all: t("全部", "All", "Kaikki"),
      following: t("我的关注", "Following", "Seuranta"),
      life: t("芬兰生活", "Life in Finland", "Arki Suomessa"),
      economy: t("全球经济", "Economy", "Talous"),
      finland: t("芬兰", "Finland", "Suomi"),
      kuopio: t("库奥皮奥", "Kuopio", "Kuopio"),
    }[c] || c
  );
}
function links(parent, refs) {
  for (const r of refs) {
    if (!/^https?:\/\//i.test(r.url)) continue;
    const a = el(parent, "a", r.source + " ↗");
    a.href = r.url;
    a.target = "_blank";
    a.rel = "noopener noreferrer";
  }
}
function sourceLine(article, refs) {
  for (const ref of refs) {
    const line = el(article, "div", null, "sources");
    el(line, "span", t("来源", "Source", "Lähde") + " · " + ref.source);
    links(line, [
      { url: ref.url, source: t("阅读原文", "Original", "Lue alkuperäinen") },
    ]);
    if (ref.license) links(line, [{ url: ref.license, source: "CC BY 4.0" }]);
  }
}
function stamp(d) {
  return new Date(d).toLocaleString(lang, {
    dateStyle: "medium",
    timeStyle: "short",
    timeZone: "Asia/Shanghai",
  });
}
const dates = Object.keys(data.archive).sort().reverse();
let day = "",
  savedOnly = false,
  query = "";
let bookmarks = {};
try {
  bookmarks = JSON.parse(localStorage.getItem("sisu-stars")) || {};
} catch {}
const keyOf = (s) => s.references[0].url + "#" + s.published_utc;
// Reading state stays in this browser. A changed summary can be read again.
let unreadOnly = false,
  pendingIndex = null;
let read = new Map();
let previousLinks = null;
try {
  read = new Map(JSON.parse(localStorage.getItem("sisu-read-v1") || "[]"));
} catch {}
function readingKey(s) {
  return (
    keyOf(s) +
    "#" +
    (s.fingerprint || (s.text ? JSON.stringify(s.text) : "link"))
  );
}
function isRead(s) {
  return read.has(readingKey(s));
}
function mark(row, story) {
  const key = readingKey(story);
  row.dataset.anchor = keyOf(story);
  const button = el(row.querySelector(".meta"), "button", null, "read-toggle");
  const fresh =
    previousLinks &&
    !previousLinks.has(story.references[0].url) &&
    !day &&
    !query &&
    !savedOnly;
  const paint = () => {
    const done = isRead(story);
    row.classList.toggle("was-read", done);
    button.textContent = done
      ? t("✓ 已读", "✓ Read", "✓ Luettu")
      : fresh
        ? t("● 新消息", "● New", "● Uusi")
        : t("● 未读", "● Unread", "● Lukematta");
    button.setAttribute("aria-pressed", String(done));
    button.title = done
      ? t("标为未读", "Mark unread", "Merkitse lukemattomaksi")
      : t("标为已读", "Mark read", "Merkitse luetuksi");
    button.setAttribute("aria-label", button.title);
  };
  const setRead = (done) => {
    if (done === isRead(story)) return;
    if (done) read.set(key, Date.now());
    else read.delete(key);
    while (read.size > 1500) read.delete(read.keys().next().value);
    try {
      localStorage.setItem("sisu-read-v1", JSON.stringify([...read]));
    } catch {}
    paint();
    if (unreadOnly) render();
    else updateUnreadCount();
  };
  button.onclick = () => setRead(!isRead(story));
  row.querySelectorAll(".sources a").forEach((a) =>
    a.addEventListener("click", () => {
      if (story.references.some((r) => r.url === a.getAttribute("href")))
        setTimeout(() => setRead(true), 0);
    }),
  );
  paint();
}
let eligible = [];
function updateUnreadCount() {
  const count = eligible.filter((s) => !isRead(s)).length;
  $("unread").textContent =
    t("只看未读", "Unread", "Lukematta") + " · " + count;
  $("unread").setAttribute("aria-pressed", String(unreadOnly));
}
function highlights(news, items) {
  const picks = items
    .filter((s) => s.text && s.score >= 70)
    .sort((a, b) => b.score - a.score || newest(a, b))
    .slice(0, 5);
  if (!picks.length) return;
  const block = el(news, "section", null, "picks");
  el(block, "h2", t("今日重点", "Today's highlights", "Päivän tärkeimmät"));
  picks.forEach((s, i) => {
    const title = s.text[lang] || s.text.en;
    const b = el(block, "button");
    el(b, "span", String(i + 1).padStart(2, "0"));
    el(b, "strong", title.title || title.summary);
    el(b, "small", "↓");
    b.onclick = () => {
      const target = anchor(keyOf(s));
      if (target) {
        target.tabIndex = -1;
        target.focus({ preventScroll: true });
        target.scrollIntoView({ block: "start" });
      }
    };
  });
}
const systemTheme = matchMedia("(prefers-color-scheme: dark)");
let theme = ["light", "dark"].includes(prefs.theme) ? prefs.theme : "auto";
function appearance() {
  const dark = theme === "dark" || (theme === "auto" && systemTheme.matches);
  document.documentElement.dataset.theme = dark ? "dark" : "light";
  document.querySelector('meta[name="theme-color"]').content = dark
    ? "#101f20"
    : "#084940";
  const labels = {
    auto: t("跟随系统", "System", "Järjestelmä"),
    dark: t("深色", "Dark", "Tumma"),
    light: t("浅色", "Light", "Vaalea"),
  };
  const b = $("theme");
  b.textContent = { auto: "◐", light: "☼", dark: "☾" }[theme];
  b.title = t("主题", "Theme", "Teema") + " · " + labels[theme];
  b.setAttribute("aria-label", b.title);
}
$("theme").onclick = () => {
  theme = { auto: "dark", dark: "light", light: "auto" }[theme];
  appearance();
  save();
};
systemTheme.addEventListener("change", appearance);
function showChanges() {
  const old = data.index,
    next = pendingIndex;
  const changes = [];
  if (old && Array.isArray(next?.news) && next.notices) {
    const fresh = next.news.filter((k) => !old.news.includes(k)).length;
    const added = Object.keys(next.notices).filter(
      (k) => !Object.hasOwn(old.notices, k),
    ).length;
    const revised = Object.keys(next.notices).filter(
      (k) =>
        Object.hasOwn(old.notices, k) && old.notices[k] !== next.notices[k],
    ).length;
    if (fresh)
      changes.push(
        t(
          fresh + " 条新消息",
          "New stories · " + fresh,
          "Uusia uutisia · " + fresh,
        ),
      );
    if (added)
      changes.push(
        t(
          added + " 条新公告",
          "New notices · " + added,
          "Uusia tiedotteita · " + added,
        ),
      );
    if (revised)
      changes.push(
        t(
          revised + " 条公告修订",
          "Revised notices · " + revised,
          "Päivitettyjä tiedotteita · " + revised,
        ),
      );
  }
  const watched = Object.entries(next?.events || {}).filter(
    ([k, v]) => v !== old?.events?.[k] && Watches.changed(k, v),
  ).length;
  if (watched)
    changes.unshift(
      t(
        "追踪更新 " + watched + " 项",
        "Tracked updates · " + watched,
        "Seurannan päivitykset · " + watched,
      ),
    );
  $("changes").textContent = changes.join("　/　");
  $("changes").hidden = !changes.length;
}
function anchor(key) {
  return [...document.querySelectorAll("[data-anchor]")].find(
    (x) => x.dataset.anchor === key,
  );
}
function savePosition() {
  const node = [...document.querySelectorAll("[data-anchor]")].find(
    (x) =>
      x.getBoundingClientRect().bottom > 32 &&
      x.getBoundingClientRect().top < innerHeight,
  );
  try {
    sessionStorage.setItem(
      "brief-return",
      JSON.stringify({
        day,
        query,
        savedOnly,
        unreadOnly,
        links: data.reports.flatMap((r) =>
          [...r.items, ...(r.digest?.stories || [])].map(
            (s) => s.references[0].url,
          ),
        ),
        top: scrollY,
        key: node?.dataset.anchor,
        offset: node?.getBoundingClientRect().top,
        panels: [
          ...document.querySelectorAll(".revision-log[open],.timeline[open]"),
        ].map((box) => [
          box.closest("[data-anchor]").dataset.anchor,
          box.classList.contains("timeline") ? "timeline" : "revision-log",
        ]),
        expanded: [...document.querySelectorAll("article .study[open]")].map(
          (box) => box.closest("article").dataset.anchor,
        ),
      }),
    );
    history.scrollRestoration = "manual";
  } catch {}
}
function resume() {
  let state;
  try {
    state = JSON.parse(sessionStorage.getItem("brief-return"));
    sessionStorage.removeItem("brief-return");
  } catch {}
  if (state) {
    ({ day, query, savedOnly, unreadOnly } = state);
    previousLinks = new Set(state.links);
    $("query").value = query;
  }
  render();
  if (state) {
    history.scrollRestoration = "manual";
    window.addEventListener(
      "pageshow",
      () =>
        requestAnimationFrame(() => {
          for (const [key, kind] of state.panels || []) {
            const panel = anchor(key)?.querySelector(
              kind === "timeline" ? ".timeline" : ".revision-log",
            );
            if (panel) panel.open = true;
          }
          const row = state.key ? anchor(state.key) : null;
          for (const key of state.expanded || []) {
            const box = anchor(key)?.querySelector(".study");
            if (box) box.open = true;
          }
          if (row && row.getClientRects().length && state.top > 0)
            scrollBy(0, row.getBoundingClientRect().top - state.offset);
          else scrollTo(0, state.top);
          requestAnimationFrame(() => {
            history.scrollRestoration = "auto";
          });
        }),
      { once: true },
    );
  }
}

function library() {
  const date = $("day");
  date.min = dates.at(-1);
  date.max = dates[0];
  date.value = day;
  date.setAttribute(
    "aria-label",
    t("按发布日期浏览", "Publication date", "Julkaisupäivä"),
  );
  $("query").placeholder = t(
    "搜索所有日期和频道",
    "Search all dates and topics",
    "Hae kaikista aiheista",
  );
  $("query").setAttribute("aria-label", $("query").placeholder);
  $("saved").textContent =
    "★ " +
    t("收藏", "Saved", "Tallennetut") +
    " " +
    Object.keys(bookmarks).length;
  $("saved").setAttribute("aria-pressed", String(savedOnly));
  $("latest").textContent = t("回到最新", "Latest", "Uusin");
}
function resetFilters() {
  savedOnly = false;
  query = "";
  $("query").value = "";
}
$("latest").onclick = () => {
  day = "";
  unreadOnly = false;
  minimum = 0;
  resetFilters();
  render();
};
$("day").onchange = (e) => {
  day = e.target.value;
  resetFilters();
  render();
};
$("query").oninput = (e) => {
  query = e.target.value.trim().toLowerCase();
  render();
};
$("saved").onclick = () => {
  savedOnly = !savedOnly;
  render();
};
const newest = (a, b) =>
  Date.parse(b.published_utc) - Date.parse(a.published_utc);
function storiesFor(report) {
  return day
    ? data.archive[day]?.[report.channel] || []
    : report.digest?.stories || [];
}
function findStories(reports) {
  let all = [];
  if (savedOnly) {
    all = Object.values(bookmarks);
  } else if (query) {
    for (const d of dates) {
      for (const [channel, items] of Object.entries(data.archive[d]))
        for (const s of items) all.push({ ...s, channel, day: d });
    }
  } else {
    for (const report of reports)
      for (const s of storiesFor(report))
        all.push({ ...s, channel: report.channel, day });
  }
  return all
    .filter((s) => savedOnly || matchesView(s, query ? "all" : current))
    .filter((s) =>
      query.split(/\s+/).every((q) =>
        JSON.stringify([s.text, s.references, s.words, channelLabel(s.channel)])
          .toLowerCase()
          .includes(q),
      ),
    )
    .sort(newest);
}
function star(article, s) {
  const key = keyOf(s);
  const btn = el(article, "button", bookmarks[key] ? "★" : "☆", "star");
  btn.setAttribute(
    "aria-label",
    bookmarks[key]
      ? t("取消收藏", "Unsave", "Poista")
      : t("收藏", "Save", "Tallenna"),
  );
  btn.setAttribute("aria-pressed", String(!!bookmarks[key]));
  btn.onclick = () => {
    const next = { ...bookmarks };
    if (next[key]) delete next[key];
    else next[key] = s;
    try {
      localStorage.setItem("sisu-stars", JSON.stringify(next));
      bookmarks = next;
      render();
    } catch {
      btn.textContent = t("无法保存", "Storage full", "Tallennusvirhe");
    }
  };
}

let pendingEdition = null;
const notified = new Set();
function connectionStatus() {
  const cached = !!document.querySelector('meta[name="sisu-offline"]');
  $("connectivity").hidden = navigator.onLine && !cached;
  $("connectivity").textContent = t(
    "正在阅读离线副本，原文需要联网。",
    "Offline copy. Original links need a connection.",
    "Offline-kopio. Linkit tarvitsevat verkkoyhteyden.",
  );
  $("refresh").hidden = !navigator.onLine || !(cached || pendingEdition);
  $("refresh").textContent = pendingEdition
    ? t("查看最新简报", "View latest brief", "Näytä uusin katsaus")
    : t("重新连接", "Reconnect", "Yhdistä uudelleen");
  if (!navigator.onLine && $("update").open) $("update").close();
  $("install").textContent = t("安装简报", "Install app", "Asenna sovellus");
}

function officialPanels(parent, reports) {
  const info = data.official;
  if (!info) return;
  const notices = [
    ...(info.kela || []),
    ...(info.suomi || []),
    ...(info.vero || []),
  ]
    .filter((item) => matchesView(item, current))
    .sort((a, b) => b.date.localeCompare(a.date));
  const roads = (info.traffic || []).filter((r) =>
    matchesView({ ...r, channel: "kuopio" }, current),
  );
  const has = (c) => reports.some((r) => r.channel === c);
  const license = {
    url: "https://creativecommons.org/licenses/by/4.0/",
    source: "CC BY 4.0",
  };
  function panel(title, description, refs) {
    const box = el(parent, "section", null, "panel official");
    el(box, "h2", title);
    el(box, "p", description);
    links(el(box, "div", null, "sources"), refs);
    return box;
  }
  const stamp = Date.parse(data.reports[0].end_utc);
  if (has("finland")) policyEvents(parent, info.events || [], stamp + 86400000);
  if (has("finland") && (current !== "following" || notices.length)) {
    const box = panel(
      t(
        "芬兰公共服务 · 近 30 天",
        "Public services · Last 30 days",
        "Julkiset palvelut · 30 päivää",
      ),
      t(
        "英文公告按发布日期排列。办理业务前请核对原文最新版本。",
        "English notices by publication date. Check the current instructions before applying.",
        "Englanninkieliset tiedotteet julkaisupäivän mukaan. Tarkista ajantasaiset ohjeet alkuperäislähteestä.",
      ),
      [
        { source: "Kela", url: "https://www.kela.fi/news-archive-kela" },
        { source: "Suomi.fi", url: "https://www.suomi.fi/news" },
        {
          source: t("Vero 税务", "Vero tax news", "Verohallinto"),
          url: "https://www.vero.fi/en/About-us/newsroom/news/",
        },
        ...Object.entries(info.directory || {}).map(([key, url]) => ({
          source:
            key === "Migri"
              ? t("Migri 移民公告", "Migri feeds", "Migri-syötteet")
              : t(
                  "Studyinfo 升学申请",
                  "Studyinfo applications",
                  "Opintopolku",
                ),
          url,
        })),
        { ...license, source: "Suomi.fi · CC BY 4.0" },
      ],
    );
    const seen = new Set();
    for (const n of notices) {
      const key = n.source + n.title;
      const row = el(box, "div", null, "notice");
      row.dataset.anchor = n.url;
      row.dataset.expiry = stamp + 86400000;
      el(
        row,
        "small",
        n.date +
          " · " +
          {
            suomi: "Suomi.fi · CC BY 4.0",
            kela: "Kela",
            vero: "Vero · Finnish Tax Administration",
          }[n.source] +
          (seen.has(key)
            ? t(
                " · 同名早期公告",
                " · Earlier notice with same title",
                " · Aiempi samanniminen tiedote",
              )
            : ""),
      );
      seen.add(key);
      links(row, [{ url: n.url, source: n.title }]);
      followBadge(row, n);
      const stages = {
        proposal: t("提案", "Proposal", "Ehdotus"),
        passed: t("议会已通过", "Passed by Parliament", "Eduskunta hyväksynyt"),
        scheduled: t("公告称将生效", "Scheduled", "Tulossa voimaan"),
        effective: t(
          "公告称已生效",
          "In force at publication",
          "Voimassa julkaistaessa",
        ),
      };
      const groups = {
        students: t("学生", "Students", "Opiskelijat"),
        employers: t("雇主", "Employers", "Työnantajat"),
        pensioners: t("退休人员", "Pensioners", "Eläkeläiset"),
        families: t("有子女的家庭", "Families with children", "Lapsiperheet"),
        developers: t(
          "软件开发者",
          "Software developers",
          "Ohjelmistokehittäjät",
        ),
        taxpayers: t("纳税人", "Taxpayers", "Veronmaksajat"),
        entrepreneurs: t("创业者", "Entrepreneurs", "Yrittäjät"),
        unemployed: t("失业人员", "Unemployed people", "Työttömät"),
      };
      if (n.stage || n.audience)
        el(
          row,
          "small",
          [
            t("按公告标题识别", "From headline", "Otsikosta"),
            stages[n.stage],
            ...(n.audience || []).map((k) => groups[k]),
          ]
            .filter(Boolean)
            .join(" · "),
          "notice-meta",
        );
      if (n.change)
        el(
          row,
          "small",
          (n.change === "dates"
            ? t(
                "检测到日期信息变化",
                "Date information changed",
                "Päivätiedot muuttuneet",
              )
            : t(
                "检测到原文变化",
                "Source text changed",
                "Lähdeteksti muuttunut",
              )) +
            " · " +
            n.changed +
            " UTC",
          "revision",
        );
      const labels = {
        effective: t("条款生效", "Provision takes effect", "Voimaantulo"),
        valid: t("有效期开始", "Valid from", "Voimassa alkaen"),
        break: t("服务暂停", "Service interruption", "Käyttökatko"),
      };
      if (n.dates?.length) {
        const dates = el(row, "div", null, "policy-dates");
        for (const [kind, ...days] of n.dates) {
          const line = el(
            dates,
            "div",
            labels[kind] + " · " + days.join(" – "),
          );
          if (
            ["effective", "valid"].includes(kind) &&
            n.stage !== "proposal" &&
            !(info.events || []).some((e) =>
              Object.values(e.links).includes(n.url),
            )
          )
            deadline(line, days[0]);
        }
        el(
          dates,
          "small",
          t(
            "日期由程序提取，适用事项和具体时间请查原文。",
            "Dates extracted automatically. Check scope and times at source.",
            "Päivät poimittu automaattisesti. Tarkista soveltamisala ja ajat lähteestä.",
          ),
        );
      }
      revisionList(row, n);
      followEvent(row, n);
    }
  }
  if (has("kuopio") && (current !== "following" || roads.length)) {
    const box = panel(
      t("库奥皮奥 · 道路施工", "Kuopio · Roadworks", "Kuopio · Tietyöt"),
      t(
        "按市镇和施工期筛选，时间为芬兰当地时间。出发前请查实时路况。",
        "Filtered by municipality and schedule. Finnish time. Check live conditions before travel.",
        "Rajattu kunnan ja aikataulun mukaan. Suomen aika. Tarkista liikennetilanne ennen matkaa.",
      ),
      [
        {
          source: t("实时路况", "Live map", "Liikennetilanne"),
          url: "https://liikennetilanne.fintraffic.fi/",
        },
        {
          source: "© Fintraffic / digitraffic.fi",
          url: "https://tie.digitraffic.fi/api/traffic-message/v2/roadworks",
        },
        {
          source: t("使用条款", "Terms", "Käyttöehdot"),
          url: "https://www.digitraffic.fi/en/terms-of-service/",
        },
        license,
      ],
    );
    const format = (d) =>
      new Date(d).toLocaleString(lang, {
        dateStyle: "medium",
        timeStyle: "short",
        timeZone: "Europe/Helsinki",
      });
    for (const r of roads) {
      const row = el(box, "div", null, "notice");
      row.dataset.anchor = r.place + r.start;
      row.dataset.expiry = Math.min(stamp + 10800000, Date.parse(r.end));
      el(row, "small", format(r.start) + " – " + format(r.end));
      el(row, "div", r.place);
      followBadge(row, { ...r, channel: "kuopio" });
    }
  }
  if (has("economy") && current !== "following") {
    const box = panel(
      t(
        "失业率 · 芬兰与欧盟",
        "Unemployment · Finland and EU",
        "Työttömyysaste · Suomi ja EU",
      ),
      t(
        "采用同月季调数据。Sisu Brief 选编，Eurostat 不对改编负责。",
        "Seasonally adjusted, same month. Selection by Sisu Brief. Eurostat is not responsible for the adaptation.",
        "Saman kuukauden kausitasoitetut luvut. Koonti Sisu Brief. Eurostat ei vastaa muokkauksesta.",
      ),
      [
        {
          source: "Eurostat · une_rt_m · " + data.accessed,
          url: "https://ec.europa.eu/eurostat/databrowser/view/une_rt_m/default/table?lang=en",
        },
        license,
      ],
    );
    const r = info.euro;
    if (r)
      el(
        box,
        "div",
        r.month +
          " · " +
          t("芬兰", "Finland", "Suomi") +
          " " +
          r.fi +
          "% · " +
          t("欧盟", "EU", "EU") +
          " " +
          r.eu +
          "%",
        "notice",
      );
  }
  expireNotices();
}
function expireNotices() {
  refreshCountdowns();
  for (const row of document.querySelectorAll("[data-expiry]"))
    row.hidden =
      !navigator.onLine || !(Number(row.dataset.expiry) > Date.now());
}
setInterval(expireNotices, 30000);
for (const event of ["online", "offline", "pageshow", "focus"])
  window.addEventListener(event, expireNotices);
document.addEventListener("visibilitychange", expireNotices);

function render() {
  library();
  appearance();
  showChanges();
  const browsing = !!(query || savedOnly || day);
  document.documentElement.lang = lang;
  for (const id of ["tabs", "news", "side", "tools"]) $(id).replaceChildren();
  const special = ["life", "following"].includes(current);
  const reports = data.reports.filter(
    (r) =>
      current === "all" ||
      current === "following" ||
      current === r.channel ||
      (current === "life" && ["finland", "kuopio"].includes(r.channel)),
  );
  $("settings").title = t("阅读设置", "Reading settings", "Lukuasetukset");
  $("settings").setAttribute("aria-label", $("settings").title);
  const title = t("今日简报", "Today's brief", "Tämän päivän katsaus");
  $("title").textContent = title;
  document.title = title + " · Sisu Brief";
  $("cadence").textContent = t(
    "每小时检查",
    "Checked hourly",
    "Tarkistus tunnin välein",
  );
  $("date").textContent =
    t("上次检查", "Last checked", "Tarkistettu") +
    " " +
    stamp(data.reports[0].end_utc) +
    " UTC+8  ·  " +
    (savedOnly
      ? t("我的收藏", "Saved", "Tallennetut")
      : query
        ? t("全部日期", "All dates", "Kaikki päivät")
        : day || t("最近 24 小时", "Last 24 hours", "Viimeiset 24 tuntia")) +
    "  ·  " +
    t("最新在前", "Newest first", "Uusin ensin");
  $("notice").textContent = t(
    "简报标题和摘要由 AI 整理，可能有误。请核对原文。",
    "AI-generated headlines and summaries may contain errors. Check the originals.",
    "Tekoälyn laatimissa otsikoissa ja tiivistelmissä voi olla virheitä. Tarkista lähde.",
  );
  if (data.headlines?.length)
    $("notice").textContent +=
      " " +
      t(
        "Yle 标题按原文展示。",
        "Yle headlines are shown as published.",
        "Ylen otsikot esitetään alkuperäisinä.",
      );
  $("update-title").textContent = t(
    "简报有更新",
    "Your brief has been updated",
    "Katsaus on päivittynyt",
  );
  $("update-message").textContent = t(
    "现在刷新查看最新内容，或稍后点击页面右下角的「查看最新简报」。",
    "Refresh now or keep reading and choose “View latest brief” in the lower right later.",
    "Päivitä nyt tai jatka lukemista ja valitse myöhemmin oikeasta alakulmasta ”Näytä uusin katsaus”.",
  );
  $("later").textContent = t("稍后再看", "Later", "Myöhemmin");
  $("apply-update").textContent = t("立即更新", "Refresh now", "Päivitä nyt");
  connectionStatus();
  for (const channel of profile.order) {
    const b = el($("tabs"), "button", channelLabel(channel));
    if (channel === "following") {
      b.id = "watched";
      updateWatchCount();
    }
    b.setAttribute(
      "aria-pressed",
      String(!query && !savedOnly && current === channel),
    );
    b.onclick = () => {
      current = channel;
      if (["life", "following"].includes(channel)) {
        day = "";
        minimum = 0;
        unreadOnly = false;
      }
      resetFilters();
      render();
    };
  }
  const stories = findStories(reports);
  const news = $("news");
  const tools = $("tools");
  const unread = el(tools, "button");
  unread.id = "unread";
  unread.onclick = () => {
    unreadOnly = !unreadOnly;
    render();
  };
  const filter = el(
    tools,
    "button",
    t("只看重点", "Top stories", "Tärkeimmät") + " ≥ 70",
  );
  filter.setAttribute("aria-pressed", String(minimum > 0));
  filter.onclick = () => {
    minimum = minimum ? 0 : 70;
    render();
  };
  if (!query && !savedOnly && !special) {
    const subscriptions = el(tools, "details", null, "subscriptions");
    el(
      subscriptions,
      "summary",
      t("订阅 RSS", "Subscribe via RSS", "Tilaa RSS"),
    );
    const menu = el(subscriptions, "div");
    for (const report of reports) {
      const locale = report.languages.includes(lang) ? lang : "en";
      const a = el(
        menu,
        "a",
        channelLabel(report.channel) + " · " + locale.toUpperCase(),
      );
      a.href =
        (location.protocol === "file:"
          ? "./"
          : "https://sisumind.org/sisu-brief/") +
        report.channel +
        "-" +
        locale +
        ".xml";
    }
  }
  save();
  if (special && !browsing) {
    showViewIntro(news, current);
    if (
      current === "following" &&
      !profile.topics.length &&
      !profile.follow.length &&
      !Watches.size()
    ) {
      el(
        news,
        "p",
        t(
          "请先选择主题或填写关注词。",
          "Choose topics or keywords to get started.",
          "Valitse ensin aiheet tai avainsanat.",
        ),
        "note",
      );
      eligible = [];
      updateUnreadCount();
      return;
    }
  }
  if (minimum && stories.length && !stories.some((s) => s.score >= minimum))
    el(
      news,
      "p",
      t("没有符合条件的摘要", "No stories at this threshold", "Ei osumia"),
      "note",
    );
  if (
    !stories.length &&
    (browsing ||
      (!special &&
        !profile.mute.length &&
        !reports.some((r) => r.items.length)))
  )
    el(
      news,
      "p",
      browsing
        ? t("没有匹配的简报。", "No matching stories.", "Ei osumia.")
        : t(
            "最近 24 小时暂无新消息，可按日期查看往期简报。",
            "No recent news. Select a date to browse earlier stories.",
            "Ei uusia uutisia. Valitse aiempi päivä.",
          ),
      "panel",
    );
  const timeline = stories.filter((s) => s.score >= minimum);
  if (!browsing && !minimum) {
    const covered = new Set(
      reports
        .flatMap((r) => r.digest?.stories || [])
        .flatMap((s) => s.references.map((r) => r.url)),
    );
    for (const report of reports)
      for (const item of report.items)
        if (
          !item.references.some((ref) => covered.has(ref.url)) &&
          matchesView({ ...item, channel: report.channel }, current)
        )
          timeline.push({ ...item, channel: report.channel });
  }
  if (
    minimum &&
    !timeline.length &&
    !stories.length &&
    !browsing &&
    reports.some((r) => r.items.length)
  )
    el(
      news,
      "p",
      t("暂无重点摘要", "No top stories", "Ei tärkeimpiä uutisia"),
      "note",
    );
  if (
    !browsing &&
    !minimum &&
    !timeline.length &&
    (special || profile.mute.length)
  )
    el(
      news,
      "p",
      t(
        "近 24 小时没有匹配的简报。",
        "No matching stories in the last 24 hours.",
        "Ei vastaavia uutisia viimeisen vuorokauden aikana.",
      ),
      "note",
    );
  eligible = timeline.sort(newest);
  updateUnreadCount();
  const visible = unreadOnly ? eligible.filter((s) => !isRead(s)) : eligible;
  if (unreadOnly && eligible.length && !visible.length)
    el(
      news,
      "p",
      t(
        "这里的消息已全部读完。",
        "You’re all caught up.",
        "Kaikki uutiset on luettu.",
      ),
      "note",
    );
  if (!browsing && !minimum && !unreadOnly && !special)
    highlights(news, visible);
  for (const story of visible) {
    if (!story.text) {
      const row = el(news, "div", null, "panel original");
      const meta = el(row, "div", null, "meta");
      el(meta, "time", stamp(story.published_utc)).dateTime =
        story.published_utc;
      el(meta, "span", channelLabel(story.channel));
      el(meta, "span", t("仅原文", "Link only", "Vain linkki"));
      followBadge(meta, story);
      sourceLine(row, story.references);
      mark(row, story);
      continue;
    }
    const text = story.text[lang] || story.text.en;
    const article = el(news, "article");
    star(article, story);
    article.dataset.generatedBy = "AI";
    const meta = el(article, "div", null, "meta");
    el(meta, "time", stamp(story.published_utc)).dateTime = story.published_utc;
    el(
      meta,
      "span",
      channelLabel(story.channel) + (story.text[lang] ? "" : " · EN"),
    );
    if (story.revised) el(meta, "span", t("已修订", "Revised", "Päivitetty"));
    if (story.score >= 70) el(meta, "span", t("重点", "Top", "Tärkeä"), "tag");
    followBadge(meta, story);
    el(article, "h2", text.title || text.summary);
    const body = el(article, "p", null, "digest");
    const legacy = !text.title && text.analysis;
    el(
      body,
      "b",
      legacy
        ? t("AI 解读", "AI analysis", "Tekoälyn arvio")
        : t("AI 摘要", "AI summary", "Tekoälytiivistelmä"),
    );
    body.append(legacy ? text.analysis : text.summary);
    sourceLine(article, story.references);
    mark(article, story);
    if (story.text.fi) study(article, story);
  }
  if (browsing) {
    el(
      $("side"),
      "p",
      visible.length + " " + t("条摘要", "stories", "uutista"),
      "panel",
    );
    return;
  }
  if (unreadOnly) return;
  if (!minimum) officialPanels(news, reports);
  if (special && !data.official && !minimum)
    el(
      news,
      "p",
      t(
        "公共服务公告和路况仅在线提供。",
        "Public notices and roadworks are online only.",
        "Tiedotteet ja tietyöt näkyvät vain verkossa.",
      ),
      "note",
    );
  const side = $("side");
  if (
    current !== "life" &&
    data.headlines?.length &&
    reports.some((r) => r.channel === "finland")
  ) {
    const box = el(side, "details", null, "headlines");
    box.open = true;
    el(box, "summary", t("Yle 原文标题", "Yle headlines", "Ylen otsikot"));
    const items = data.headlines.filter(
      (r) =>
        matchesView(r, current) &&
        (lang === "zh" || (lang === "en") === (r.source === "Yle News")),
    );
    if (!items.length) box.remove();
    for (const r of items.slice(0, 5)) {
      const row = el(box, "div", null, "headline");
      el(row, "small", stamp(r.published_utc) + " · " + r.source);
      const link = el(row, "a", r.title);
      link.href = r.url;
      link.lang = r.source === "Yle News" ? "en" : "fi";
      link.target = "_blank";
      link.rel = "noopener noreferrer";
    }
  }
  if (special) return;
  if (reports.some((r) => r.channel === "economy") && data.metrics)
    charts(side);
  const panel = el(side, "div", null, "panel");
  el(panel, "h3", t("订阅源状态", "Source health", "Lähteiden tila"));
  for (const h of reports.flatMap((r) => r.health)) {
    const row = el(panel, "div", null, "row");
    if (h.fallback)
      links(row, [
        {
          source: h.source + t(" 官方新闻", " newsroom", " tiedotteet"),
          url: h.fallback,
        },
      ]);
    else el(row, "span", h.source);
    el(
      row,
      "small",
      h.status === "ok"
        ? "✓  " + h.recent
        : h.status === "stale"
          ? t("久未更新", "Stale", "Vanhentunut")
          : ["blocked", "cooldown"].includes(h.status)
            ? t("RSS 受限", "RSS limited", "RSS rajoitettu")
            : t("暂不可用", "Unavailable", "Ei saatavilla"),
    );
  }
  if (data.official)
    links(el(panel, "div", null, "sources"), [
      {
        source: t("本次采集报告", "Quality report", "Laaturaportti"),
        url: new URL("./quality.json", location.href).href,
      },
    ]);
}
document.addEventListener("click", (event) => {
  const menu = document.querySelector(".subscriptions[open]");
  if (menu && !menu.contains(event.target)) menu.open = false;
});
$("language").onchange = (e) => {
  lang = e.target.value;
  render();
};
resume();
window.addEventListener("hashchange", pageRoute);
if (location.hash === "#settings") pageRoute();
function charts(side) {
  const panel = el(side, "div", null, "panel");
  el(panel, "h3", t("经济指标", "Indicators", "Talousluvut"));
  for (const s of data.metrics.series) {
    const points = s.points,
      last = points.at(-1),
      prev = points.at(-2);
    const values = points.map((p) => p[1]),
      min = Math.min(...values),
      range = Math.max(...values) - min || 1;
    const line = el(panel, "div", null, "row");
    el(line, "b", s.name);
    el(line, "b", last[1].toLocaleString(lang, { maximumFractionDigits: 5 }));
    const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
    svg.setAttribute("viewBox", "0 0 300 66");
    svg.setAttribute("aria-hidden", "true");
    const path = document.createElementNS(svg.namespaceURI, "polyline");
    path.setAttribute(
      "points",
      values
        .map((v, i) =>
          [
            3 + (294 * i) / (values.length - 1),
            62 - (58 * (v - min)) / range,
          ].join(","),
        )
        .join(" "),
    );
    path.setAttribute("stroke", "#158067");
    path.setAttribute("stroke-width", "2.5");
    path.setAttribute("fill", "none");
    svg.append(path);
    panel.append(svg);
    const label = el(
      panel,
      "small",
      last[0] +
        " · " +
        t("较上次观测", "vs previous observation", "muutos") +
        " " +
        ((last[1] / prev[1] - 1) * 100).toFixed(2) +
        "% · ",
    );
    links(label, [
      { source: s.name.startsWith("EUR") ? "ECB" : "BLS", url: s.url },
    ]);
    if (s.fetched)
      el(
        panel,
        "div",
        t("获取于", "Fetched", "Haettu") + " " + stamp(s.fetched),
        "note-time",
      );
    const table = el(panel, "details");
    el(table, "summary", t("历史观测", "Observations", "Havainnot"));
    for (const [date, n] of [...points].reverse())
      el(table, "div", date + " · " + n, "row");
  }
  if (data.metrics.series.length < 3)
    el(
      panel,
      "p",
      t("部分数据暂不可用", "Some data unavailable", "Tietoja puuttuu"),
    );
  el(
    panel,
    "small",
    t("上次检查", "Last checked", "Tarkistettu") +
      " " +
      stamp(data.metrics.checked) +
      " UTC+8",
  );
}
function study(parent, story) {
  const box = el(parent, "details", null, "study");
  el(box, "summary", t("芬兰语跟读", "Practise Finnish", "Harjoittele suomea"));
  const sentence = story.text.fi.summary;
  el(box, "p", sentence).lang = "fi";
  if ("speechSynthesis" in window) {
    const play = el(
      box,
      "button",
      t("慢速朗读", "Read slowly", "Lue hitaasti"),
    );
    play.onclick = () => {
      speechSynthesis.cancel();
      const u = new SpeechSynthesisUtterance(sentence);
      u.lang = "fi-FI";
      u.rate = 0.78;
      u.onerror = () => {
        play.textContent = t(
          "未能朗读，请检查芬兰语语音",
          "Check Finnish voice settings",
          "Tarkista puheasetukset",
        );
      };
      speechSynthesis.speak(u);
    };
  }
  const gloss = el(box, "details");
  el(gloss, "summary", t("查看译文", "Translation", "Käännös"));
  for (const l of ["zh", "en"]) el(gloss, "p", story.text[l].summary).lang = l;
  for (const [fi, zh, level] of story.words || []) {
    const row = el(box, "div", null, "row");
    el(row, "b", fi + " · " + level);
    el(row, "span", zh);
  }
  links(box, [
    {
      url: "https://sisumind.github.io/finnish-learn/",
      source: "Finnish Learn",
    },
  ]);
}
if (data.wordLicense) {
  const info = el(document.querySelector("footer"), "details");
  el(info, "summary", "Finnish Learn · MIT");
  el(info, "p", data.wordLicense);
}

// Keep the offline copy self-contained. Never interrupt reading or a search.
if (["http:", "https:"].includes(location.protocol)) {
  $("later").onclick = () => $("update").close();
  $("apply-update").onclick = $("refresh").onclick = () => {
    if (navigator.onLine) {
      savePosition();
      location.reload();
    }
  };
  if ("serviceWorker" in navigator && window.isSecureContext)
    navigator.serviceWorker
      .register("./sw.js", { scope: "./" })
      .catch(() => console.warn("Offline reading unavailable"));
  window.addEventListener("beforeinstallprompt", (event) => {
    event.preventDefault();
    $("install").hidden = false;
    $("install").onclick = async () => {
      $("install").hidden = true;
      await event.prompt();
    };
  });
  window.addEventListener("appinstalled", () => {
    $("install").hidden = true;
  });
  window.addEventListener("offline", connectionStatus);
  window.addEventListener("online", () => {
    connectionStatus();
    checkEdition();
  });
  let lastCheck = Date.parse(data.reports[0].end_utc);
  async function checkEdition() {
    if (document.hidden || !navigator.onLine) return;
    try {
      const response = await fetch("version.json", { cache: "no-store" });
      if (!response.ok) return;
      const version = await response.json();
      const checked = Date.parse(version.end_utc);
      if (
        document.hidden ||
        !navigator.onLine ||
        !(checked > lastCheck) ||
        !/^[a-f0-9]{64}$/.test(version.content_id)
      )
        return;
      lastCheck = checked;
      pendingEdition =
        version.content_id === data.content_id ? null : version.content_id;
      pendingIndex = pendingEdition ? version.index : null;
      showChanges();
      connectionStatus();
      const dialog = $("update");
      if (!pendingEdition) {
        if (dialog.open) dialog.close();
        return;
      }
      if (!$("settings-page").hidden || notified.has(pendingEdition)) return;
      notified.add(pendingEdition);
      if (!dialog.open) dialog.showModal();
    } catch {} // The embedded edition is available without a connection.
  }
  checkEdition();
  setInterval(checkEdition, 15 * 60 * 1000);
  document.addEventListener("visibilitychange", checkEdition);
}
