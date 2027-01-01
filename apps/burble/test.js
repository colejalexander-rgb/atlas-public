// BURBLE-01. All weather and places here are made up. Run: node test.js
"use strict";
const assert = require("node:assert/strict"), fs = require("node:fs"), path = require("node:path"), vm = require("node:vm"), { test } = require("node:test");
const B = require("./weather.js"), read = (name) => fs.readFileSync(path.join(__dirname, name), "utf8");
const CASES = JSON.parse(read("weather-cases.json"));

const LOST = { "~undefined": undefined, "~NaN": NaN, "~Infinity": Infinity, "~-Infinity": -Infinity, "~-0": -0 };
const revive = (v) => typeof v === "string" && v in LOST ? LOST[v] : Array.isArray(v) ? v.map(revive)
  : v && typeof v === "object" ? Object.fromEntries(Object.entries(v).map(([k, x]) => [k, revive(x)])) : v;
const run = (f) => { try { return f(); } catch (e) { return { throws: e.constructor.name }; } };
const same = (name, args, want) => assert.deepStrictEqual(run(() => B[name](...revive(args))), revive(want), `${name} ${JSON.stringify(args)}`);

// JUMP-1
for (const name of ["normalizePreferences", "scoreSlice", "estimateCeilingFt", "metarCeilingFt", "nearestMETAR", "haversineMi", "resolveDzLocation",
  "extractDaySlice", "extractNWSDaySlice", "formatCeil", "formatVis", "gateExplanation"])
  test(`the older app's ${name}`, () => { assert.ok(CASES[name].length > 5); for (const [args, want] of CASES[name]) same(name, args, want); });

test("the older app's order, distances and rows", () => {
  assert.ok(CASES.rank.length > 10);
  for (const [request, got, want] of CASES.rank) {
    const answer = run(() => { const { seen, ...rest } = B.rank({ catalog: CASES.catalog, ...revive(request) }, revive(got)); return rest; });
    assert.deepStrictEqual(answer, revive(want), JSON.stringify(request));
  }
});

test("the older app's request limits and 20 minutes", () => {
  const home = { lat: 10, lon: -30 };
  for (const [body, want] of CASES.cleanRequest) {
    if (want.error) assert.throws(() => B.cleanRequest(body, home), { message: want.error });
    else assert.deepStrictEqual(B.cleanRequest(body, home), want);
  }
  assert.throws(() => B.cleanRequest(CASES.cleanRequest[0][0]), /home position/);
  assert.deepEqual(CASES.fresh.map(([[ms]]) => B.fresh(1e12, 1e12 + ms)), CASES.fresh.map(([, kept]) => kept));
});

// JUMP-2, in figures a person can check
const GOOD = { ceilingHeightFt: 9000, windKt: 10, gustKt: 12, precipitation: 0, precipProb: 10, visM: 16000 };
test("each limit, on it and either side", () => {
  const hits = (x) => B.scoreSlice({ ...GOOD, ...x }, null, {}).gateHits;
  for (const [x, want] of [
    [{ ceilingHeightFt: 2499 }, ["ceiling"]], [{ ceilingHeightFt: 2500 }, ["ceiling"]], [{ ceilingHeightFt: 2501 }, []],
    [{ windKt: 27.99, gustKt: 27.99 }, []], [{ windKt: 28, gustKt: 28 }, ["wind"]],
    [{ gustKt: 32.94 }, []], [{ gustKt: 32.95 }, ["wind"]],   // gusts count at 85 percent, so 28 to 32.9 kt pass
    [{ precipitation: 0.1 }, []], [{ precipitation: 0.11 }, ["precip"]],
    [{ visM: 3 * 1609.34 }, []], [{ visM: 3 * 1609.34 - 0.01 }, ["visibility"]],
    [{ ceilingHeightFt: 0, windKt: 40, precipitation: 1, visM: 0 }, ["ceiling", "wind", "precip", "visibility"]]
  ]) assert.deepEqual(hits(x), want, JSON.stringify(x));
  const half = B.scoreSlice({ ...GOOD, ceilingHeightFt: 5250 }, null, {});
  assert.deepEqual([half.scoreBreakdown.ceiling.points, half.score, half.label], [13, 88, "Excellent"]);
});

