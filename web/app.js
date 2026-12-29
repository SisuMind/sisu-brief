const $ = (id) => document.getElementById(id);
const data = JSON.parse($("issue").textContent);
let prefs = {};
try {
  prefs = JSON.parse(localStorage.getItem("sisu-brief-v1")) || {};
} catch {}
let lang = ["zh", "en", "fi"].includes(prefs.lang) ? prefs.lang : "zh";
let current = data.reports.some((r) => r.channel === prefs.channel)
  ? prefs.channel
  : data.reports[0].channel;
let minimum = prefs.minimum === 70 ? 70 : 0;
$("language").value = lang;
function save() {
  try {
    localStorage.setItem(
      "sisu-brief-v1",
      JSON.stringify({ lang, minimum, channel: current }),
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
function stamp(d) {
  return new Date(d).toLocaleString(lang, {
    dateStyle: "medium",
    timeStyle: "short",
    timeZone: "Asia/Shanghai",
  });
}
const dates = Object.keys(data.archive).sort().reverse();
let day = dates[0],
  savedOnly = false,
  query = "";
let bookmarks = {};
try {
  bookmarks = JSON.parse(localStorage.getItem("sisu-stars")) || {};
} catch {}
const keyOf = (s) => s.references[0].url + "#" + s.published_utc;
function library() {
  const date = $("day");
  date.min = dates.at(-1);
  date.max = dates[0];
  date.value = day;
  date.setAttribute("aria-label", t("选择期号", "Issue date", "Päivä"));
  $("query").placeholder = t(
    "搜索全部期刊和频道",
    "Search all editions",
    "Hae kaikista numeroista",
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
  day = dates[0];
  minimum = 0;
  resetFilters();
  render();
};
$("day").onchange = (e) => {
  if (e.target.value) {
    day = e.target.value;
    resetFilters();
    render();
  }
};
$("query").oninput = (e) => {
  query = e.target.value.trim().toLowerCase();
  render();
};
$("saved").onclick = () => {
  savedOnly = !savedOnly;
  render();
};
function findStories() {
  let all = [];
  for (const d of query ? dates : [day]) {
    for (const [channel, entries] of Object.entries(data.archive[d] || {})) {
      if (!query && channel !== current) continue;
      for (const s of entries) all.push({ ...s, channel, day: d });
    }
  }
  if (savedOnly)
    all = Object.values(bookmarks).sort((a, b) => b.day.localeCompare(a.day));
  return all.filter((s) =>
    query.split(/\s+/).every((q) =>
      JSON.stringify([s.text, s.references, s.words, channelLabel(s.channel)])
        .toLowerCase()
        .includes(q),
    ),
  );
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

function render() {
  library();
  const browsing = !!query || savedOnly || day !== dates[0];
  document.documentElement.lang = lang;
  for (const id of ["tabs", "news", "side", "tools"]) $(id).replaceChildren();
  const report = data.reports.find((r) => r.channel === current);
  $("title").textContent = t("今日早报", "Morning brief", "Aamukatsaus");
  $("date").textContent =
    (query || savedOnly ? t("跨频道", "All channels", "Kaikki aiheet") : day) +
    "  ·  UTC+8";
  for (const r of data.reports) {
    const b = el(
      $("tabs"),
      "button",
      channelLabel(r.channel) +
        "  " +
        (data.archive[day]?.[r.channel]?.length || 0),
    );
    b.setAttribute("aria-pressed", String(current === r.channel));
    b.onclick = () => {
      current = r.channel;
      resetFilters();
      render();
    };
  }
  const stories = findStories();
  const news = $("news");
  const tools = $("tools");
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
  const rssLang = report.languages.includes(lang) ? lang : "en";
  const rssLink = el(
    tools,
    "a",
    t("订阅", "Subscribe", "Tilaa") + " RSS · " + rssLang.toUpperCase(),
  );
  rssLink.href =
    "https://sisumind.github.io/sisu-brief/" + current + "-" + rssLang + ".xml";
  save();
  if (minimum && stories.length && !stories.some((s) => s.score >= minimum))
    el(
      news,
      "p",
      t("没有符合条件的摘要", "No stories at this threshold", "Ei osumia"),
      "note",
    );

  if (browsing && !stories.length)
    el(
      news,
      "p",
      t(
        "没有匹配的摘要或这天尚无早报。",
        "No matching stories or issue.",
        "Ei osumia tai numeroa.",
      ),
      "panel",
    );
  else if (!browsing && !report.items.length)
    el(
      news,
      "p",
      t(
        "本期没有可用条目，请查看来源状态。",
        "No entries. Check source status.",
        "Ei uutisia. Tarkista lähteet.",
      ),
      "panel",
    );
  else if (!browsing && (!stories.length || report.digest?.status !== "ready"))
    el(
      news,
      "p",
      t(
        "部分或全部 AI 摘要不可用，可直接阅读原文。",
        "Some AI summaries are unavailable. Open the original sources below.",
        "Osa tiivistelmistä puuttuu. Lue alkuperäiset lähteet.",
      ),
      "note",
    );
  for (const story of stories.filter((s) => s.score >= minimum)) {
    const text = story.text[lang] || story.text.en;
    const article = el(news, "article");
    star(article, story);
    if (browsing)
      el(
        article,
        "small",
        channelLabel(story.channel) + " · " + story.day + " ",
      );
    if (story.revised)
      el(article, "small", t("已修订", "Revised", "Päivitetty"));
    el(
      article,
      "div",
      stamp(story.published_utc) +
        "  ·  " +
        t("重要度", "Impact", "Merkitys") +
        " " +
        story.score +
        "/100" +
        (story.text[lang] ? "" : " · EN"),
      "meta",
    );
    el(article, "h2", text.summary);
    el(
      article,
      "p",
      t("AI 解读", "AI analysis", "Tekoälyn arvio") + " · " + text.analysis,
      "note",
    );
    links(article, story.references);
    if (story.text.fi) study(article, story);
  }
  if (browsing) {
    el(
      $("side"),
      "p",
      stories.filter((s) => s.score >= minimum).length +
        " " +
        t("条摘要", "stories", "uutista"),
      "panel",
    );
    return;
  }
  const list = el(news, "details");
  list.open = !stories.length;
  el(
    list,
    "summary",
    t("全部原文", "All sources", "Kaikki uutiset") +
      " · " +
      report.items.length,
  );
  for (const i of report.items) {
    const row = el(list, "div", null, "row");
    links(row, i.references);
    el(row, "small", stamp(i.published_utc));
  }
  const side = $("side");
  if (current === "economy" && data.metrics) charts(side);
  const panel = el(side, "div", null, "panel");
  el(panel, "h3", t("订阅源状态", "Source health", "Lähteiden tila"));
  for (const h of report.health) {
    const row = el(panel, "div", null, "row");
    el(row, "span", h.source);
    el(row, "small", h.status === "ok" ? "✓  " + h.recent : h.status);
  }
  el(
    side,
    "p",
    t(
      "AI 摘要可能有误。请核对原文，尤其是数字和政策生效日期。",
      "AI summaries can be wrong. Check figures and dates against the originals.",
      "Tarkista luvut ja päivämäärät alkuperäisistä lähteistä.",
    ),
    "note",
  );
}
$("language").onchange = (e) => {
  lang = e.target.value;
  render();
};
render();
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
    t("构建时获取", "Fetched", "Haettu") +
      " " +
      stamp(data.metrics.fetched) +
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
