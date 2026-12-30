// Saved watches contain only opaque keys and the last acknowledged version.
const Watches = (() => {
  const key = "sisu-watches-1";
  let list = new Map();
  try {
    list = new Map(JSON.parse(localStorage.getItem(key) || "[]"));
  } catch {}
  function update(id, stamp) {
    const next = new Map(list);
    if (stamp) next.set(id, stamp);
    else next.delete(id);
    try {
      localStorage.setItem(key, JSON.stringify([...next]));
      list = next;
      return true;
    } catch {
      return false;
    }
  }
  return {
    has: (id) => list.has(id),
    size: () => list.size,
    clear() {
      try {
        localStorage.removeItem(key);
        list.clear();
        return true;
      } catch {
        return false;
      }
    },
    update,
    changed: (id, stamp) =>
      Boolean(stamp && list.has(id) && list.get(id) !== stamp),
    count: (index) =>
      Object.entries(index?.events || {}).filter(
        ([id, value]) => list.has(id) && list.get(id) !== value,
      ).length,
  };
})();

function eventTitle(key) {
  return key === "tax2027"
    ? t(
        "2027 年芬兰税卡有效起日",
        "2027 Finnish tax cards",
        "Vuoden 2027 verokortit",
      )
    : t(
        "2027 年芬兰学生福利改革",
        "2027 student benefits reform",
        "Opintotuen uudistus 2027",
      );
}
function eventPhase(stage) {
  return (
    {
      proposal: t("提案", "Proposal", "Ehdotus"),
      passed: t("议会已通过", "Passed by Parliament", "Eduskunta hyväksynyt"),
      scheduled: t("公告称将生效", "Scheduled", "Tulossa voimaan"),
      effective: t(
        "公告称已生效",
        "In force at publication",
        "Voimassa julkaistaessa",
      ),
      valid: t("有效期开始", "Valid from", "Voimassa alkaen"),
      break: t("服务暂停", "Service interruption", "Käyttökatko"),
    }[stage] || t("未标明", "Unspecified", "Ei ilmoitettu")
  );
}
function helsinkiDays(date, now = new Date()) {
  const today = new Intl.DateTimeFormat("sv-SE", {
    timeZone: "Europe/Helsinki",
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
  }).format(now);
  return (
    (Date.parse(date + "T00:00:00Z") - Date.parse(today + "T00:00:00Z")) /
    86400000
  );
}
function refreshCountdowns() {
  for (const node of document.querySelectorAll("[data-deadline]")) {
    const days = helsinkiDays(node.dataset.deadline);
    node.hidden = !(days >= 0);
    node.textContent =
      days === 0
        ? t("芬兰当地今天", "Today in Finland", "Tänään Suomessa")
        : t("还有 " + days + " 天", days + " d left", days + " pv jäljellä");
  }
}
function deadline(parent, date) {
  el(parent, "span", null, "deadline").dataset.deadline = date;
}
function followEvent(parent, item) {
  if (!item.tracking) return;
  const row = el(parent, "div", null, "watch-line");
  function draw() {
    row.replaceChildren();
    const active = Watches.has(item.tracking);
    const changed = Watches.changed(item.tracking, item.stamp);
    if (!item.stamp && !active) return;
    function set(value) {
      if (!Watches.update(item.tracking, value)) {
        el(
          row,
          "small",
          t("无法保存关注", "Cannot save", "Tallennus epäonnistui"),
        );
        return;
      }
      if (!value && current === "following") {
        render();
        return;
      }
      draw();
      updateWatchCount();
      showChanges();
    }
    const toggle = el(
      row,
      "button",
      active
        ? t("✓ 已追踪", "✓ Tracking", "✓ Seurataan")
        : t("＋ 追踪更新", "＋ Track updates", "＋ Seuraa"),
      "watch",
    );
    toggle.setAttribute("aria-pressed", String(active));
    toggle.onclick = () => set(active ? null : item.stamp);
    if (changed) {
      const button = el(
        row,
        "button",
        t("有更新 · 标为已阅", "Updated · Mark seen", "Päivitetty · Kuittaa"),
        "seen-event",
      );
      button.onclick = () => set(item.stamp);
    }
  }
  draw();
}
function updateWatchCount() {
  const count = Watches.count(data.index);
  const b = $("watched");
  if (b)
    b.textContent = channelLabel("following") + (count ? " · " + count : "");
}
function eventDate(fact) {
  return (
    (fact.stage === "proposal"
      ? t("拟生效", "Proposed start", "Ehdotettu alkamispäivä")
      : fact.stage === "passed"
        ? t(
            "多数条款预计生效",
            "Most provisions scheduled",
            "Useimmat muutokset suunniteltu",
          )
        : eventPhase("valid")) +
    " · " +
    fact.date
  );
}
function factLabel(fact) {
  const other = fact.other?.length ? " · " + fact.other.join(" / ") : "";
  return (
    (fact.source.startsWith("vero") ? "Vero" : "Kela") +
    " · " +
    fact.published +
    " · " +
    (fact.stage === "valid" ? "" : eventPhase(fact.stage) + " · ") +
    eventDate(fact) +
    other
  );
}
function revisionFields(value) {
  if (value.evidence) return value.evidence.map(factLabel).join(" · ");
  return (
    [
      value.stage && eventPhase(value.stage),
      ...(value.dates || []).map(
        ([kind, ...days]) => eventPhase(kind) + " " + days.join(" – "),
      ),
    ]
      .filter(Boolean)
      .join(" · ") || eventPhase(null)
  );
}
function revisionList(parent, item) {
  if (!item.history?.length) return;
  const box = el(parent, "details", null, "revision-log");
  el(
    box,
    "summary",
    t("修订记录", "Revision history", "Muutoshistoria") +
      " · " +
      item.history.length,
  );
  for (const h of [...item.history].reverse()) {
    const entry = el(box, "div", null, "milestone");
    el(
      entry,
      "small",
      t("检测于", "Detected", "Havaittu") + " " + stamp(h.at) + " UTC+8",
    );
    if (JSON.stringify(h.before) === JSON.stringify(h.after)) {
      el(
        entry,
        "div",
        t(
          "文字有变化，提取的日期和阶段未变。",
          "Wording changed. Dates and stage unchanged.",
          "Teksti muuttui. Päivät ja vaihe ennallaan.",
        ),
      );
    } else {
      el(
        entry,
        "div",
        t("此前", "Before", "Ennen") + " · " + revisionFields(h.before),
      );
      el(
        entry,
        "strong",
        t("此后", "After", "Nyt") + " · " + revisionFields(h.after),
      );
    }
  }
}
function policyEvents(parent, events, expiry) {
  const items = events.filter((item) => {
    const title =
      item.event === "tax2027"
        ? "芬兰 2027 税卡 2027 tax cards verokortit Vero Kela"
        : "2027 年芬兰学生福利改革 2027 student benefits reform opintotuki Kela";
    return matchesView({ ...item, title }, current);
  });
  if (!items.length) return;
  const block = el(parent, "section", null, "panel events");
  block.dataset.expiry = expiry;
  el(block, "h2", t("政策追踪", "Policy tracker", "Päätösten seuranta"));
  el(
    block,
    "small",
    t(
      "按官方资料核对，倒计时采用芬兰日期。具体条款请查原文。",
      "Dates use Finnish time. Check the linked sources for details.",
      "Päivät Suomen ajassa. Tarkista ehdot lähteistä.",
    ),
  );
  for (const item of items) {
    const card = el(block, "div", null, "event");
    card.dataset.anchor = item.tracking;
    el(card, "h3", eventTitle(item.event));
    const labels = {
      agree: t(
        "Kela 与 Vero 的起始日一致",
        "Kela and Vero give the same start date",
        "Kela ja Vero ilmoittavat saman alkamispäivän",
      ),
      progress: t(
        "Kela 两次公告 · 同一机构",
        "Two notices from Kela",
        "Kaksi Kelan tiedotetta",
      ),
      conflict: t(
        "来源日期不一致，请核对原文",
        "Dates disagree. Check both sources.",
        "Päivät eroavat. Tarkista lähteet.",
      ),
      unavailable: t(
        "资料未核全，请查原文",
        "Incomplete check. See sources.",
        "Tietoja puuttuu. Tarkista lähteet.",
      ),
    };
    el(
      card,
      "small",
      labels[item.check],
      ["agree", "progress"].includes(item.check) ? "verified" : "revision",
    );
    const lead = item.evidence.find(
      (x) => x.stage === "passed" || x.stage === "valid",
    );
    if (lead && ["agree", "progress"].includes(item.check)) {
      const line = el(card, "div", null, "event-date");
      el(
        line,
        "b",
        (lead.stage === "passed"
          ? t(
              "多数条款预计生效",
              "Most provisions scheduled",
              "Useimmat muutokset suunniteltu",
            )
          : eventPhase("valid")) +
          " · " +
          lead.date,
      );
      deadline(line, lead.date);
      if (lead.other) {
        el(
          card,
          "small",
          t("助学金监护人补助", "Provider supplement", "Huoltajakorotus") +
            " · " +
            lead.other[0],
        );
        el(
          card,
          "small",
          t("利息补助", "Interest assistance", "Korkoavustus") +
            " · " +
            lead.other[1],
        );
      }
    }
    const detail = el(card, "details", null, "timeline");
    el(
      detail,
      "summary",
      t("事件时间线与出处", "Timeline and sources", "Aikajana ja lähteet"),
    );
    for (const fact of item.evidence) {
      const entry = el(detail, "div", null, "milestone");
      const name = fact.source.startsWith("vero") ? "Vero" : "Kela";
      el(
        entry,
        "small",
        fact.published +
          " · " +
          (name === "Vero"
            ? t("指南更新", "Guide updated", "Ohje päivitetty")
            : t("公告发布", "Notice published", "Tiedote julkaistu")),
      );
      el(
        entry,
        "div",
        (fact.stage === "valid" ? "" : eventPhase(fact.stage) + " · ") +
          eventDate(fact),
      );
      links(entry, [{ source: name, url: item.links[fact.source] }]);
    }
    for (const [name, url] of Object.entries(item.links))
      if (!item.evidence.some((x) => x.source === name))
        links(detail, [
          { source: name.startsWith("vero") ? "Vero" : "Kela", url },
        ]);
    revisionList(card, item);
    followEvent(card, item);
  }
}
