"use strict";

/* FRC Score Tracker: front end.
 *
 * This file only draws things and collects taps. Every score, hub-activation
 * decision and ranking point is calculated by the Python server (POST /api/score),
 * so the page can never disagree with the tests.
 */

// ───────────────────────── tiny helpers ─────────────────────────
const $ = (selector, root = document) => root.querySelector(selector);
const $$ = (selector, root = document) => [...root.querySelectorAll(selector)];
const SIDES = ["red", "blue"];
const SHORT = { auto: "Auto", transition: "Trans", shift1: "S1", shift2: "S2", shift3: "S3", shift4: "S4", endgame: "End" };
const DRAFT_KEY = "frc-score-tracker-draft-v1";

/** Build an element. Text is always inserted as text, never as HTML. */
function h(tag, attrs = {}, ...kids) {
  const el = document.createElement(tag);
  for (const [key, value] of Object.entries(attrs)) {
    if (value === false || value == null) continue;
    if (key === "class") el.className = value;
    else el.setAttribute(key, value === true ? "" : value);
  }
  for (const kid of kids.flat()) {
    if (kid == null || kid === false) continue;
    el.append(kid.nodeType ? kid : document.createTextNode(String(kid)));
  }
  return el;
}

const clamp = (n, lo, hi) => Math.min(hi, Math.max(lo, n));
const fmtClock = (seconds) => `${Math.floor(seconds / 60)}:${String(seconds % 60).padStart(2, "0")}`;
const plural = (n, word) => `${n} ${word}${n === 1 ? "" : "s"}`;

// ───────────────────────── state ─────────────────────────
let rules = null;       // GET /api/rules
let eventInfo = null;   // GET /api/event: { event, matches, standings }
let result = null;      // latest POST /api/score
let timeline = [];      // [{key, label, seconds, start, end, period}]
let totalSeconds = 0;

const blankAlliance = () => ({
  teams: ["", "", ""],
  fuel: {},
  auto_tower: 0,
  endgame_tower: [0, 0, 0],
  minor_fouls: 0,
  major_fouls: 0,
});

const state = {
  number: 1,
  first_inactive: null,   // only used when Auto FUEL is tied
  segment: "auto",        // where FUEL taps are recorded
  elapsed: 0,
  running: false,
  red: blankAlliance(),
  blue: blankAlliance(),
};

const refs = { red: null, blue: null, ribbon: [] };

// ───────────────────────── server calls ─────────────────────────
async function api(path, options = {}) {
  let response;
  try {
    response = await fetch(path, {
      headers: { "Content-Type": "application/json" },
      ...options,
    });
  } catch {
    setConnection(false);
    throw new Error("Can't reach the scoring server. Is it still running?");
  }
  setConnection(true);
  const data = await response.json().catch(() => ({}));
  if (!response.ok) throw new Error(data.error || `Server error (${response.status})`);
  return data;
}

function setConnection(ok) {
  $("#conn").classList.toggle("ok", ok);
  $("#conn").classList.toggle("bad", !ok);
  $("#connText").textContent = ok ? "Connected" : "Server offline";
}

let toastTimer = null;
function toast(message, isError = false) {
  const box = $("#toast");
  box.textContent = message;
  box.classList.toggle("error", isError);
  box.classList.add("show");
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => box.classList.remove("show"), isError ? 4200 : 2200);
}

// ───────────────────────── draft (survives a page refresh) ─────────────────────────
function saveDraft() {
  try {
    localStorage.setItem(DRAFT_KEY, JSON.stringify({
      number: state.number, first_inactive: state.first_inactive, segment: state.segment,
      elapsed: state.elapsed, red: state.red, blue: state.blue,
    }));
  } catch { /* storage can be blocked; the draft is just a convenience */ }
}

