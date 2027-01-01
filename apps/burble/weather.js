// Burble's drop zone weather scores, for Node and for a page. No request, file or clock in here.
// Weather and the current time are handed in. See docs/ai/apps/burble.md for what the older rules leave out.
"use strict";
(function (root) {
// ─── From the older app, unchanged. weather-cases.json holds its answers. ────
// ─── Hard gate thresholds ─────────────────────────────────────────────────────
// Any single gate being tripped forces the DZ to score 0 / "No-Go".
// These are safety minimums — NOT user-adjustable in v1.
const CEILING_GATE_FT = 2500;  // ft AGL: minimum for typical full-altitude operations
const GUST_GATE_KT    = 28;    // kt:     above this, most DZs ground aircraft
const VIS_GATE_SM     = 3.0;   // statute miles
const PRECIP_MM_GATE  = 0.1;   // mm/hr: any measurable active precip = No-Go

// Use METAR data to *trust* a ceiling only when the nearest reporting
// station is within this distance. Beyond that, the station can still be
// linked to (see nearestMETAR / Task 3) but isn't used for scoring.
const METAR_RADIUS_KM = 65;

// Labels applied to final scores
const LABEL_EXCELLENT = 80;
const LABEL_GOOD      = 60;
const LABEL_MARGINAL  = 35;

// ─── Default personal flying preferences ──────────────────────────────────────
// These are operational thresholds the user can reason about, rather than
// opaque weights. Each factor earns an equal 25 points toward the 100-point
// score. The hard safety gates above always take precedence.
const DEFAULT_PREFERENCES = {
  minimumCeilingFt:  8000,
  maximumWindKt:       18,
  maximumPrecipChance: 30,
  minimumVisibilitySm:  5
};

function clamp(value, min, max) {
  return Math.min(max, Math.max(min, value));
}

function preferredNumber(value, fallback, min, max) {
  const parsed = Number(value);
  return Number.isFinite(parsed) ? clamp(parsed, min, max) : fallback;
}

function normalizePreferences(preferences) {
  return {
    minimumCeilingFt: preferredNumber(preferences?.minimumCeilingFt, DEFAULT_PREFERENCES.minimumCeilingFt, CEILING_GATE_FT + 500, 14000),
    maximumWindKt: preferredNumber(preferences?.maximumWindKt, DEFAULT_PREFERENCES.maximumWindKt, 8, GUST_GATE_KT - 1),
    maximumPrecipChance: preferredNumber(preferences?.maximumPrecipChance, DEFAULT_PREFERENCES.maximumPrecipChance, 5, 95),
    minimumVisibilitySm: preferredNumber(preferences?.minimumVisibilitySm, DEFAULT_PREFERENCES.minimumVisibilitySm, VIS_GATE_SM + 1, 10)
  };
}

// ─── Haversine helpers ────────────────────────────────────────────────────────
function haversineMi(lat1, lon1, lat2, lon2) {
  const R   = 3958.8;
  const φ1  = lat1 * Math.PI / 180;
  const φ2  = lat2 * Math.PI / 180;
  const dφ  = (lat2 - lat1) * Math.PI / 180;
  const dλ  = (lon2 - lon1) * Math.PI / 180;
  const a   = Math.sin(dφ / 2) ** 2 + Math.cos(φ1) * Math.cos(φ2) * Math.sin(dλ / 2) ** 2;
  return R * 2 * Math.atan2(Math.sqrt(a), Math.sqrt(1 - a));
}

function haversineKm(lat1, lon1, lat2, lon2) {
  return haversineMi(lat1, lon1, lat2, lon2) * 1.60934;
}

// Extract the "representative" value for a day — mean/max across prime jump hours (10:00-15:00).
function extractDaySlice(forecast, day) {
  const { hourly } = forecast;
  const times = hourly.time;
  const PRIME = ["T10:", "T11:", "T12:", "T13:", "T14:", "T15:"];
  const idx = times.reduce((acc, t, i) => {
    if (t.startsWith(day) && PRIME.some((h) => t.includes(h))) acc.push(i);
    return acc;
  }, []);

  if (idx.length === 0) return null; // day out of forecast range

  const avg = (key) => {
    const vals = idx.map((i) => hourly[key][i]).filter((v) => v != null);
    return vals.length ? vals.reduce((a, b) => a + b, 0) / vals.length : null;
  };
  const max = (key) => {
    const vals = idx.map((i) => hourly[key][i]).filter((v) => v != null);
    return vals.length ? Math.max(...vals) : null;
  };

  return {
    cloudCoverLow:  avg("cloud_cover_low"),              // % — 0-2 km layer
    cloudCoverMid:  avg("cloud_cover_mid"),              // % — 2-6 km layer
    cloudCoverHigh: avg("cloud_cover_high"),             // % — >6 km layer
    precipProb:     max("precipitation_probability"),    // % — worst prime-hour value
    precipitation:  max("precipitation"),               // mm — worst prime-hour value
    windKt:         avg("wind_speed_10m"),              // kt — avg
    gustKt:         max("wind_gusts_10m"),              // kt — worst
    visM:           avg("visibility"),                  // metres
  };
}

// Parse an ISO-8601 duration of the form PnDTnHnM (only D/H/M are used by
// NWS gridpoint data) into a fractional number of hours.
function parseISODurationHours(iso) {
  const m = /^P(?:(\d+)D)?(?:T(?:(\d+)H)?(?:(\d+)M)?)?$/.exec(String(iso ?? ""));
  if (!m) return 0;
  const days    = Number(m[1] || 0);
  const hours   = Number(m[2] || 0);
  const minutes = Number(m[3] || 0);
  return days * 24 + hours + minutes / 60;
}

// NWS gridpoint values are UTC and don't carry the station's local offset.
// Approximate local time from longitude (15° per hour, ignoring DST) — this
// is a fallback path only, so an hour or so of skew near the DZ's prime
// window is an acceptable trade-off against pulling in a timezone library.
function nwsLocalHourAndDay(utcDate, lon) {
  const utcOffsetHours = Math.round(lon / 15);
  const local = new Date(utcDate.getTime() + utcOffsetHours * 3_600_000);
  return { day: local.toISOString().slice(0, 10), hour: local.getUTCHours() };
}

// Expand one gridpoint property's `values` array (each { validTime, value })
// into the raw values that fall within the 10:00–15:00 local window of `day`.
function expandGridValuesForPrimeWindow(values, lon, day) {
  const out = [];
  for (const v of values ?? []) {
    if (!v || v.value == null) continue;
    const [startIso, durIso] = String(v.validTime).split("/");
    const start = new Date(startIso);
    if (Number.isNaN(start.getTime())) continue;
    const durHours = Math.max(1, Math.round(parseISODurationHours(durIso)));
    for (let h = 0; h < durHours; h++) {
      const t = new Date(start.getTime() + h * 3_600_000);
      const { day: localDay, hour: localHour } = nwsLocalHourAndDay(t, lon);
      if (localDay === day && localHour >= 10 && localHour <= 15) out.push(v.value);
    }
  }
  return out;
}

function avgArr(arr) {
  return arr.length ? arr.reduce((a, b) => a + b, 0) / arr.length : null;
}
function maxArr(arr) {
  return arr.length ? Math.max(...arr) : null;
}

const KMH_TO_KT = 0.539957;
const M_TO_FT   = 3.28084;

// Map NWS gridpoint properties onto the same slice shape extractDaySlice
// produces, so scoreSlice doesn't need to know which source it came from.
function extractNWSDaySlice(gridData, day, lon) {
  const props = gridData?.properties ?? {};
  const skyCoverVals = expandGridValuesForPrimeWindow(props.skyCover?.values, lon, day);
  // NWS reports a sentinel of -30.48 m (-100 ft) for "unlimited ceiling" /
  // unknown — not a real measurement. Drop non-positive values so an
  // unlimited-ceiling report falls back to the skyCover heuristic below
  // instead of producing a negative ceiling.
  const ceilingVals  = expandGridValuesForPrimeWindow(props.ceilingHeight?.values, lon, day)
    .filter((v) => v > 0);
  const visVals      = expandGridValuesForPrimeWindow(props.visibility?.values, lon, day);
  const windVals     = expandGridValuesForPrimeWindow(props.windSpeed?.values, lon, day);
  const gustVals     = expandGridValuesForPrimeWindow(props.windGust?.values, lon, day);
  const popVals      = expandGridValuesForPrimeWindow(props.probabilityOfPrecipitation?.values, lon, day);
  const qpfVals      = expandGridValuesForPrimeWindow(props.quantitativePrecipitation?.values, lon, day);

  // No usable data for this day at all → treat like "out of range".
  if (!skyCoverVals.length && !visVals.length && !windVals.length) return null;

  const windAvg = avgArr(windVals);
  const gustMax = maxArr(gustVals);
  const ceilAvg = avgArr(ceilingVals);

  return {
    cloudCoverLow:   avgArr(skyCoverVals),  // treat overall sky cover as the "low" layer
    cloudCoverMid:   null,
    cloudCoverHigh:  null,
    precipProb:      maxArr(popVals),
    precipitation:   maxArr(qpfVals),
    windKt:          windAvg != null ? windAvg * KMH_TO_KT : null,
    gustKt:          gustMax != null ? gustMax * KMH_TO_KT : null,
    visM:            avgArr(visVals),
    // Extra (not part of the Open-Meteo slice shape): when NWS reports an
    // explicit ceiling height, prefer it over the cloud-cover-percentage
    // heuristic in estimateCeilingFt — see that function.
    ceilingHeightFt: ceilAvg != null ? ceilAvg * M_TO_FT : null
  };
}

// Find the closest METAR station to a DZ — no radius cap. Used for the
// "link to nearest station" behaviour (Task 3); trusting it for the ceiling
// value is a separate, radius-capped decision made by the caller.
function nearestMETAR(metars, lat, lon) {
  let station = null;
  let distKm  = Infinity;
  for (const m of metars) {
    if (m.lat == null || m.lon == null) continue;
    const d = haversineKm(lat, lon, Number(m.lat), Number(m.lon));
    if (d < distKm) {
      distKm  = d;
      station = m;
    }
  }
  return station ? { station, distKm } : null;
}

// Extract ceiling in feet from a METAR object (aviationweather.gov JSON format).
// The API reports sky condition as a `clouds` array, e.g.
// [{ cover: "SCT", base: 3500 }, { cover: "BKN", base: 5000 }].
// A "ceiling" is the lowest layer whose cover is BKN, OVC, or VV (vertical
// visibility) — SCT/FEW layers do not count as a ceiling.
const CEILING_COVER_CODES = new Set(["BKN", "OVC", "VV"]);

function metarCeilingFt(m) {
  if (m == null || !Array.isArray(m.clouds)) return null;
  let lowest = null;
  for (const layer of m.clouds) {
    if (!layer || !CEILING_COVER_CODES.has(layer.cover)) continue;
    const base = Number(layer.base);
    if (!Number.isFinite(base)) continue;
    if (lowest == null || base < lowest) lowest = base;
  }
  return lowest;
}

// ─── Ceiling estimation from cloud cover ─────────────────────────────────────
// Used when no METAR is available. Translates layered cloud cover percentages
// into a rough effective ceiling estimate. When the slice carries an explicit
// ceilingHeightFt (NWS gridpoint fallback — see extractNWSDaySlice), prefer
// that directly-reported value over the percentage-bucket heuristic; this
// does not change the curve math, only which raw ceiling feeds it.
//
// Key: skydiving cares about BKN/OVC layers *below the jump altitude* (~14,000 ft AGL).
// High thin cirrus (cloud_cover_high) has almost no effect on operations.
function estimateCeilingFt(slice) {
  if (slice.ceilingHeightFt != null) return slice.ceilingHeightFt;

  const low  = slice.cloudCoverLow  ?? 0;   // 0-2 km (~0-6500 ft)
  const mid  = slice.cloudCoverMid  ?? 0;   // 2-6 km (~6500-20000 ft)

  if (low >= 75) return 1500;    // BKN/OVC at ~1500 ft — well below gate
  if (low >= 50) return 3500;    // Scattered/broken low — marginal
  if (low >= 25) return 6000;    // Few/scattered low cloud — decent
  if (mid >= 75) return 9000;    // Overcast mid-level — limits high-altitude jumps
  if (mid >= 50) return 12000;   // Scattered mid — not ideal but workable
  return 16000;                  // Clear or high cirrus only — no ceiling issue
}

// ─── Preference-based score curves ───────────────────────────────────────────
// Every factor contributes up to 25 points. A condition at or better than the
// user's preference earns all 25; it declines linearly toward the hard safety
// boundary (or 100% precipitation probability). This makes a row explainable
// without needing to understand weighting or nonlinear curve math.
function ceilingPreferenceScore(ft, minimumCeilingFt) {
  if (ft >= minimumCeilingFt) return 1;
  return clamp((ft - CEILING_GATE_FT) / (minimumCeilingFt - CEILING_GATE_FT), 0, 1);
}

function windPreferenceScore(kt, maximumWindKt) {
  if (kt <= maximumWindKt) return 1;
  return clamp((GUST_GATE_KT - kt) / (GUST_GATE_KT - maximumWindKt), 0, 1);
}

function precipPreferenceScore(pct, maximumPrecipChance) {
  if (pct <= maximumPrecipChance) return 1;
  return clamp((100 - pct) / (100 - maximumPrecipChance), 0, 1);
}

function visibilityPreferenceScore(sm, minimumVisibilitySm) {
  if (sm >= minimumVisibilitySm) return 1;
  return clamp((sm - VIS_GATE_SM) / (minimumVisibilitySm - VIS_GATE_SM), 0, 1);
}

// ─── Score a single DZ for one time slice ────────────────────────────────────
// `metar` here is the *trusted* station (within METAR_RADIUS_KM) or null —
// the nearest-for-linking station is tracked separately by the caller.
function scoreSlice(slice, metar, preferences) {
  const p = normalizePreferences(preferences);
  // 1. Determine ceiling
  let ceilFt     = metarCeilingFt(metar);
  let ceilSource = ceilFt != null ? "metar" : "estimated";
  if (ceilFt == null) ceilFt = estimateCeilingFt(slice);

  // 2. Raw weather values
  const windKt    = slice.windKt       ?? 5;
  const gustKt    = slice.gustKt       ?? windKt;
  const precipMm  = slice.precipitation ?? 0;
  const precipP   = slice.precipProb   ?? 0;
  const visSm     = slice.visM != null ? slice.visM / 1609.34 : 10;

  // Effective wind: gusts dominate when they exceed sustained by >3 kt
  const effectiveWind = gustKt > windKt + 3 ? gustKt * 0.85 : windKt;

  // 3. Hard gate check (any gate → No-Go)
  const gateHits = [];
  if (ceilFt        <= CEILING_GATE_FT) gateHits.push("ceiling");
  if (effectiveWind >= GUST_GATE_KT)    gateHits.push("wind");
  if (precipMm       > PRECIP_MM_GATE)  gateHits.push("precip");
  if (visSm         <  VIS_GATE_SM)     gateHits.push("visibility");

  if (gateHits.length > 0) {
    return {
      score: 0, label: "No-Go", limitingFactor: gateHits[0], gateHits,
      subScores: null, scoreBreakdown: null, ceilFt, ceilSource,
      windKt, gustKt, precipProb: precipP, visSm,
      metarStation: metar?.icaoId ?? null
    };
  }

  // 4. Four equal, preference-based score contributions.
  const subs = {
    ceiling:    ceilingPreferenceScore(ceilFt, p.minimumCeilingFt),
    wind:       windPreferenceScore(effectiveWind, p.maximumWindKt),
    precip:     precipPreferenceScore(precipP, p.maximumPrecipChance),
    visibility: visibilityPreferenceScore(visSm, p.minimumVisibilitySm)
  };

  const scoreBreakdown = {
    ceiling:    { points: Math.round(subs.ceiling    * 25), maxPoints: 25, actual: ceilFt,        target: p.minimumCeilingFt },
    wind:       { points: Math.round(subs.wind       * 25), maxPoints: 25, actual: effectiveWind, target: p.maximumWindKt },
    precip:     { points: Math.round(subs.precip     * 25), maxPoints: 25, actual: precipP,       target: p.maximumPrecipChance },
    visibility: { points: Math.round(subs.visibility * 25), maxPoints: 25, actual: visSm,         target: p.minimumVisibilitySm }
  };
  const score = Object.values(scoreBreakdown).reduce((sum, factor) => sum + factor.points, 0);

  // Limiting factor = whichever sub-score is lowest
  const limitingFactor = Object.entries(subs).sort((a, b) => a[1] - b[1])[0][0];

  const label =
    score >= LABEL_EXCELLENT ? "Excellent" :
    score >= LABEL_GOOD      ? "Good"      :
    score >= LABEL_MARGINAL  ? "Marginal"  : "Poor";

  return {
    score, label, limitingFactor, gateHits: [],
    subScores: subs, scoreBreakdown, ceilFt, ceilSource,
    windKt, gustKt, precipProb: precipP, visSm,
    metarStation: metar?.icaoId ?? null
  };
}

// ─── Location resolution (catalog vs. override) ──────────────────────────────
// Precedence: dzOverrides[dzId] > catalog lat/lon. Returns null when neither
// is available.
function resolveDzLocation(dz, overrides) {
  const dzId = Number(dz.dzId);
  const override = overrides[dzId] ?? overrides[String(dzId)];
  if (override && override.lat != null && override.lon != null) {
    return {
      lat: Number(override.lat),
      lon: Number(override.lon),
      locationSource: "override",
      geoConfidence:  "override",
      label: override.label ?? null
    };
  }
  if (dz.lat != null && dz.lon != null) {
    return {
      lat: dz.lat,
      lon: dz.lon,
      locationSource: "catalog",
      geoConfidence:  dz.geoConfidence ?? null,
      label: null
    };
  }
  return null;
}

// Note: deliberately does NOT include `label` — callers set that themselves
// after spreading this in, so it isn't clobbered by a stray `label: null`.
function emptyScoreFields() {
  return {
    score: null, limitingFactor: null, gateHits: [], subScores: null, scoreBreakdown: null,
    ceilFt: null, ceilSource: null, windKt: null, gustKt: null,
    precipProb: null, visSm: null,
    metarStation: null, metarStationName: null, metarStationDistMi: null,
    forecastSource: null
  };
}

// ─── What a request may hold (from the older server.js) ──────────────────────
const MAX_BOARD_IDS = 50;
const MAX_OVERRIDES = 200;

function numberIn(value, min, max, fallback) {
  const parsed = Number(value);
  return Number.isFinite(parsed) && parsed >= min && parsed <= max ? parsed : fallback;
}

// `home` is { lat, lon }, the owner's private setting. The older app had a real place built in.
function cleanRequest(body, home) {
  if (!home || !Number.isFinite(home.lat) || !Number.isFinite(home.lon)) throw new Error("Set the home position first");
  const day = String(body.day ?? "");
  if (!/^\d{4}-\d{2}-\d{2}$/.test(day)) throw new Error("Invalid day");

  const boardDzIds = (Array.isArray(body.boardDzIds) ? body.boardDzIds : [])
    .map(Number)
    .filter((id) => Number.isSafeInteger(id) && id > 0)
    .slice(0, MAX_BOARD_IDS);

  const dzOverrides = {};
  const rawOverrides = body.dzOverrides && typeof body.dzOverrides === "object" ? body.dzOverrides : {};
  for (const [id, override] of Object.entries(rawOverrides).slice(0, MAX_OVERRIDES)) {
    const dzId = Number(id);
    const lat = numberIn(override?.lat, -90, 90, null);
    const lon = numberIn(override?.lon, -180, 180, null);
    if (!Number.isSafeInteger(dzId) || dzId <= 0 || lat == null || lon == null) continue;
    dzOverrides[dzId] = { lat, lon, label: String(override.label ?? "").slice(0, 120) || null };
  }

  return {
    day,
    homeLat:       numberIn(body.homeLat, -90, 90, home.lat),
    homeLon:       numberIn(body.homeLon, -180, 180, home.lon),
    maxDistanceMi: numberIn(body.maxDistanceMi, 25, 1000, 250),
    preferences:   normalizePreferences(body.preferences),
    boardDzIds,
    dzOverrides
  };
}

// ─── Drop zone list ──────────────────────────────────────────────────────────
// Same shape as the older dropzones.json: [{ name, dzId, lat?, lon?, state?, geoConfidence? }].
// Refuses a broken file whole, and names the entry, because a wrong place gives another place's weather.
function catalogue(text) {
  const list = JSON.parse(text.replace(/^\uFEFF/, ""));
  if (!Array.isArray(list) || !list.length) throw new Error("Catalog must be a non-empty array.");
  const seen = new Set();
  const within = (value, limit) => Number.isFinite(value) && Math.abs(value) <= limit;
  list.forEach((dz, i) => {
    const bad = (why) => { throw new Error(`Drop zone ${i + 1}: ${why}`); };
    if (!dz || typeof dz.name !== "string" || !dz.name.trim()) bad("no name");
    if (!Number.isSafeInteger(dz.dzId) || dz.dzId <= 0) bad("dzId must be a whole number above 0");
    if (seen.has(dz.dzId)) bad(`dzId ${dz.dzId} is listed twice`);
    seen.add(dz.dzId);
    if ((dz.lat != null || dz.lon != null) && !(within(dz.lat, 90) && within(dz.lon, 180))) bad("position out of range");
  });
  return list;
}

// ─── Ranking (the older getRanking without its requests, log and cache) ──────
// got: { forecasts: { [dzId]: Open-Meteo answer or null }, grids: { [dzId]: NWS grid answer },
//        metars: [stations], extra: { [dzId]: [stations] } }. A missing answer counts as a failed request.
function order(a, b) {
  const aScored = a.score != null;
  const bScored = b.score != null;
  if (aScored && bScored) return b.score - a.score;
  if (aScored !== bScored) return aScored ? -1 : 1;
  const aNeeds = Boolean(a.needsLocation);
  const bNeeds = Boolean(b.needsLocation);
  if (aNeeds !== bNeeds) return aNeeds ? -1 : 1;
  if (a.distanceMi != null && b.distanceMi != null) return a.distanceMi - b.distanceMi;
  return 0;
}

function findCandidates({ catalog, homeLat, homeLon, maxDistanceMi, boardDzIds, dzOverrides }) {
  const boardIds = new Set((boardDzIds ?? []).map((id) => Number(id)));
  const catalogById = new Map(catalog.map((dz) => [Number(dz.dzId), dz]));
  const candidates = [];
  const needsLocationRows = [];
  let excludedLowConfidence = 0;
  for (const id of new Set([...catalogById.keys(), ...boardIds])) {
    const dz = catalogById.get(id) ?? { dzId: id, name: `DZ ${id}` };
    const isBoard = boardIds.has(id);
    const loc = resolveDzLocation(dz, dzOverrides ?? {});
    if (!loc) {
      // Only a board is shown without a position. Others were never ranked, and are not counted as left out.
      if (isBoard) needsLocationRows.push({
        dzId: id, name: dz.name, state: dz.state ?? null,
        lat: null, lon: null, distanceMi: null,
        isBoard: true, locationSource: null, geoConfidence: dz.geoConfidence ?? null,
        needsLocation: true, locationLabel: null, label: "Location needed",
        ...emptyScoreFields()
      });
      continue;
    }
    const distanceMi = Math.round(haversineMi(homeLat, homeLon, loc.lat, loc.lon));
    if (loc.geoConfidence === "low" && !isBoard) { excludedLowConfidence += 1; continue; }
    if (isBoard || distanceMi <= maxDistanceMi) candidates.push({
      dzId: id, name: dz.name, state: dz.state ?? null,
      lat: loc.lat, lon: loc.lon, distanceMi,
      isBoard, locationSource: loc.locationSource, geoConfidence: loc.geoConfidence,
      locationLabel: loc.label
    });
  }
  candidates.sort((a, b) => a.distanceMi - b.distanceMi);
  return { candidates, needsLocationRows, excludedLowConfidence };
}

// `seen` keeps what each score was made from, so that board() can judge it. The older app gives up on every row when
// one answer is malformed, and so does this, unless `rowByRow` is set.
function rank(request, got, rowByRow = false, now = NaN) {
  const { day } = request;
  const { candidates, needsLocationRows, excludedLowConfidence } = findCandidates(request);
  const preferences = normalizePreferences(request.preferences);
  const seen = {};
  const byStation = new Map();
  for (const m of got.metars ?? []) if (m?.icaoId && !byStation.has(m.icaoId)) byStation.set(m.icaoId, m);
  const metars = [...byStation.values()];
  const noForecast = (dz, forecast) => ({
    ...dz, needsLocation: false, label: forecast ? "Out of range" : "No data",
    ...emptyScoreFields(), limitingFactor: forecast ? "no-forecast" : "fetch-error"
  });
  const score = (dz, forecast) => {
    let slice = forecast ? extractDaySlice(forecast, day) : null;
    let forecastSource = "open-meteo";
    if (!slice && got.grids?.[dz.dzId]) {
      try { slice = extractNWSDaySlice(got.grids[dz.dzId], day, dz.lon); } catch { /* as a failed request */ }
      if (slice) forecastSource = "nws";
    }
    if (!slice) return noForecast(dz, forecast);
    const nearest = nearestMETAR(metars, dz.lat, dz.lon) ?? nearestMETAR(got.extra?.[dz.dzId] ?? [], dz.lat, dz.lon);
    // A station says what the sky does now. With a time given, it counts for the drop zone's today only (BURBLE-01 v3).
    const offset = forecastSource === "open-meteo" && Number.isFinite(forecast?.utc_offset_seconds) ? forecast.utc_offset_seconds : Math.round(dz.lon / 15) * 3600;
    const later = Number.isFinite(now) && /^\d{4}-\d{2}-\d{2}$/.test(day) && day > new Date(now + offset * 1000).toISOString().slice(0, 10);
    const metar = !later && nearest && nearest.distKm <= METAR_RADIUS_KM ? nearest.station : null;
    seen[dz.dzId] = { slice, metar, later };
    return {
      ...dz, needsLocation: false, ...scoreSlice(slice, metar, preferences),
      ...(later && { later }),
      metarStation:       nearest?.station?.icaoId ?? null,
      metarStationName:   nearest?.station?.name ?? null,
      metarStationDistMi: nearest ? Math.round(nearest.distKm * 0.621371) : null,
      forecastSource
    };
  };
  const rows = candidates.map((dz) => {
    const forecast = got.forecasts?.[dz.dzId];
    if (!rowByRow) return score(dz, forecast);
    for (const answer of [forecast, null]) try { return score(dz, answer); } catch { /* as a failed request */ }
    return noForecast(dz, null);
  });
  return { rows: [...rows, ...needsLocationRows].sort(order), excludedLowConfidence, seen };
}

// ─── New in Atlas: what the older score does not say ─────────────────────────
// The older rules fill a missing value with a harmless one, so nothing at all scores 100. Those answers stay as
// they were. Every screen shows `shown` from here instead of `label`.
const NOTICE = "Weather arithmetic only. This is not a safety decision and does not say that jumping is safe.";
const FRESH_MS = 20 * 60 * 1000;             // the older app asked again after this long
const STATION_MS = 2 * 3_600_000;            // and asked stations for their last two hours
const UPDATE_MS = 24 * 3_600_000;            // the fallback source normally updates several times a day
const LONGEST_HOURS = 14 * 24;               // no forecast value holds for longer
const PLACE_MI = 25;                         // forecasts are for the middle of a square on a map
const HIGHEST_BASE_FT = 60000;
const PRIME_HOURS = [10, 11, 12, 13, 14, 15];
const NEEDED = [   // reason, Open-Meteo name and unit, NWS name and unit, lowest and highest sensible value
  ["low cloud", "cloud_cover_low", "%", "skyCover", "wmoUnit:percent", 0, 100],
  ["middle cloud", "cloud_cover_mid", "%", null, null, 0, 100],
  ["cloud height", null, null, "ceilingHeight", "wmoUnit:m", 1, 20000],
  ["rain chance", "precipitation_probability", "%", "probabilityOfPrecipitation", "wmoUnit:percent", 0, 100],
  ["rain", "precipitation", "mm", "quantitativePrecipitation", "wmoUnit:mm", 0, 500],
  ["wind", "wind_speed_10m", "kn", "windSpeed", "wmoUnit:km_h-1", 0, 400],
  ["gusts", "wind_gusts_10m", "kn", "windGust", "wmoUnit:km_h-1", 0, 500],
  ["visibility", "visibility", "m", "visibility", "wmoUnit:m", 0, 100000]
];
const COVER_CODES = new Set(["CLR", "SKC", "NSC", "NCD", "CAVOK", "FEW", "SCT", "BKN", "OVC", "VV"]);   // OVX has no usable height

function fresh(then, now) {
  return now - then < FRESH_MS;
}

// The older code walks through every hour a value holds for, so an absurd duration keeps it busy for seconds.
// This leaves only the hours near the day. The older code reads the same values from it.
function shorten(grid, day) {
  if (!grid?.properties || typeof grid.properties !== "object") return grid;
  const from = Date.parse(`${day}T00:00:00Z`) - 36 * 3_600_000;
  const properties = { ...grid.properties };
  for (const [, , , name] of NEEDED) {
    if (!Array.isArray(properties[name]?.values)) continue;
    properties[name] = { ...properties[name], values: properties[name].values.map((v) => {
      const [startIso, durIso] = String(v?.validTime).split("/");
      const start = new Date(startIso).getTime(), hours = Math.round(parseISODurationHours(durIso));
      if (Number.isNaN(start) || hours <= 84) return v;
      const skip = Number.isNaN(from) ? hours : Math.max(0, Math.floor((from - start) / 3_600_000));
      const left = hours - skip;
      const validTime = left > 0 ? `${new Date(start + skip * 3_600_000).toISOString()}/PT${Math.min(left, 84)}H` : `${startIso}/PT1H`;
      return { ...v, validTime, tooLong: hours > LONGEST_HOURS };
    }) };
  }
  return { ...grid, properties };
}

// The jump hours of one day that hold sensible numbers and nothing else.
function knownHours(row, day, forecast, grid, [, meteo, , nws, , min, max]) {
  const hours = new Set(), spoilt = new Set();
  const note = (hour, v) => (typeof v === "number" && v >= min && v <= max ? hours : spoilt).add(hour);
  if (row.forecastSource === "open-meteo") {
    forecast.hourly.time.forEach((t, i) => {
      const hour = Number(t.slice(11, 13));
      if (t.startsWith(day) && PRIME_HOURS.includes(hour)) note(hour, forecast.hourly[meteo][i]);
    });
  } else for (const v of grid.properties[nws]?.values ?? []) {
    const [startIso, durIso] = String(v?.validTime).split("/");
    const start = new Date(startIso).getTime();
    if (Number.isNaN(start)) continue;
    for (let h = 0; h < Math.max(1, Math.round(parseISODurationHours(durIso))); h++) {
      const local = nwsLocalHourAndDay(new Date(start + h * 3_600_000), row.lon);
      if (local.day === day && PRIME_HOURS.includes(local.hour)) note(local.hour, v.tooLong ? null : v.value);
    }
  }
  return [...hours].filter((hour) => !spoilt.has(hour)).length;
}

// Does the answer say it is what was asked for?
function labelDoubts(row, forecast, grid, now) {
  const out = [];
  const near = (lat, lon) => Number.isFinite(lat) && Number.isFinite(lon) && haversineMi(row.lat, row.lon, lat, lon) <= PLACE_MI;
  if (row.forecastSource === "nws") {
    const p = grid.properties, updated = Date.parse(p.updateTime);
    if (NEEDED.some(([, , , name, unit]) => name && p[name]?.values?.length && p[name].uom !== unit)) out.push("units not as expected");
    if (!grid.geometry?.coordinates?.[0]?.some?.(([lon, lat]) => near(lat, lon))) out.push("forecast for another place");
    if (!(updated <= now && now - updated <= UPDATE_MS)) out.push("old forecast");
    return out;
  }
  const units = forecast.hourly_units;
  if (units?.time !== "iso8601" || NEEDED.some(([, name, unit]) => name && units[name] !== unit)) out.push("units not as expected");
  if (!near(forecast.latitude, forecast.longitude)) out.push("forecast for another place");
  // Clocks follow the sun to within a few hours. This catches an answer in world time, not one an hour out.
  const off = Math.abs(forecast.utc_offset_seconds / 3600 - row.lon / 15) % 24;
  if (!Number.isFinite(forecast.utc_offset_seconds) || !(Math.min(off, 24 - off) <= 3.5)) out.push("time zone not as expected");
  return out;
}

// Can the older rules have misread this report's clouds?
function cloudsUnclear(report) {
  if (report == null) return false;
  const { clouds: layers, vertVis } = report;
  if (!Array.isArray(layers)) return true;   // a clear sky is written as one. Without a list the sensor may be out
  if (vertVis != null && !layers.some((l) => l?.cover === "VV")) return true;
  return layers.some((l) => !COVER_CODES.has(l?.cover)
    || (CEILING_COVER_CODES.has(l.cover) && !(Number.isFinite(l.base) && l.base >= 0 && l.base <= HIGHEST_BASE_FT)));
}

// The older app keeps the first report of a station. Is there another, as near and not known to be older, that
// would give another score?
function otherReport(row, { slice, metar }, reports, preferences) {
  const far = metar ? haversineKm(row.lat, row.lon, Number(metar.lat), Number(metar.lon)) : METAR_RADIUS_KM;
  return reports.some((m) => {
    if (m === metar || m.obsTime < metar?.obsTime) return false;
    const placed = m.lat != null && m.lon != null && haversineKm(row.lat, row.lon, Number(m.lat), Number(m.lon)) <= far;
    if (!placed && !(metar && m.icaoId === metar.icaoId)) return false;
    return cloudsUnclear(m) || !Object.is(scoreSlice(slice, m, preferences).score, row.score);
  });
}

function doubts(row, request, got, seen, now) {
  if (row.score == null) return [row.needsLocation ? "no position" : "no forecast"];
  const { day } = request, { slice, metar, later } = seen;
  if (!/^\d{4}-\d{2}-\d{2}$/.test(day)) return ["day not readable"];
  const forecast = got.forecasts?.[row.dzId], grid = got.grids?.[row.dzId], nws = row.forecastSource === "nws";
  const out = labelDoubts(row, forecast, grid, now);
  const fetched = got.fetchedAt?.[row.dzId];
  if (!Number.isFinite(fetched) || !Number.isFinite(now) || fetched > now || !fresh(fetched, now)) out.push("old forecast");
  for (const need of NEEDED) {
    if (!need[nws ? 3 : 1] || (need[0] === "cloud height" && slice.ceilingHeightFt == null)) continue;
    if (knownHours(row, day, forecast, grid, need) < PRIME_HOURS.length) out.push(`${need[0]} missing`);
  }
  // The fallback's hours come from the longitude and ignore daylight saving, so its day ends an hour sooner here.
  const offset = nws || !Number.isFinite(forecast.utc_offset_seconds) ? Math.round(row.lon / 15) * 3600 : forecast.utc_offset_seconds;
  const local = (ms) => new Date(ms + offset * 1000).toISOString();
  if (Number.isFinite(now)) {
    if (local(now).slice(0, 10) > day) out.push("day has passed");
    else if (local(now) >= `${day}T${nws ? 15 : 16}`) out.push("jump hours are over");
  }
  if (row.geoConfidence === "low") out.push("position known to be wrong");
  if (!later && got.stationsMissing?.includes(row.dzId)) out.push("station reports missing");
  if (cloudsUnclear(metar)) out.push("station clouds unclear");
  if (metar) {   // an old report of a clear sky misleads as much as an old ceiling
    const at = Number.isFinite(metar.obsTime) ? metar.obsTime * 1000 : NaN;   // seconds
    if (!(at <= now && now - at <= STATION_MS)) out.push(row.ceilSource === "metar" ? "old ceiling reading" : "old station report");
    else if (row.ceilSource === "metar" && local(at).slice(0, 10) !== day) out.push("ceiling read on another day");
  }
  if (!later && otherReport(row, seen, [...got.metars, ...(got.extra[row.dzId] ?? [])], request.preferences)) out.push("another station report differs");
  return [...new Set(out)];
}

// What a screen uses. got also holds fetchedAt: { [dzId]: ms } for whichever forecast was used, and
// stationsMissing: [dzId] where the reports of stations nearby could not be had. now is in ms.
function board(request, got, now) {
  const each = (answers, f) => Object.fromEntries(Object.entries(answers ?? {}).map(([id, answer]) => [id, f(answer)]));
  const reports = (list) => (Array.isArray(list) ? list.filter((m) => m && typeof m === "object") : []);
  const safe = { ...got, metars: reports(got.metars), extra: each(got.extra, reports), grids: each(got.grids, (grid) => shorten(grid, request.day)) };
  const { rows, excludedLowConfidence, seen } = rank(request, safe, true, now);
  return {
    notice: NOTICE,
    excludedLowConfidence,
    rows: rows.map((row) => {
      let why;
      try { why = doubts(row, request, safe, seen[row.dzId], now); } catch { why = ["answer not readable"]; }
      return { ...row, doubts: why, shown: row.score != null && why.length && row.label !== "No-Go" ? "Not known" : row.label };
    })
  };
}

// ─── Words and rounding on the older page ────────────────────────────────────
function formatCeil(ft) {
  if (ft == null) return "—";
  if (ft >= 14000) return ">14k ft";
  return `${Math.round(ft / 100) * 100} ft`;
}

function formatVis(sm) {
  if (sm == null) return "—";
  if (sm >= 10)   return ">10 SM";
  return `${sm.toFixed(1)} SM`;
}

function gateExplanation(factor) {
  return {
    ceiling: "ceiling at or below 2,500 ft",
    wind: "effective wind at or above 28 kt",
    precip: "active precipitation forecast",
    visibility: "visibility below 3 SM"
  }[factor] ?? factor;
}

const api = {
  board, rank, cleanRequest, catalogue, fresh, NOTICE, DEFAULT_PREFERENCES, normalizePreferences,
  extractDaySlice, extractNWSDaySlice, scoreSlice, metarCeilingFt, estimateCeilingFt, nearestMETAR, haversineMi,
  resolveDzLocation, formatCeil, formatVis, gateExplanation
};
if (typeof module !== "undefined") module.exports = api; else root.Burble = api;
})(globalThis);