// JUMP-3
const DAY = "2026-06-06", NOW = Date.parse(`${DAY}T13:00:00Z`), HOURS = [10, 11, 12, 13, 14, 15];   // 11:00 at 30 degrees west
const PLAIN = { cloud_cover_low: 10, cloud_cover_mid: 10, cloud_cover_high: 0, precipitation_probability: 5, precipitation: 0, wind_speed_10m: 8, wind_gusts_10m: 10, visibility: 16000 };
const LABELS = { latitude: 10.05, longitude: -30.05, utc_offset_seconds: -7200, hourly_units: { time: "iso8601", cloud_cover_low: "%", cloud_cover_mid: "%", precipitation_probability: "%", precipitation: "mm", wind_speed_10m: "kn", wind_gusts_10m: "kn", visibility: "m" } };
const forecast = (x = {}) => ({ ...LABELS, hourly: { time: HOURS.map((h) => `${DAY}T${h}:00`), ...Object.fromEntries(Object.entries({ ...PLAIN, ...x }).map(([k, v]) => [k, Array.isArray(v) ? v : HOURS.map(() => v)])) } });
const station = (clouds, minutes = 10) => ({ icaoId: "ZZZA", lat: 10, lon: -30, clouds, obsTime: NOW / 1000 - minutes * 60 });
const PLACE = { dzId: 1, name: "Example", lat: 10, lon: -30, geoConfidence: "manual" };
const show = (got, { day = DAY, now = NOW, place = {}, check = true } = {}) => {
  const all = { fetchedAt: { 1: NOW }, ...got };
  const request = { day, homeLat: 10, homeLon: -30, maxDistanceMi: 50, boardDzIds: [1], catalog: [{ ...PLACE, ...place }] };
  const answer = B.board(request, all, now), [{ doubts, shown, ...older }] = answer.rows;
  if (check) assert.deepStrictEqual(older, B.rank(request, all).rows[0]);   // the older answer is never touched
  assert.match(answer.notice, /not a safety decision/);
  return { doubts, shown, label: older.label };
};
test("complete and fresh weather is shown as the older app shows it", () => {
  assert.deepEqual(show({ forecasts: { 1: forecast() } }), { doubts: [], shown: "Excellent", label: "Excellent" });
  assert.deepEqual(show({ forecasts: { 1: forecast() }, metars: [station([{ cover: "BKN", base: 9000 }])] }).doubts, []);
});
test("missing or nonsense weather is Not known, in one hour or in all", () => {
  const named = { cloud_cover_low: "low cloud", cloud_cover_mid: "middle cloud", precipitation_probability: "rain chance", precipitation: "rain", wind_speed_10m: "wind", wind_gusts_10m: "gusts", visibility: "visibility" };
  for (const [key, reason] of Object.entries(named))
    for (const bad of [null, "", -1, [null, ...Array(5).fill(PLAIN[key])], [...Array(5).fill(PLAIN[key]), NaN]]) {
      const got = show({ forecasts: { 1: forecast({ [key]: bad }) } });
      const word = got.label === "No-Go" ? "No-Go" : "Not known";   // nonsense can still trip a limit
      assert.deepEqual([got.doubts, got.shown], [[`${reason} missing`], word], `${key} ${JSON.stringify(bad)}`);
    }
  const none = show({ forecasts: { 1: forecast(Object.fromEntries(Object.keys(PLAIN).map((k) => [k, null]))) } });
  assert.deepEqual([none.label, none.shown, none.doubts.length], ["Excellent", "Not known", 7]);
  assert.equal(show({}).shown, "No data");
  assert.equal(show({ forecasts: { 1: forecast() } }, { day: "2026-06-08" }).shown, "Out of range");
});
test("old weather is Not known", () => {
  const got = (fetched, now = NOW) => show({ forecasts: { 1: forecast() }, fetchedAt: { 1: fetched } }, { now });
  assert.equal(got(NOW - 1199999).shown, "Excellent");
  for (const [fetched, now] of [[NOW - 1200000], [undefined], [null], [NOW + 1], [NOW, undefined + 1]]) assert.ok(got(fetched, now).doubts.includes("old forecast"), String(fetched));
  assert.ok(got(NOW + 864e5, NOW + 864e5).doubts.includes("day has passed"));
});
test("a station's ceiling counts only when it is recent and from that day", () => {
  const high = [{ cover: "BKN", base: 9000 }], low = { 1: forecast({ cloud_cover_low: 90 }) };
  const got = (...x) => show({ forecasts: low, metars: [station(...x)] });
  assert.equal(got(high, 120).shown, "Excellent");
  for (const minutes of [121, -1, NaN]) assert.deepEqual([got(high, minutes).doubts, got(high, minutes).shown], [["old ceiling reading"], "Not known"]);
  // Read yesterday evening, just before midnight there, and looked at just after it.
  const night = Date.parse(`${DAY}T02:30:00Z`), late = { ...station(high), obsTime: night / 1000 - 3600 };
  assert.ok(show({ forecasts: low, metars: [late], fetchedAt: { 1: night } }, { now: night }).doubts.includes("ceiling read on another day"));
  // An open note in docs/ai/apps/burble.md, kept on purpose: a recent reading from the same day replaces a forecast of 90% low cloud.
  assert.equal(got(high, 10).shown, "Excellent");
});
test("BURBLE-01 v3 a current reading decides today only, and a later day is its forecast", () => {
  const before = NOW - 864e5, at = (clouds) => [{ ...station(clouds), obsTime: before / 1000 - 600 }];
  const closed = at([{ cover: "OVC", base: 300 }]), clear = at([]);
  const ahead = (x, metars, more = {}) => show({ forecasts: { 1: forecast(x) }, metars, fetchedAt: { 1: before }, ...more }, { now: before, check: false });
  assert.deepEqual(ahead({}, closed), { doubts: [], shown: "Excellent", label: "Excellent" });   // low cloud now says nothing of tomorrow
  assert.equal(ahead({ cloud_cover_low: 90 }, clear).shown, "No-Go");
  assert.equal(ahead({}, at([{ cover: "OVX", base: 100 }]), { stationsMissing: [1], extra: { 1: closed } }).shown, "Excellent");
  for (const x of [{ cloud_cover_low: null }, { cloud_cover_mid: null }, { cloud_cover_low: null, cloud_cover_mid: null }]) {
    const got = ahead(x, clear); assert.equal(got.shown, "Not known", JSON.stringify(x)); assert.match(got.doubts.join(), /cloud missing/);   // never a good word
  }
  // Today still goes by the reading.
  assert.equal(show({ forecasts: { 1: forecast() }, metars: [station([{ cover: "OVC", base: 300 }])] }).shown, "No-Go");
});
test("No-Go stays No-Go, and a position known to be wrong is Not known", () => {
  const got = show({ forecasts: { 1: forecast({ precipitation: 2, visibility: null }) } });
  assert.deepEqual([got.shown, got.doubts], ["No-Go", ["visibility missing"]]);
  assert.equal(show({ forecasts: { 1: forecast() } }, { place: { geoConfidence: "low" } }).shown, "Not known");
});
const UOM = { skyCover: "percent", visibility: "m", windSpeed: "km_h-1", windGust: "km_h-1", probabilityOfPrecipitation: "percent", quantitativePrecipitation: "mm", ceilingHeight: "m" };
const span = (value, time = `${DAY}T06:00:00+00:00/PT18H`) => ({ values: [{ validTime: time, value }] });
const SPANS = { skyCover: span(10), visibility: span(16000), windSpeed: span(15), windGust: span(18), probabilityOfPrecipitation: span(5), quantitativePrecipitation: span(0) };
const grid = (x = {}, y = {}) => ({ geometry: { coordinates: [[[-30.02, 9.98], [-29.98, 10.02]]] }, ...y,
  properties: { updateTime: `${DAY}T09:00:00+00:00`, ...Object.fromEntries(Object.entries({ ...SPANS, ...x }).map(([k, v]) => [k, v?.values ? { uom: `wmoUnit:${UOM[k]}`, ...v } : v])) } });