function restoreDraft() {
  try {
    const draft = JSON.parse(localStorage.getItem(DRAFT_KEY) || "null");
    if (!draft || !draft.red || !draft.blue) return;
    for (const side of SIDES) {
      const saved = draft[side];
      const target = state[side];
      target.teams = Array.isArray(saved.teams) ? saved.teams.slice(0, 3).map(String) : target.teams;
      while (target.teams.length < 3) target.teams.push("");
      target.fuel = saved.fuel && typeof saved.fuel === "object" ? saved.fuel : {};
      target.auto_tower = clamp(Number(saved.auto_tower) || 0, 0, 2);
      target.endgame_tower = [0, 1, 2].map((i) => clamp(Number((saved.endgame_tower || [])[i]) || 0, 0, 3));
      target.minor_fouls = clamp(Number(saved.minor_fouls) || 0, 0, 99);
      target.major_fouls = clamp(Number(saved.major_fouls) || 0, 0, 99);
    }
    state.number = clamp(Number(draft.number) || 1, 1, 999);
    state.first_inactive = SIDES.includes(draft.first_inactive) ? draft.first_inactive : null;
    state.elapsed = clamp(Number(draft.elapsed) || 0, 0, totalSeconds);
    state.segment = timeline.some((s) => s.key === draft.segment) ? draft.segment : "auto";
  } catch { /* ignore a corrupt draft */ }
}

// ───────────────────────── scoring request ─────────────────────────
function alliancePayload(side, includeTeams) {
  const a = state[side];
  return {
    teams: includeTeams ? a.teams.map(Number).filter((n) => Number.isInteger(n) && n > 0) : [],
    fuel: a.fuel,
    auto_tower: a.auto_tower,
    endgame_tower: a.endgame_tower,
    minor_fouls: a.minor_fouls,
    major_fouls: a.major_fouls,
  };
}

function matchPayload(includeTeams) {
  return {
    number: state.number,
    first_inactive: state.first_inactive,
    thresholds: eventInfo.event.thresholds,
    red: alliancePayload("red", includeTeams),
    blue: alliancePayload("blue", includeTeams),
  };
}

let scoreTimer = null;
let scoreSeq = 0;
function requestScore() {
  clearTimeout(scoreTimer);
  scoreTimer = setTimeout(async () => {
    const seq = ++scoreSeq;
    try {
      const fresh = await api("/api/score", { method: "POST", body: JSON.stringify(matchPayload(false)) });
      if (seq !== scoreSeq) return;   // a newer tap already superseded this answer
      result = fresh;
      renderResult();
    } catch (err) {
      toast(err.message, true);
    }
  }, 20);
}

// ───────────────────────── changing the match ─────────────────────────
function changed() {
  renderInputs();
  saveDraft();
  requestScore();
}

// Undo: remember the scores (not the team numbers) before every change.
const history = [];
const scoreSnapshot = () => JSON.stringify(SIDES.map((side) => {
  const { teams, ...scores } = state[side];
  return scores;
}));

function remember() {
  history.push(scoreSnapshot());
  if (history.length > 60) history.shift();
}

function undo() {
  const last = history.pop();
  if (!last) return;
  SIDES.forEach((side, i) => Object.assign(state[side], JSON.parse(last)[i]));
  changed();
}

function addFuel(side, amount) {
  remember();
  const a = state[side];
  a.fuel[state.segment] = clamp((a.fuel[state.segment] || 0) + amount, 0, 999);
  changed();
}

function stepField(side, field, max, direction) {
  remember();
  state[side][field] = clamp(state[side][field] + direction, 0, max);
  changed();
}

function setLevel(side, robot, level) {
  remember();
  state[side].endgame_tower[robot] = level;
  changed();
}

function selectSegment(key) {
  const seg = timeline.find((s) => s.key === key);
  if (!seg) return;
  state.segment = key;
  state.elapsed = seg.start;
  renderClock();
  renderInputs();
  renderRibbon();
  saveDraft();
}

function resetMatch({ keepTeams }) {
  history.length = 0;
  for (const side of SIDES) {
    const teams = state[side].teams;
    state[side] = blankAlliance();
    if (keepTeams) state[side].teams = teams;
  }
  state.first_inactive = null;
  pauseClock();
  state.elapsed = 0;
  state.segment = "auto";
  syncTeamInputs();
  renderClock();
  renderRibbon();
  changed();
}

