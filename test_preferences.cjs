const test = require("node:test");
const assert = require("node:assert/strict");
const source = require("node:fs").readFileSync("web/preferences.js", "utf8");
const api = require("node:vm").runInNewContext(
  source + "\n;({Reading,matchesView, set(value){profile=value}})",
);
const { Reading } = api;
const channels = ["all", "following", "finland", "life", "kuopio", "economy"];
const sample = Reading.defaults(channels);
test("Default profile preserves the time feed. Normalization matches full-width keywords", () => {
  assert.equal(Reading.classify({ title: "税务" }, sample).hidden, false);
  const p = Reading.validate(
    { ...sample, follow: ["Ｋｅｌａ", "KELA"] },
    channels,
  );
  assert.equal(p.follow.length, 1);
  assert.ok(Reading.classify({ source: "kela" }, p).keyword);
});
test("Mute overrides topics and followed keywords in all languages", () => {
  api.set({ ...sample, topics: ["study"], follow: ["Kela"], mute: ["tuet"] });
  const item = {
    source: "Kela",
    text: { zh: { title: "学生新闻" }, fi: { summary: "Tuet" } },
  };
  for (const tab of ["all", "following", "life"])
    assert.equal(api.matchesView(item, tab), false);
});
test("Topics apply to translated articles, links and official notices", () => {
  api.set({ ...sample, topics: ["taxes", "local", "migration"] });
  for (const item of [
    { title: "Residence permits" },
    { source: "vero" },
    { channel: "kuopio" },
    { text: { fi: { title: "Verotus" } } },
  ])
    assert.equal(api.matchesView(item, "following"), true);
  assert.equal(api.matchesView({ title: "Inflation" }, "life"), false);
  assert.equal(
    api.matchesView({ title: "New benefits for students" }, "life"),
    true,
  );
});
test("Imported files cannot override data, add channels or include arbitrary fields", () => {
  for (const invalid of [
    { schema: 2 },
    { order: ["bad"] },
    { topics: ["work", "work"] },
    { topics: ["unknown"] },
    { mute: [1] },
    { follow: Array(31).fill("anything") },
    { mute: ["x".repeat(41)] },
  ])
    assert.throws(() => Reading.validate({ ...sample, ...invalid }, channels));
  const p = Reading.validate(
    { ...sample, order: ["life"], url: "untrusted" },
    channels,
  );
  assert.equal(p.order[0], "life");
  assert.equal(p.order.length, channels.length);
  assert.equal(p.url, undefined);
});