const second = (x, y, more) => show({ grids: { 1: grid(x, y) } }, more);
test("the second forecast source follows the same rule", () => {
  assert.deepEqual(second(), { doubts: [], shown: "Excellent", label: "Excellent" });
  const named = { skyCover: "low cloud", visibility: "visibility", windSpeed: "wind", windGust: "gusts", probabilityOfPrecipitation: "rain chance", quantitativePrecipitation: "rain" };
  for (const [key, reason] of Object.entries(named))
    for (const bad of [undefined, span(null), span(-1), span(SPANS[key].values[0].value, `${DAY}T06:00:00+00:00/PT11H`)]) {   // the last ends an hour early
      const got = second({ [key]: bad });
      assert.deepEqual([got.doubts, got.shown], [[`${reason} missing`], got.label === "No-Go" ? "No-Go" : "Not known"], `${key} ${JSON.stringify(bad)}`);
    }
});
test("the second source's cloud height counts only when all six hours have one", () => {
  const sky = { skyCover: span(100) }, hour = `${DAY}T14:00:00Z/PT1H`;
  assert.equal(second({ ...sky, ceilingHeight: span(9000) }).shown, "Excellent");
  assert.equal(second({ ...sky, ceilingHeight: span(20000) }).shown, "Excellent");
  for (const bad of [span(9000, hour), span(1e12), span("9000"), span(20001), { values: [...span(9000).values, ...span(1e12, hour).values] }])
    assert.deepEqual(second({ ...sky, ceilingHeight: bad }), { doubts: ["cloud height missing"], shown: "Not known", label: "Excellent" }, JSON.stringify(bad));
  assert.equal(second({ ceilingHeight: span(-30.48) }).shown, "Excellent");   // no ceiling, so the clear sky counts
});
test("an older station report cannot hide a newer one", () => {
  const got = (list, extra) => show({ forecasts: { 1: forecast() }, metars: list, extra: { 1: extra } });
  const old = station([{ cover: "BKN", base: 9000 }], 110), closed = station([{ cover: "OVC", base: 300 }], 5);
  for (const answer of [got([old, closed]), got([], [old, closed]), got([station([], 110), closed]), got([old, { ...closed, lat: null }]), got([{ ...old, obsTime: undefined }, closed]),
    got([{ ...old, lat: null }, closed]), got([old, station([{ cover: "OVX", base: 100 }], 5)])])
    assert.ok(answer.label === "Excellent" && answer.shown === "Not known" && answer.doubts.includes("another station report differs"), JSON.stringify(answer));
  assert.equal(got([closed, old]).shown, "No-Go");
  // A clear report from days ago is no better, also when the newer one is a little farther away.
  const clear = station([], 3 * 24 * 60), nearby = { ...closed, icaoId: "KTWO", lat: closed.lat + 0.29 };
  for (const list of [[clear], [clear, nearby]]) assert.deepEqual([got(list).shown, got(list).doubts], ["Not known", ["old station report"]]);
  assert.deepEqual(got([station([], 119)]).doubts, []);
  assert.equal(got([station([{ cover: "BKN", base: 9000 }], 5), station([{ cover: "OVC", base: 300 }], 110)]).shown, "Excellent");   // it has lifted
  assert.equal(got([old, station([{ cover: "BKN", base: 9500 }], 5)]).shown, "Excellent");                                          // the same score
});
test("values and cloud reports beyond belief are Not known", () => {
  assert.equal(show({ forecasts: { 1: forecast({ visibility: 100000 }) } }).shown, "Excellent");
  for (const visibility of [100001, 1e9]) assert.deepEqual(show({ forecasts: { 1: forecast({ visibility }) } }), { doubts: ["visibility missing"], shown: "Not known", label: "Excellent" });
  const got = (clouds, x) => show({ forecasts: { 1: forecast({ cloud_cover_low: clouds?.[0]?.base ? 95 : 10 }) }, metars: [{ ...station(clouds), ...x }] });
  assert.equal(got([{ cover: "BKN", base: 60000 }]).shown, "Excellent");
  for (const [clouds, x] of [[[{ cover: "BKN", base: 60001 }]], [[{ cover: "BKN", base: 1e9 }]], [[{ cover: "OVC" }]], [[{ cover: "OVC", base: null }]], [[{ cover: "???" }]], [[{ cover: "ovc" }]], [[null]], ["OVC"],
    [[{ cover: "OVX" }]], [[], { vertVis: 1 }], [undefined, { vertVis: 1 }]]) {
    const answer = got(clouds, x);
    assert.ok(answer.doubts.includes("station clouds unclear") && !/Excellent|Good/.test(answer.shown), JSON.stringify([clouds, x, answer]));
  }
  for (const cover of ["CLR", "SKC", "FEW", "SCT"]) assert.equal(got([{ cover }]).shown, "Excellent");
});
test("an answer must say its units, place, time zone and age", () => {
  const first = (x) => show({ forecasts: { 1: { ...forecast(), ...x } } });
  const cases = [[{ hourly_units: undefined }, "units not as expected"], [{ latitude: 11 }, "forecast for another place"], [{ longitude: undefined }, "forecast for another place"],
    [{ utc_offset_seconds: undefined }, "time zone not as expected"], [{ utc_offset_seconds: 7200 }, "time zone not as expected"]];
  for (const [key, unit] of Object.entries(LABELS.hourly_units)) for (const wrong of [undefined, `not ${unit}`]) cases.push([{ hourly_units: { ...LABELS.hourly_units, [key]: wrong } }, "units not as expected"]);
  for (const [x, why] of cases) assert.deepEqual([first(x).doubts, first(x).shown], [[why], "Not known"], JSON.stringify(x));
  for (const key of Object.keys(SPANS)) for (const uom of [undefined, "wmoUnit:other"]) assert.deepEqual(second({ [key]: { ...SPANS[key], uom } }).doubts, ["units not as expected"], key);
  assert.deepEqual(second({}, { geometry: undefined }).doubts, ["forecast for another place"]);
  assert.deepEqual(second({}, { geometry: { coordinates: [[[-31, 10]]] } }).doubts, ["forecast for another place"]);
  for (const [updateTime, good] of [["2026-06-05T13:00:00Z", true], ["2026-06-05T12:59:59Z"], ["2026-06-01T00:00:00Z"], ["2026-06-06T13:00:01Z"], ["soon"], [undefined]])
    assert.deepEqual(second({ updateTime }).doubts, good ? [] : ["old forecast"], updateTime);
});
test("one answer that cannot be read costs only its own row", () => {
  const catalog = [1, 2, 3, 4].map((dzId) => ({ ...PLACE, dzId }));
  const got = { fetchedAt: { 1: NOW, 2: NOW, 3: NOW, 4: NOW }, forecasts: { 1: forecast(), 2: { error: true }, 3: forecast({ precipitation: 2 }), 4: { hourly: {} } }, grids: { 4: grid() }, extra: { 1: [null, "x"], 2: 7 }, metars: "none" };
  const { rows } = B.board({ day: DAY, homeLat: 10, homeLon: -30, maxDistanceMi: 50, boardDzIds: [], catalog }, got, NOW);
  assert.deepEqual(Object.fromEntries(rows.map((r) => [r.dzId, r.shown])), { 1: "Excellent", 2: "No data", 3: "No-Go", 4: "Excellent" });
});
test("a drop zone whose station reports could not be had is Not known", () => {
  assert.deepEqual(show({ forecasts: { 1: forecast() }, stationsMissing: [1] }), { doubts: ["station reports missing"], shown: "Not known", label: "Excellent" });
  assert.equal(show({ forecasts: { 1: forecast() }, stationsMissing: [2] }).shown, "Excellent");
  assert.equal(show({ forecasts: { 1: forecast({ precipitation: 2 }) }, stationsMissing: [1] }).shown, "No-Go");
});
test("a station that does not say what its sky is like is doubted", () => {
  for (const clouds of [undefined, null, {}]) {
    const answer = show({ forecasts: { 1: forecast() }, metars: [station(clouds)] });
    assert.ok(answer.doubts.includes("station clouds unclear") && answer.shown === "Not known", JSON.stringify(answer));
  }
  for (const clouds of [[], [{ cover: "CLR", base: null }]]) assert.equal(show({ forecasts: { 1: forecast() }, metars: [station(clouds)] }).shown, "Excellent");
});
test("nothing good is shown once the jump hours are over", () => {
  const at = (time) => { const now = Date.parse(`${DAY}T${time}Z`); return [now, { now }]; };   // two hours ahead of local time
  const first = (time) => { const [now, more] = at(time); return show({ forecasts: { 1: forecast() }, fetchedAt: { 1: now } }, more); };
  assert.equal(first("17:59:59").shown, "Excellent");
  assert.deepEqual(first("18:00:00"), { doubts: ["jump hours are over"], shown: "Not known", label: "Excellent" });
  // The answer's own clock counts, here an hour ahead of the sun.
  const [now, more] = at("17:00:00");
  assert.deepEqual(show({ forecasts: { 1: { ...forecast(), utc_offset_seconds: -3600 } }, fetchedAt: { 1: now } }, more).doubts, ["jump hours are over"]);
  const late = (time) => { const [then, when] = at(time); return show({ grids: { 1: grid() }, fetchedAt: { 1: then } }, when).doubts; };
  assert.deepEqual([late("16:59:59"), late("17:00:00")], [[], ["jump hours are over"]]);   // an hour sooner, for daylight saving
});
test("part of a date is not a day", () => {
  assert.deepEqual(show({ forecasts: { 1: forecast() } }, { day: DAY.slice(0, 7), now: Date.parse("2026-05-31T12:00:00Z") }), { doubts: ["day not readable"], shown: "Not known", label: "Excellent" });
});
test("a duration cannot keep it busy, and a long valid one gives the older answer", () => {
  for (const time of ["2026-05-28T00:30:00Z/P14D", "2026-06-05T00:00:00Z/P5D", "2026-05-28T00:00:00Z/P9DT14H"]) second({ windSpeed: span(30, time), skyCover: span(60, time) });   // show() compares with rank()
  assert.equal(second({ windSpeed: span(15, "2026-05-28T00:00:00Z/P14D") }).shown, "Excellent");
  // Far east, the day begins the evening before in world time.
  const east = { lon: 165, geoConfidence: "manual" }, whole = Object.fromEntries(Object.entries(SPANS).map(([k, v]) => [k, span(v.values[0].value, "2026-05-28T00:00:00Z/P14D")]));
  assert.equal(second(whole, { geometry: { coordinates: [[[165, 10]]] } }, { place: east, now: Date.parse("2026-06-06T00:00:00Z") }).label, "Excellent");
  assert.deepEqual(second({ ...whole, updateTime: "2026-06-05T20:00:00Z" }, { geometry: { coordinates: [[[165, 10]]] } }, { place: { ...east }, now: Date.parse("2026-06-06T00:00:00Z") }).doubts, ["old forecast"]);   // fetched "later" than now
  const began = performance.now();
  for (const long of ["P99999D", `P${"9".repeat(400)}D`]) {
    const got = second({ windSpeed: span(15, `2026-06-01T00:00:00Z/${long}`) }, {}, { check: false });
    assert.deepEqual([got.doubts, got.shown], [["wind missing"], "Not known"], long.slice(0, 9));
  }
  assert.ok(performance.now() - began < 500);
});