async function saveMatch() {
  const button = $("#saveMatch");
  button.disabled = true;
  try {
    const saved = await api("/api/matches", { method: "POST", body: JSON.stringify(matchPayload(true)) });
    toast(`Match ${saved.number} saved`);
    state.number = clamp(state.number + 1, 1, 999);
    $("#matchNumber").value = state.number;
    resetMatch({ keepTeams: false });
    await refreshEvent();
  } catch (err) {
    toast(err.message, true);
  } finally {
    button.disabled = false;
  }
}

// ───────────────────────── match clock ─────────────────────────
let tickHandle = null;
let lastTick = 0;

const segmentAt = (t) => timeline.find((s) => t >= s.start && t < s.end) || timeline[timeline.length - 1];

function startClock() {
  if (state.elapsed >= totalSeconds) state.elapsed = 0;
  state.running = true;
  lastTick = performance.now();
  tickHandle = setInterval(tick, 100);
  renderClock();
}

function pauseClock() {
  state.running = false;
  clearInterval(tickHandle);
  tickHandle = null;
  renderClock();
}

function tick() {
  const now = performance.now();
  state.elapsed = Math.min(totalSeconds, state.elapsed + (now - lastTick) / 1000);
  lastTick = now;
  const current = segmentAt(state.elapsed);
  if (current.key !== state.segment) {
    state.segment = current.key;
    renderInputs();
    saveDraft();
  }
  if (state.elapsed >= totalSeconds) {
    pauseClock();
    toast("Match over. Set the final tower levels and fouls, then save.");
  }
  renderClock();
  renderRibbon();
}

function renderClock() {
  const e = state.elapsed;
  const inAuto = e < timeline[0].end;
  const remaining = Math.ceil(inAuto ? timeline[0].end - e : totalSeconds - e);
  $("#clock").textContent = fmtClock(Math.max(0, remaining));
  $("#clock").classList.toggle("low", e >= totalSeconds - 10 && e < totalSeconds);

  let phase;
  if (e >= totalSeconds) phase = "Match over";
  else if (e === 0 && !state.running) phase = "Ready";
  else if (inAuto) phase = "Autonomous";
  else phase = `Teleop · ${segmentAt(e).label}`;
  $("#clockPhase").textContent = phase;
  $("#clockToggle").textContent = state.running ? "Pause" : e > 0 && e < totalSeconds ? "Resume" : "Start";
}

// ───────────────────────── building the page ─────────────────────────
function buildRibbon() {
  const ribbon = $("#ribbon");
  ribbon.replaceChildren();
  refs.ribbon = timeline.map((seg) => {
    const pips = h("span", { class: "pips" }, h("i", { class: "pip red on" }), h("i", { class: "pip blue on" }));
    const fill = h("i", { class: "fill" });
    const button = h("button", { class: "seg-btn", type: "button", "data-seg": seg.key, style: `--w:${seg.seconds}`, title: `${seg.label} (${seg.seconds}s)` },
      h("span", { class: "lab" }, seg.label),
      h("span", { class: "sec" }, `${seg.seconds}s`),
      pips, fill);
    ribbon.append(button);
    return { seg, button, fill, red: pips.children[0], blue: pips.children[1] };
  });
}

