// Pure matching and import validation. These helpers never fetch or store news.
const Reading = (() => {
  const topics = {
    migration: [
      "居留与移民",
      "Immigration",
      "Maahanmuutto",
      /居留|移民|入籍|签证|难民|immigra|residence permit|citizenship|asylum|\bmigri\b|oleskelul|maahanmuut|kansalaisuu|turvapaik/,
    ],
    taxes: [
      "税务",
      "Taxes",
      "Verotus",
      /税|\btax(?:es|ation|payer[s]?|able)?\b|\bvero/,
    ],
    study: [
      "教育与升学",
      "Education",
      "Koulutus",
      /学生|教育|入学|招生|学校|大学|留学|student|education|school|university|admission|opiskel|opinto|koulut|koulu|yliopisto/,
    ],
    benefits: [
      "住房与福利",
      "Housing & benefits",
      "Asuminen ja tuet",
      /住房|房租|福利|补贴|津贴|社会保障|养老金|\bkela\b|benefit|social security|housing|pension|allowance|asumis|eläk|etuus|sosiaaliturva/,
    ],
    work: [
      "就业与工作",
      "Employment",
      "Työelämä",
      /就业|失业|求职|招聘|雇主|工资|薪资|employment|employer|labour market|\bjobs?\b|wages?|työlli|työttöm|työpaik|työnanta|palkka/,
    ],
    local: [
      "交通与城市",
      "Transport & cities",
      "Liikenne ja kaupungit",
      /交通|道路|公交|铁路|市政|库奥皮奥|赫尔辛基|traffic|transport|roadwork|railway|helsin|kuopio|liikenne|tietyö/,
    ],
    services: [
      "公共服务",
      "Public services",
      "Julkiset palvelut",
      /公共服务|政务|医疗|健康|社会服务|suomi\.fi|\bsuomi\b|public service|health|terveys|palvelu/,
    ],
    economy: [
      "经济与物价",
      "Economy & prices",
      "Talous ja hinnat",
      /经济|物价|通胀|利率|货币|汇率|生产总值|产出|econom|inflation|interest rate|price|\bgdp\b|talou|inflaatio|hinta|korko/,
    ],
  };
  const normalize = (s) => s.normalize("NFKC").toLowerCase().trim();
  function words(list) {
    if (
      !Array.isArray(list) ||
      list.length > 30 ||
      !list.every(
        (x) =>
          typeof x === "string" &&
          x.trim() &&
          x.length <= 40 &&
          !/[\x00-\x1f,，;；]/.test(x.normalize("NFKC")),
      )
    )
      throw Error("keywords");
    return [...new Map(list.map((x) => [normalize(x), x.trim()])).values()];
  }
  function selection(list, keys) {
    if (
      !Array.isArray(list) ||
      new Set(list).size !== list.length ||
      !list.every((k) => keys.includes(k))
    )
      throw Error("selection");
    return [...list];
  }
  function validate(input, channels) {
    if (input?.schema !== 1) throw Error("schema");
    const order = selection(input.order, channels);
    return {
      schema: 1,
      order: [...order, ...channels.filter((k) => !order.includes(k))],
      topics: selection(input.topics, Object.keys(topics)),
      follow: words(input.follow),
      mute: words(input.mute),
    };
  }
  function defaults(channels) {
    return validate(
      { schema: 1, order: [], topics: [], follow: [], mute: [] },
      channels,
    );
  }
  function classify(item, profile) {
    const text = normalize(
      [
        item.title,
        item.place,
        item.source,
        ...(item.references || []).map((r) => r.source),
        ...Object.values(item.text || {}).flatMap((v) => Object.values(v)),
      ]
        .filter(Boolean)
        .join("\n"),
    );
    const tags = Object.keys(topics).filter(
      (k) =>
        topics[k][3].test(text) ||
        (k === "economy" && item.channel === "economy") ||
        (k === "local" && item.channel === "kuopio"),
    );
    const matches = (word) => text.includes(normalize(word));
    return {
      tags,
      hidden: profile.mute.some(matches),
      keyword: profile.follow.find(matches),
      topic: profile.topics.find((k) => tags.includes(k)),
    };
  }
  return { topics, validate, defaults, classify, words };
})();