// JUMP-4
test("the drop zone list keeps its shape and refuses a broken file", () => {
  assert.equal(B.catalogue(read("dropzones.sample.json")).length, 4);
  assert.equal(B.catalogue('\uFEFF[{"name":"Example","dzId":1}]').length, 1);
  for (const [text, why] of [["[]", /non-empty/], ["{}", /non-empty/], ["x", SyntaxError], ['[{"dzId":1}]', /1: no name/], ['[{"name":"A","dzId":"1"}]', /whole number/],
    ['[{"name":"A","dzId":1},{"name":"B","dzId":1}]', /2: dzId 1 is listed twice/], ['[{"name":"A","dzId":1,"lat":5}]', /position/], ['[{"name":"A","dzId":1,"lat":91,"lon":0}]', /position/]])
    assert.throws(() => B.catalogue(text), why, text);
});

// JUMP-5
test("it loads in a page and reaches nothing", () => {
  const code = read("weather.js"), page = vm.createContext({});   // no require, fetch, document or storage
  vm.runInContext(code, page);
  assert.equal(vm.runInContext("Burble.scoreSlice({ceilingHeightFt:5250},null,{}).score", page), 88);
  assert.doesNotMatch(code, /require\(|fetch\(|XMLHttp|localStorage|Date\.now|new Date\(\)|https?:/);
});