function buildPanel(side) {
  const root = $("#allianceTpl").content.firstElementChild.cloneNode(true);
  root.dataset.side = side;
  $('[data-role="name"]', root).textContent = side === "red" ? "Red alliance" : "Blue alliance";

  const teamInputs = [0, 1, 2].map((i) => {
    const input = h("input", { inputmode: "numeric", maxlength: 5, list: "teamList", placeholder: `Team ${i + 1}`, "aria-label": `${side} alliance team ${i + 1}` });
    input.addEventListener("input", () => {
      input.value = input.value.replace(/\D/g, "").slice(0, 5);
      state[side].teams[i] = input.value;
      saveDraft();
    });
    return input;
  });
  $('[data-role="teams"]', root).append(...teamInputs);

  const segCells = {};
  const segBox = $('[data-role="segs"]', root);
  for (const seg of timeline) {
    const count = h("b", {}, "0");
    const button = h("button", { class: "seg", type: "button", "data-seg": seg.key, title: `${seg.label}: ${side} FUEL` }, h("span", {}, SHORT[seg.key] || seg.label), count);
    segBox.append(button);
    segCells[seg.key] = { button, count };
  }

  const robotsBox = $('[data-role="robots"]', root);
  robotsBox.append(h("span", { class: "muted small" }, "End of match: level each robot reached (10 / 20 / 30 pts)"));
  const levelButtons = [0, 1, 2].map((robot) => {
    const buttons = [0, 1, 2, 3].map((level) => h("button", {
      class: `lvl${level === 0 ? " none" : ""}`, type: "button",
      "data-robot": robot, "data-level": level,
      "aria-label": `Robot ${robot + 1}: ${level === 0 ? "no climb" : `level ${level}`}`,
    }, level === 0 ? "None" : `L${level}`, level ? h("small", {}, rules.points.teleop_tower[level]) : null));
    robotsBox.append(h("div", { class: "robot" }, h("span", { class: "who" }, `Robot ${robot + 1}`), h("div", { class: "lvls" }, buttons)));
    return buttons;
  });

  root.addEventListener("click", (event) => {
    const button = event.target.closest("button");
    if (!button || !root.contains(button)) return;
    if (button.dataset.fuel) addFuel(side, Number(button.dataset.fuel));
    else if (button.dataset.seg) selectSegment(button.dataset.seg);
    else if (button.dataset.level !== undefined) setLevel(side, Number(button.dataset.robot), Number(button.dataset.level));
    else if (button.closest(".stepper")) {
      const stepper = button.closest(".stepper");
      const direction = button === stepper.firstElementChild ? -1 : 1;
      stepField(side, stepper.dataset.field, Number(stepper.dataset.max), direction);
    }
  });

  refs[side] = {
    root, teamInputs, segCells, levelButtons,
    steppers: Object.fromEntries($$(".stepper", root).map((s) => [s.dataset.field, $("output", s)])),
    hub: $('[data-role="hub"]', root),
    segName: $('[data-role="segName"]', root),
    fuelNow: $('[data-role="fuelNow"]', root),
    note: $('[data-role="inactiveNote"]', root),
    breakdown: $('[data-role="breakdown"]', root),
    rp: $('[data-role="rp"]', root),
  };
  return root;
}

function syncTeamInputs() {
  for (const side of SIDES) refs[side].teamInputs.forEach((input, i) => { input.value = state[side].teams[i] || ""; });
}

// ───────────────────────── rendering ─────────────────────────
const hubIsActive = (side, segment) => (result?.schedule?.[segment]?.[side]) ?? true;

/** Everything that comes straight from the taps, so numbers update instantly. */
function renderInputs() {
  $("#undo").disabled = history.length === 0;
  const current = timeline.find((s) => s.key === state.segment);
  for (const side of SIDES) {
    const ui = refs[side];
    const a = state[side];
    for (const seg of timeline) {
      const cell = ui.segCells[seg.key];
      cell.count.textContent = a.fuel[seg.key] || 0;
      cell.button.classList.toggle("current", seg.key === state.segment);
      cell.button.classList.toggle("inactive", !hubIsActive(side, seg.key));
    }
    ui.segName.textContent = current.label;
    ui.fuelNow.textContent = a.fuel[state.segment] || 0;
    for (const [field, output] of Object.entries(ui.steppers)) output.textContent = a[field];
    ui.levelButtons.forEach((buttons, robot) => buttons.forEach((button, level) => {
      button.classList.toggle("on", a.endgame_tower[robot] === level);
    }));

    const active = hubIsActive(side, state.segment);
    ui.hub.textContent = active ? "HUB active" : "HUB inactive";
    ui.hub.classList.toggle("on", active);
    ui.hub.classList.toggle("off", !active);
    ui.note.hidden = active;
  }
  renderRibbon();
}

