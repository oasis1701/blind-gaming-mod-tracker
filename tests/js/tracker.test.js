const test = require("node:test");
const assert = require("node:assert");
const { relativeAge, statusText } = require("../../tracker/site/tracker.js");

const now = new Date("2026-11-27T12:00:00Z");

test("relative age", () => {
  assert.equal(relativeAge("2026-11-27T01:00:00Z", now), "today");
  assert.equal(relativeAge("2026-11-26T23:00:00Z", now), "yesterday");
  assert.equal(relativeAge("2026-11-25T00:00:00Z", now), "2 days ago");
  assert.equal(relativeAge("2026-11-24T10:00:00Z", now), "3 days ago");
  assert.equal(relativeAge("2026-11-14T12:00:00Z", now), "13 days ago");
  assert.equal(relativeAge("2026-11-13T12:00:00Z", now), "2 weeks ago");
  assert.equal(relativeAge("2026-09-29T00:00:00Z", now), "8 weeks ago");
  assert.equal(relativeAge("2026-09-01T00:00:00Z", now), "2 months ago");
  assert.equal(relativeAge("2024-11-01T00:00:00Z", now), "2 years ago");
  assert.equal(relativeAge("2026-11-28T09:00:00Z", now), "today");   // a clock that runs ahead
});

test("status text", () => {
  assert.equal(statusText("release", 223), "Sorted by last release, newest first. 223 mods.");
  assert.equal(statusText("commit", 1), "Sorted by last commit, newest first. 1 mod.");
  assert.equal(statusText("name", 5), "Sorted by name, A to Z. 5 mods.");
  assert.equal(statusText("game", 5), "Sorted by game, A to Z. 5 mods.");
  assert.equal(statusText("docs", 5), "Sorted by documentation, most complete first. 5 mods.");
});
