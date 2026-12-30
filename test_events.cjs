const test = require("node:test");
const assert = require("node:assert/strict");
const vm = require("node:vm"),
  fs = require("node:fs");
const source = fs.readFileSync("web/events.js", "utf8");
const state = new Map();
function open() {
  return vm.runInNewContext(source + "\n;({Watches,helsinkiDays})", {
    localStorage: {
      getItem: (k) => state.get(k),
      setItem: (k, v) => state.set(k, v),
      removeItem: (k) => state.delete(k),
    },
  });
}
test("Finland dates handle the midnight boundary and daylight saving", () => {
  const { helsinkiDays } = open();
  assert.equal(helsinkiDays("2027-01-01", new Date("2026-12-31T22:00:00Z")), 0);
  assert.equal(helsinkiDays("2027-03-29", new Date("2027-03-28T00:00:00Z")), 1);
  assert.equal(
    helsinkiDays("2027-01-01", new Date("2027-01-02T00:00:00Z")),
    -1,
  );
});
test("No update on source failure and acknowledgement survives reopening", () => {
  const { Watches: w } = open();
  w.update("policy", "v1");
  assert.equal(w.count({ events: {} }), 0);
  assert.equal(
    open().Watches.count({ events: { policy: "v2", other: "v2" } }),
    1,
  );
  w.update("policy", "v2");
  assert.equal(open().Watches.count({ events: { policy: "v2" } }), 0);
  w.clear();
  assert.equal(open().Watches.size(), 0);
});