function renderRibbon() {
  const currentIndex = timeline.findIndex((s) => s.key === state.segment);
  refs.ribbon.forEach((item, index) => {
    item.button.classList.toggle("current", index === currentIndex);
    item.button.classList.toggle("done", index < currentIndex);
    const progress = index === currentIndex
      ? clamp((state.elapsed - item.seg.start) / item.seg.seconds, 0, 1) * 100
      : index < currentIndex ? 100 : 0;
    item.fill.style.setProperty("--p", `${progress}%`);
    item.red.classList.toggle("on", hubIsActive("red", item.seg.key));
    item.blue.classList.toggle("on", hubIsActive("blue", item.seg.key));
  });
}

function popScore(element, value) {
  if (element.textContent === String(value)) return;
  element.textContent = value;
  element.classList.remove("pop");
  void element.offsetWidth;   // restart the animation
  element.classList.add("pop");
}

function breakdownRow(label, value, cls = "") {
  return h("div", { class: `brow ${cls}`.trim() }, h("span", {}, label), h("span", {}, value));
}

function bonusBar(label, got, progress, threshold) {
  const percent = clamp((progress / threshold) * 100, 0, 100);
  return h("div", { class: "bonus" },
    h("div", { class: "bonus-top" },
      h("span", {}, label),
      got ? h("span", { class: "got" }, "✓ +1 RP") : h("span", {}, `${progress} / ${threshold}`)),
    h("div", { class: `bar${got ? " full" : ""}`, style: `--p:${percent}%` }, h("i")));
}

function renderResult() {
  if (!result) return;
  popScore($("#sbRed"), result.red.total);
  popScore($("#sbBlue"), result.blue.total);
  $("#sbRedRp").textContent = `${result.red.rp.total} RP`;
  $("#sbBlueRp").textContent = `${result.blue.rp.total} RP`;
  // Only ask about a tie once some Auto FUEL has been scored (0-0 at the start isn't a real tie yet).
  $("#tieBanner").hidden = !(result.auto_tie && result.red.fuel.auto.entered + result.blue.fuel.auto.entered > 0);
  $$("#tieBanner [data-pick]").forEach((chip) => {
    chip.style.outline = result.first_inactive === chip.dataset.pick ? "2px solid var(--fuel)" : "";
  });

  for (const side of SIDES) {
    const mine = result[side];
    const ui = refs[side];
    const points = rules.points;
    const th = result.thresholds;

    ui.breakdown.replaceChildren(
      breakdownRow(`Auto FUEL (${mine.fuel.auto.counted})`, mine.auto_fuel_points),
      breakdownRow(`Auto tower (${plural(state[side].auto_tower, "robot")})`, mine.auto_tower_points),
      breakdownRow(`Teleop FUEL (${mine.fuel_counted - mine.fuel.auto.counted})`, mine.teleop_fuel_points),
      breakdownRow("End of match tower", mine.endgame_tower_points),
      breakdownRow(`Fouls from opponent`, mine.foul_points),
      mine.fuel_wasted ? breakdownRow(`FUEL in inactive HUB (${mine.fuel_wasted})`, "0 pts", "muted") : null,
      breakdownRow("Total", mine.total, "total"),
    );

    const outcome = result.winner === "tie" ? "Tie" : result.winner === side ? "Win" : "Loss";
    ui.rp.replaceChildren(
      h("div", { class: "rp-head" }, h("h3", {}, "Ranking points"), h("b", {}, `${mine.rp.total} RP`)),
      h("div", { class: "brow" }, h("span", {}, `Match result: ${outcome}`), h("span", {}, `+${mine.rp.match}`)),
      bonusBar("Energized", mine.rp.energized, mine.progress.energized, th.energized),
      bonusBar("Supercharged", mine.rp.supercharged, mine.progress.supercharged, th.supercharged),
      bonusBar("Traversal (tower pts)", mine.rp.traversal, mine.progress.traversal, th.traversal),
    );
  }
  renderInputs();   // hub status depends on the schedule the server just sent
}