function topicLabel(id) {
  return t(...Reading.topics[id].slice(0, 3));
}
function reason(match) {
  return match.keyword || (match.topic && topicLabel(match.topic));
}
function followBadge(parent, item) {
  const label = reason(Reading.classify(item, profile));
  if (label)
    el(
      parent,
      "span",
      t("关注", "Following", "Seurannassa") + " · " + label,
      "match",
    );
}
function matchesView(item, view) {
  const match = Reading.classify(item, profile);
  if (match.hidden) return false;
  if (view === "following")
    return Boolean(
      match.keyword ||
      match.topic ||
      (item.tracking && Watches.has(item.tracking)),
    );
  if (view === "life")
    return Boolean(
      item.event ||
      item.source ||
      item.place ||
      match.tags.some((k) => k !== "economy"),
    );
  return true;
}
function settingsPage() {
  const page = $("settings-page");
  page.replaceChildren();
  let draft = structuredClone(profile);
  const heading = el(
    page,
    "h1",
    t("阅读设置", "Reading settings", "Lukuasetukset"),
  );
  heading.tabIndex = -1;
  el(
    page,
    "p",
    t(
      "偏好仅保存在此浏览器。选择主题或填写关键词后，前往「我的关注」查看匹配内容。",
      "Preferences stay in this browser. Open Following to see matches for your topics or keywords.",
      "Asetukset tallennetaan selaimeen. Seuranta näyttää valitsemiasi aiheita tai sanoja vastaavat uutiset.",
    ),
    "hint",
  );
  const fields = el(page, "div", null, "settings-grid");
  function section(title) {
    const box = el(fields, "section", null, "panel");
    el(box, "h2", title);
    return box;
  }
  const interests = section(t("关注主题", "Topics", "Aiheet"));
  const chips = el(interests, "div", null, "chips");
  const keywords = section(t("关键词", "Keywords", "Avainsanat"));
  function input(id, label) {
    const l = el(keywords, "label", label);
    l.htmlFor = id;
    const box = el(keywords, "textarea");
    box.id = id;
    box.rows = 2;
    box.maxLength = 1500;
    return box;
  }
  const follow = input("follow", t("关注词", "Follow", "Seuraa"));
  const mute = input("mute", t("屏蔽词", "Mute", "Piilota"));
  el(
    keywords,
    "small",
    t(
      "用逗号或换行分隔。每栏最多 30 个词，每词最多 40 个字符。屏蔽优先，收藏仍可查看。",
      "Separate with commas or new lines. Up to 30 per list, 40 characters each. Mute takes priority. Saved items remain accessible.",
      "Erota pilkulla tai rivinvaihdolla. Enintään 30 sanaa, 40 merkkiä kussakin. Piilotus on ensisijainen. Tallennetut säilyvät.",
    ),
  );
  const order = section(t("频道顺序", "Channel order", "Kanavajärjestys"));
  const list = el(order, "div");
  const backup = section(t("备份与迁移", "Backup & transfer", "Varmuuskopio"));
  el(
    backup,
    "p",
    t(
      "文件包含主题、关键词和频道顺序，不含已读记录和收藏。导入后请检查并保存。",
      "Includes topics, keywords and channel order. Excludes reading history and saved stories. Review and save after importing.",
      "Tiedosto sisältää aiheet, avainsanat ja kanavajärjestyksen. Lukuhistoria ja tallennetut eivät sisälly. Tarkista ja tallenna tuonnin jälkeen.",
    ),
    "hint",
  );
  const actions = el(backup, "div", null, "settings-actions");
  const status = el(page, "p", null, "settings-status");
  status.setAttribute("role", "status");
  function drawList() {
    list.replaceChildren();
    draft.order.forEach((id, i) => {
      const row = el(list, "div", null, "order-item");
      el(row, "span", channelLabel(id));
      for (const step of [-1, 1]) {
        const b = el(row, "button", step < 0 ? "↑" : "↓");
        b.setAttribute(
          "aria-label",
          channelLabel(id) +
            " " +
            (step < 0
              ? t("上移", "Move up", "Siirrä ylös")
              : t("下移", "Move down", "Siirrä alas")),
        );
        b.disabled = !draft.order[i + step];
        b.onclick = () => {
          draft.order.splice(i, 1);
          draft.order.splice(i + step, 0, id);
          drawList();
          const controls = list.children[i + step].querySelectorAll("button");
          const wanted = controls[step < 0 ? 0 : 1];
          (wanted.disabled
            ? list.children[i + step].querySelector("button:not(:disabled)")
            : wanted
          ).focus();
        };
      }
    });
  }
  function fill(value) {
    draft = value;
    chips.replaceChildren();
    for (const key of Object.keys(Reading.topics)) {
      const b = el(chips, "button", topicLabel(key));
      b.dataset.topic = key;
      b.setAttribute("aria-pressed", String(draft.topics.includes(key)));
      b.onclick = () => {
        if (draft.topics.includes(key))
          draft.topics = draft.topics.filter((x) => x !== key);
        else draft.topics.push(key);
        b.setAttribute("aria-pressed", String(draft.topics.includes(key)));
      };
    }
    follow.value = draft.follow.join(", ");
    mute.value = draft.mute.join(", ");
    drawList();
  }
  function readDraft() {
    const split = (box) =>
      box.value
        .split(/[,，;；\n]/)
        .map((x) => x.trim())
        .filter(Boolean);
    try {
      return Reading.validate(
        { ...draft, follow: split(follow), mute: split(mute) },
        channels,
      );
    } catch {
      status.textContent = t(
        "关键词超出限制，请检查数量和长度。",
        "Check keyword length and count.",
        "Tarkista avainsanojen määrä ja pituus.",
      );
      status.scrollIntoView({ block: "center" });
    }
  }
  const file = el(backup, "input");
  file.type = "file";
  file.accept = ".json,application/json";
  file.hidden = true;
  el(actions, "button", t("导入", "Import", "Tuo")).onclick = () =>
    file.click();
  file.onchange = async () => {
    const f = file.files[0];
    if (!f) return;
    try {
      if (f.size > 32768) throw Error("size");
      const parsed = Reading.validate(JSON.parse(await f.text()), channels);
      fill(parsed);
      status.textContent = t(
        "已载入预览，保存后生效。",
        "Preview loaded. Save to apply.",
        "Esikatselu ladattu. Tallenna muutokset.",
      );
    } catch {
      status.textContent = t(
        "文件格式或内容无效，设置未更改。",
        "Invalid file. Settings unchanged.",
        "Virheellinen tiedosto. Asetuksia ei muutettu.",
      );
    }
    file.value = "";
  };
  el(actions, "button", t("导出", "Export", "Vie")).onclick = () => {
    const value = readDraft();
    if (!value) return;
    const a = document.createElement("a");
    a.href = URL.createObjectURL(
      new Blob([JSON.stringify(value, null, 2)], { type: "application/json" }),
    );
    a.download = "sisu-brief-preferences.json";
    a.click();
    setTimeout(() => URL.revokeObjectURL(a.href), 30000);
  };
  el(actions, "button", t("恢复默认", "Reset defaults", "Oletukset")).onclick =
    () => {
      fill(Reading.defaults(channels));
      status.textContent = t(
        "保存后恢复默认。",
        "Save to reset.",
        "Palauta tallentamalla.",
      );
    };
  let clearWatches = false;
  if (Watches.size()) {
    const reset = el(
      backup,
      "button",
      t("清除事件追踪", "Clear event tracking", "Tyhjennä seuranta") +
        " · " +
        Watches.size(),
      "clear-watches",
    );
    reset.onclick = () => {
      clearWatches = !clearWatches;
      reset.setAttribute("aria-pressed", String(clearWatches));
      status.textContent = clearWatches
        ? t(
            "保存后将取消全部事件追踪。",
            "Saving will remove all event watches.",
            "Tallennus poistaa tapahtumaseurannan.",
          )
        : "";
    };
  }
  const bar = el(page, "div", null, "settings-actions settings-save");
  el(bar, "button", t("取消", "Cancel", "Peruuta")).onclick = closeSettings;
  const apply = el(
    bar,
    "button",
    t("保存设置", "Save settings", "Tallenna"),
    "apply",
  );
  apply.onclick = () => {
    const next = readDraft();
    if (!next) return;
    try {
      localStorage.setItem("sisu-profile", JSON.stringify(next));
    } catch {
      status.textContent = t(
        "无法保存，请检查浏览器存储权限。",
        "Storage unavailable.",
        "Tallennus ei onnistu.",
      );
      return;
    }
    if (clearWatches && !Watches.clear()) {
      status.textContent = t(
        "无法清除追踪",
        "Could not clear tracking",
        "Tyhjennys epäonnistui",
      );
      return;
    }
    profile = next;
    render();
    closeSettings();
  };
  fill(draft);
  heading.focus({ preventScroll: true });
}
function closeSettings() {
  history.replaceState(null, "", location.pathname + location.search);
  pageRoute();
}
function pageRoute() {
  const editing = location.hash === "#settings";
  $("settings-page").hidden = !editing;
  $("reader").hidden = editing;
  $("language").hidden = editing;
  $("settings").hidden = editing;
  if (editing) {
    settingsPage();
    document.title =
      t("阅读设置", "Reading settings", "Lukuasetukset") + " · Sisu Brief";
  } else {
    $("settings-page").replaceChildren();
    document.title = $("title").textContent + " · Sisu Brief";
    if (pendingEdition && navigator.onLine && !notified.has(pendingEdition)) {
      notified.add(pendingEdition);
      $("update").showModal();
    }
  }
  window.scrollTo(0, 0);
}
function showViewIntro(parent, view) {
  const box = el(parent, "div", null, "view-intro");
  el(box, "h2", channelLabel(view));
  if (view === "following") {
    el(
      box,
      "p",
      t(
        "匹配你关注的主题或关键词，按时间倒序排列。",
        "Matches your topics or keywords, newest first.",
        "Aiheisiin tai hakusanoihin sopivat uutiset uusimmasta alkaen.",
      ),
    );
    el(box, "a", t("管理关注", "Edit preferences", "Muokkaa seurantaa")).href =
      "#settings";
  } else {
    el(
      box,
      "p",
      t(
        "居留、教育、税务、福利、就业和出行。公共服务公告按原文日期单独列出。",
        "Immigration, education, taxes, benefits, work and transport. Public notices are listed separately.",
        "Maahanmuutto, koulutus, verotus, tuet, työ ja liikenne. Tiedotteet näkyvät erikseen.",
      ),
    );
  }
}