// ───────────────────────── matches, rankings ─────────────────────────
const teamsText = (teams) => (teams.length ? teams.join(" · ") : "—");

function renderMatches() {
  const table = $("#matchTable");
  const matches = eventInfo.matches;
  $("#matchCount").textContent = matches.length;
  if (!matches.length) {
    table.replaceChildren(h("tbody", {}, h("tr", {}, h("td", { class: "empty", colspan: 8 }, "No matches saved yet. Score one on the Live match tab, or load demo data in Setup."))));
    return;
  }
  const head = h("thead", {}, h("tr", {},
    ["Match", "Red alliance", "Red", "Blue", "Blue alliance", "Result", "RP (R–B)", ""].map((t, i) => h("th", { class: i === 2 || i === 3 ? "r" : "" }, t))));
  const body = h("tbody", {}, matches.map((m) => {
    const r = m.result;
    const pill = r.winner === "tie" ? h("span", { class: "pill tie" }, "Tie") : h("span", { class: `pill ${r.winner}` }, `${r.winner} win`);
    const remove = h("button", { class: "icon-btn", type: "button", title: `Delete match ${m.number}`, "aria-label": `Delete match ${m.number}` }, "✕");
    remove.addEventListener("click", () => deleteMatch(m));
    return h("tr", {},
      h("td", {}, h("b", {}, m.number)),
      h("td", { class: "t-red" }, teamsText(m.red.teams)),
      h("td", { class: `r num${r.winner === "red" ? " win" : ""}` }, r.red.total),
      h("td", { class: `r num${r.winner === "blue" ? " win" : ""}` }, r.blue.total),
      h("td", { class: "t-blue" }, teamsText(m.blue.teams)),
      h("td", {}, pill),
      h("td", { class: "num" }, `${r.red.rp.total} – ${r.blue.rp.total}`),
      h("td", { class: "r" }, remove));
  }));
  table.replaceChildren(head, body);
}

async function deleteMatch(match) {
  if (!confirm(`Delete match ${match.number}? Rankings will be recalculated.`)) return;
  try {
    applyEvent(await api(`/api/matches/${match.id}`, { method: "DELETE" }));
    toast(`Match ${match.number} deleted`);
  } catch (err) { toast(err.message, true); }
}

function renderRankings() {
  const rows = eventInfo.standings;
  const table = $("#rankTable");
  const podium = $("#podium");
  podium.replaceChildren();
  if (!rows.length) {
    table.replaceChildren(h("tbody", {}, h("tr", {}, h("td", { class: "empty", colspan: 8 }, "Rankings appear after you save a match with team numbers."))));
    return;
  }
  const names = ["first", "second", "third"];
  rows.slice(0, 3).forEach((row, i) => podium.append(h("div", { class: `pod ${names[i]}` },
    h("div", { class: "place" }, `Rank ${row.rank}`),
    h("div", { class: "team" }, row.team),
    h("div", { class: "stat" }, `${row.avg_rp.toFixed(2)} avg RP · ${row.wins}-${row.losses}-${row.ties}`))));

  const head = h("thead", {}, h("tr", {},
    ["Rank", "Team", "Played", "W-L-T", "Avg RP", "Total RP", "Avg score", "Best"].map((t, i) => h("th", { class: i > 1 ? "r" : "" }, t))));
  const body = h("tbody", {}, rows.map((row) => h("tr", {},
    h("td", {}, h("span", { class: `rank-no${row.rank <= 3 ? ` r${row.rank}` : ""}` }, row.rank)),
    h("td", {}, h("b", {}, row.team)),
    h("td", { class: "r num" }, row.played),
    h("td", { class: "r num" }, `${row.wins}-${row.losses}-${row.ties}`),
    h("td", { class: "r num" }, h("b", {}, row.avg_rp.toFixed(2))),
    h("td", { class: "r num" }, row.ranking_points),
    h("td", { class: "r num" }, row.avg_score.toFixed(1)),
    h("td", { class: "r num" }, row.best_score))));
  table.replaceChildren(head, body);
}

// ───────────────────────── setup & rules ─────────────────────────
function renderSetup() {
  const ev = eventInfo.event;
  $("#eventLine").textContent = `${ev.name} · REBUILT ${rules.season}`;
  if (document.activeElement !== $("#eventName")) $("#eventName").value = ev.name;

  const select = $("#preset");
  if (!select.options.length) {
    for (const p of rules.presets) select.append(h("option", { value: p.key }, p.label));
    select.append(h("option", { value: "custom" }, "Custom…"));
  }
  select.value = ev.preset;

  const custom = ev.preset === "custom";
  const fields = { thEnergized: "energized", thSupercharged: "supercharged", thTraversal: "traversal" };
  for (const [id, key] of Object.entries(fields)) {
    const input = $(`#${id}`);
    input.readOnly = !custom;
    if (document.activeElement !== input) input.value = ev.thresholds[key];
  }
  $("#presetHint").textContent = custom
    ? "Custom values. Match them to Table 6-5 of the current Game Manual."
    : "Values from Table 6-5 of the Game Manual. Pick Custom if your event uses different numbers.";
}

function renderRules() {
  const p = rules.points;
  const rows = [
    ["FUEL in an active HUB", `${p.fuel} pt`],
    ["FUEL in an inactive HUB", "0 pts"],
    [`Auto tower, Level 1 (max ${p.auto_tower_max_robots} robots)`, `${p.auto_tower} pts`],
    ["Teleop tower, Level 1", `${p.teleop_tower[1]} pts`],
    ["Teleop tower, Level 2", `${p.teleop_tower[2]} pts`],
    ["Teleop tower, Level 3", `${p.teleop_tower[3]} pts`],
    ["Minor foul (to opponent)", `${p.minor_foul} pts`],
    ["Major foul (to opponent)", `${p.major_foul} pts`],
    ["Win / Tie (ranking points)", `${p.win_rp} / ${p.tie_rp} RP`],
    ["Each bonus RP (Energized, Supercharged, Traversal)", `${p.bonus_rp} RP`],
  ];
  $("#rulesBody").replaceChildren(
    h("table", { class: "rules-table" }, h("tbody", {}, rows.map(([a, b]) => h("tr", {}, h("td", {}, a), h("td", {}, b))))),
    h("h3", {}, "Match timeline"),
    h("div", { class: "timeline" }, timeline.map((s) => h("span", { class: s.period, style: `--w:${s.seconds}`, title: `${s.label}: ${s.seconds}s` }, `${SHORT[s.key] || s.label} ${s.seconds}s`))),
    h("h3", {}, "How it works"),
    h("ul", { class: "rules-list" }, rules.notes.map((n) => h("li", {}, n))),
    h("h3", {}, "Sources"),
    h("ul", { class: "sources" }, rules.sources.map((s) => h("li", {}, h("a", { href: s.url, target: "_blank", rel: "noopener noreferrer" }, s.title)))),
  );
}

async function postEvent(body) {
  try {
    applyEvent(await api("/api/event", { method: "POST", body: JSON.stringify(body) }));
    requestScore();
  } catch (err) {
    toast(err.message, true);
    renderSetup();
  }
}

// ───────────────────────── data refresh ─────────────────────────
function applyEvent(payload) {
  eventInfo = payload;
  // Teams already in the event show up as suggestions in the team boxes.
  $("#teamList").replaceChildren(...payload.standings.map((row) => h("option", { value: row.team })));
  renderMatches();
  renderRankings();
  renderSetup();
}

async function refreshEvent() {
  applyEvent(await api("/api/event"));
}

// ───────────────────────── wiring ─────────────────────────
function showTab(name) {
  $$(".tab-btn").forEach((b) => {
    const on = b.dataset.tab === name;
    b.classList.toggle("active", on);
    b.setAttribute("aria-selected", String(on));
  });
  $$(".tab-panel").forEach((panel) => {
    const on = panel.id === `tab-${name}`;
    panel.classList.toggle("active", on);
    panel.hidden = !on;
  });
  $(".savebar").hidden = name !== "live";
  window.scrollTo({ top: 0 });
}

function wireControls() {
  $$(".tab-btn").forEach((b) => b.addEventListener("click", () => showTab(b.dataset.tab)));
  $("#clockToggle").addEventListener("click", () => (state.running ? pauseClock() : startClock()));
  $("#clockReset").addEventListener("click", () => {
    pauseClock();
    state.elapsed = 0;
    state.segment = "auto";
    renderClock();
    renderInputs();
    saveDraft();
  });
  $("#ribbon").addEventListener("click", (e) => {
    const button = e.target.closest("[data-seg]");
    if (button) selectSegment(button.dataset.seg);
  });
  $("#tieBanner").addEventListener("click", (e) => {
    const chip = e.target.closest("[data-pick]");
    if (!chip) return;
    state.first_inactive = chip.dataset.pick;
    changed();
  });
  $("#matchNumber").addEventListener("input", (e) => {
    state.number = clamp(parseInt(e.target.value, 10) || 1, 1, 999);
    saveDraft();
  });
  $("#newMatch").addEventListener("click", () => {
    if (confirm("Clear all scores for this match? Team numbers stay.")) resetMatch({ keepTeams: true });
  });
  $("#saveMatch").addEventListener("click", saveMatch);
  $("#undo").addEventListener("click", undo);

  $("#eventName").addEventListener("change", (e) => postEvent({ name: e.target.value }));
  $("#preset").addEventListener("change", (e) => postEvent({ preset: e.target.value }));
  const thresholdInputs = ["thEnergized", "thSupercharged", "thTraversal"].map((id) => $(`#${id}`));
  thresholdInputs.forEach((input) => input.addEventListener("change", () => {
    if (eventInfo.event.preset !== "custom") return;
    const [energized, supercharged, traversal] = thresholdInputs.map((i) => parseInt(i.value, 10));
    postEvent({ preset: "custom", thresholds: { energized, supercharged, traversal } });
  }));

  $("#loadDemo").addEventListener("click", async () => {
    try {
      applyEvent(await api("/api/demo", { method: "POST", body: "{}" }));
      toast("Demo data loaded");
      showTab("rankings");
    } catch (err) { toast(err.message, true); }
  });
  $("#clearAll").addEventListener("click", async () => {
    if (!eventInfo.matches.length) return toast("There are no matches to clear.");
    if (!confirm(`Delete all ${eventInfo.matches.length} matches? This can't be undone.`)) return;
    try {
      applyEvent(await api("/api/matches", { method: "DELETE" }));
      toast("All matches cleared");
    } catch (err) { toast(err.message, true); }
  });

  // Space starts and stops the clock when nothing else has focus.
  document.addEventListener("keydown", (e) => {
    if (e.code === "Space" && document.activeElement === document.body && !$("#tab-live").hidden) {
      e.preventDefault();
      state.running ? pauseClock() : startClock();
    }
  });
}

// ───────────────────────── start ─────────────────────────
async function init() {
  try {
    [rules, eventInfo] = await Promise.all([api("/api/rules"), api("/api/event")]);
  } catch (err) {
    toast(err.message, true);
    return;
  }

  let start = 0;
  timeline = rules.segments.map((s) => {
    const seg = { ...s, start, end: start + s.seconds };
    start = seg.end;
    return seg;
  });
  totalSeconds = start;

  restoreDraft();
  for (const side of SIDES) $("#alliances").append(buildPanel(side));
  buildRibbon();
  syncTeamInputs();
  $("#matchNumber").value = state.number;
  wireControls();
  applyEvent(eventInfo);
  renderRules();
  renderClock();
  renderInputs();
  showTab("live");
  requestScore();
}

init();
