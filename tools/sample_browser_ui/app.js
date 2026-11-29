"use strict";

const byId = (id) => document.getElementById(id);
const player = byId("player");
const table = byId("table");
const search = byId("search");
const order = byId("order");
const rows = byId("rows");
const status = byId("playback");
const programSelect = byId("program");
const mixSelect = byId("mix");
const directionSelect = byId("direction");
const programRange = byId("program-range");
const formRange = byId("form-range");
const directionRange = byId("direction-range");
const tempoSelect = byId("tempo");
const tempoRange = byId("tempo-range");
const moodRange = byId("mood-range");
const mixRange = byId("mix-range");
const moodSelect = byId("mood");
const formSelect = byId("form");
const weighted = byId("weighted");
const reference = byId("reference");
const fit = byId("fit");
const FORWARD = 2;
const HOLD = 3;
const REVERSE = 4;
const playProgram = byId("play-program");
const playLive = byId("play-live");
const livePause = byId("live-pause");
const previous = byId("previous");
const next = byId("next");
const stop = byId("stop-program");
const number = new Intl.NumberFormat();
let catalog;
let selected;
let queue;
let live;
let request = 0;
let planRequest = 0;

function label(kind, index) {
  return `${kind === "normal" ? "Normal" : "Alternate"} ${index}`;
}

function duration(frames) {
  return `${(frames / catalog.rate).toFixed(3)} s`;
}

function updateButtons() {
  previous.disabled = !queue || queue.position === 0;
  next.disabled = !queue || queue.position >= queue.program.samples.length - 1;
  stop.disabled = !queue && !live;
}

function showSelection(kind, item) {
  selected = {kind, id: item.id};
  byId("selection").textContent = label(kind, item.id);
  const progress = queue ? `${queue.program.name} · ${queue.position + 1} / ${queue.program.samples.length} · ` : "";
  byId("details").textContent = `${progress}${duration(item.frames)} · chunk ${number.format(item.chunk)}`;
  updateButtons();
  highlightRows();
}

function playSource(url) {
  const currentRequest = ++request;
  status.textContent = "";
  player.src = mediaPath(url);
  player.play().catch((error) => {
    if (error.name === "AbortError" || currentRequest !== request) return;
    status.textContent = "Playback did not start. Try the player’s Play button.";
  });
}

function showStep(position) {
  queue.position = position;
  showSelection("normal", catalog.normal[queue.program.samples[position]]);
}

function seekStep(position) {
  const time = queue.program.starts[position] / catalog.rate;
  player.currentTime = time;
  showStep(position);
}

function updatePosition() {
  if (!queue) return;
  // Find the last sample start not after the current frame.
  const frame = Math.round(player.currentTime * catalog.rate);
  const starts = queue.program.starts;
  let lo = 0;
  let hi = starts.length;
  while (lo + 1 < hi) {
    const mid = (lo + hi) >> 1;
    if (starts[mid] <= frame) lo = mid;
    else hi = mid;
  }
  if (lo !== queue.position) showStep(lo);
}

function leaveLive() {
  const session = live;
  if (!session) return;
  live = undefined;
  session.finish(false);
  player.hidden = false;
  livePause.hidden = true;
  programSelect.disabled = false;
}

function stopProgram() {
  if (!queue && !live) return;
  leaveLive();
  queue = undefined;
  ++request;
  ++planRequest;
  fit.hidden = true;
  player.pause();
  player.loop = false;
  player.removeAttribute("src");
  player.load();
  selected = undefined;
  byId("selection").textContent = "No sample selected";
  byId("details").textContent = "Choose a sample or play a program.";
  status.textContent = "Program stopped.";
  updateButtons();
  highlightRows();
}

function highlightRows() {
  for (const button of rows.querySelectorAll("button")) {
    const active = selected?.kind === table.value && Number(button.dataset.id) === selected.id;
    button.setAttribute("aria-current", String(active));
    button.closest("tr").classList.toggle("selected", active);
  }
}

function render() {
  if (!catalog) return;
  const kind = table.value;
  const query = search.value.trim();
  const matching = catalog[kind].filter((item) => String(item.id).includes(query));
  if (order.value === "disk") matching.sort((a, b) => a.chunk - b.chunk);
  if (order.value === "length") matching.sort((a, b) => a.frames - b.frames || a.id - b.id);
  const fragment = document.createDocumentFragment();
  for (const item of matching) {
    const row = document.createElement("tr");
    const cell = row.insertCell();
    const button = document.createElement("button");
    button.type = "button";
    button.textContent = `▶  ${label(kind, item.id)}`;
    button.dataset.id = item.id;
    button.addEventListener("click", () => {
      leaveLive();
      queue = undefined;
      ++planRequest;
      fit.hidden = true;
      player.loop = false;
      showSelection(kind, item);
      playSource(`/audio/${kind}/${item.id}.wav`);
    });
    cell.append(button);
    row.insertCell().textContent = duration(item.frames);
    row.insertCell().textContent = number.format(item.chunk);
    fragment.append(row);
  }
  rows.replaceChildren(fragment);
  byId("count").textContent = matching.length === catalog[kind].length
    ? String(matching.length) : `${matching.length} / ${catalog[kind].length}`;
  byId("empty").hidden = matching.length !== 0;
  highlightRows();
}

function programSettings(index, liveMode = false, useReference = reference.checked, scanDirection = null) {
  const scripted = catalog.programs[index];
  const direction = scanDirection ?? Number(directionSelect.value);
  const settings = [
    ["mix", mixSelect.value, catalog.mixLabels],
    ["tempo", tempoSelect.value, catalog.tempoLabels],
    ["mood", moodSelect.value, catalog.moodLabels],
    ["form", formSelect.value === "1" ? "" : formSelect.value, catalog.formLabels],
  ];
  const labels = [scripted.name];
  let path = String(index);
  if (direction !== FORWARD) {
    labels.push(catalog.directionLabels[direction]);
    path += `/direction/${direction}`;
  }
  for (const [slug, value, options] of settings) {
    if (value === "") continue;
    path += `/${slug}/${value}`;
    labels.push(options[Number(value)]);
  }
  if (!useReference && !catalog.portableSelector && weighted.checked) path += "/weighted";
  if (tempoSelect.value !== "" && tempoRange.value !== "0") {
    path += `/slack/${tempoRange.value}`;
  }
  if (moodSelect.value !== "" && moodRange.value !== "0") path += `/mood-range/${moodRange.value}`;
  if (mixSelect.value !== "" && mixRange.value !== "0") path += `/mix-range/${mixRange.value}`;
  if (liveMode && scanDirection === null && directionRange.value !== "0") path += `/direction-range/${directionRange.value}`;
  if (liveMode && programRange.value !== "0") path += `/program-range/${programRange.value}`;
  if (liveMode && formRange.value !== "0") path += `/form-range/${formRange.value}`;
  if (useReference) {
    path += "/reference";
    labels.push("Original selector");
  }
  return {path, labels, direction};
}

playProgram.addEventListener("click", async () => {
  leaveLive();
  updateButtons();
  const currentPlan = ++planRequest;
  const {path, labels, direction} = programSettings(Number(programSelect.value));
  if (reference.checked && direction === HOLD) {
    status.textContent = "Choose Play live or turn off Original selector to use Hold.";
    return;
  }
  let plan;
  try {
    const response = await fetch(mediaPath(`/plan/${path}.json`));
    if (!response.ok) throw new Error("Program plan unavailable");
    plan = await response.json();
  } catch (_) {
    if (currentPlan === planRequest) status.textContent = reference.checked
      ? "The original selector could not complete this plan. Turn it off to use the browser selector."
      : "Could not prepare this program.";
    return;
  }
  if (currentPlan !== planRequest) return;
  const samples = plan.samples;
  if (!samples.length) {
    status.textContent = "This direction skips past the end of the program.";
    return;
  }
  let frame = 0;
  const starts = samples.map((id) => {
    const start = frame;
    frame += catalog.normal[id].frames;
    return start;
  });
  queue = {program: {name: labels.join(" · "), samples, starts}, position: 0};
  player.loop = direction === HOLD;
  const {range, tempo, mood, scripted, mixRange: mixCount} = plan.fallbacks ?? {};
  const fallbacks = [];
  if (range) fallbacks.push(`${range} matched within the Tempo/Mood range`);
  if (tempo) fallbacks.push(`${tempo} matched Tempo only`);
  if (mood) fallbacks.push(`${mood} matched Mood only`);
  if (scripted) fallbacks.push(`${scripted} kept the scripted sample`);
  if (mixCount) fallbacks.push(`${mixCount} matched within the Mix range`);
  fit.hidden = !plan.reference && !plan.selectorMode && fallbacks.length === 0;
  fit.textContent = plan.reference ? "Original DLL choices, using a fixed seed and stationary controls."
    : plan.selectorMode ? "Original selection rules, implemented in the browser player."
    : fallbacks.length ? `Preset adjustments: ${fallbacks.join("; ")}.` : "";
  showStep(0);
  playSource(`/program/${path}.wav`);
});
async function startLive({automatic = false, continuous = !byId("original-interface").hidden} = {}) {
  if (playLive.disabled) return;
  leaveLive();
  ++planRequest;
  ++request;
  queue = undefined;
  fit.hidden = true;
  player.pause();
  player.loop = false;
  player.removeAttribute("src");
  player.load();
  player.hidden = true;
  livePause.textContent = "Pause live";
  livePause.hidden = false;
  const context = new AudioContext();
  // A fresh page can have a suspended AudioContext until the first gesture.
  // Keep the same session so a title click can unlock it without restarting.
  const waitingForGesture = automatic && context.state !== "running";
  if (waitingForGesture) livePause.textContent = "Start audio";
  const useReference = reference.checked;
  const playbackClockChanged = () => document.dispatchEvent(new Event("nwo-live-clock"));
  const session = new LivePlayback(context, scanDirection => programSettings(Number(programSelect.value), true, useReference, scanDirection).path, (step) => {
    const program = catalog.programs[step.program];
    showSelection("normal", catalog.normal[step.sample]);
    const movement = step.direction === undefined ? "" : ` · ${catalog.directionLabels[step.direction]}`;
    const shape = step.form === undefined ? "" : ` · ${catalog.formLabels[step.form]}`;
    byId("details").textContent = `${program.name} · Live${movement}${shape} · script step ${step.position + 1} / ${program.samples.length} · ${duration(catalog.normal[step.sample].frames)}`;
    const tagStatus = ({
      exact: "", range: "Matched within the Tempo/Mood range.", tempo: "Matched Tempo only.",
      mood: "Matched Mood only.", scripted: "No Tempo/Mood match; playing the scripted sample.",
    })[step.match];
    playbackClockChanged();
    document.dispatchEvent(new Event("nwo-live-sample"));
    status.textContent = step.selectorMode === "reference" ? "Original DLL · Continuous until stopped."
      : [tagStatus, step.mixRange ? "Matched within the Mix range." : ""].filter(Boolean).join(" ");
  }, (completed) => {
    if (live !== session) return;
    leaveLive();
    updateButtons();
    if (completed) {
      const program = catalog.programs[session.current?.step.program ?? Number(programSelect.value)];
      status.textContent = `${program.name} finished.`;
    }
  }, (message) => { status.textContent = message; }, playbackClockChanged);
  session.continuous = Boolean(catalog.portableSelector && continuous);
  session.gain.gain.value = player.muted ? 0 : player.volume;
  live = session;
  updateButtons();
  status.textContent = waitingForGesture ? "If audio has not started, use Start audio." : "Buffering live playback…";
  try {
    await context.resume();
    if (live === session) {
      livePause.textContent = "Pause live";
      if (waitingForGesture && !session.current) status.textContent = "Buffering live playback…";
      session.prepare();
    }
  } catch (_) {
    if (live !== session) return;
    leaveLive();
    updateButtons();
    status.textContent = "Live playback could not start.";
  }
}
playLive.addEventListener("click", () => startLive());

livePause.addEventListener("click", async () => {
  if (!live) return;
  const session = live;
  const resume = session.context.state === "suspended";
  try {
    await (resume ? session.context.resume() : session.context.suspend());
    if (live === session) livePause.textContent = resume ? "Pause live" : "Resume live";
  } catch (_) {
    if (live === session) status.textContent = "Could not change live playback state.";
  }
});

for (const control of [programSelect, mixSelect, directionSelect, tempoSelect, moodSelect, formSelect, weighted, tempoRange, moodRange, mixRange, directionRange, programRange, formRange]) {
  control.addEventListener("change", () => { if (live) live.prepare(); });
}

previous.addEventListener("click", () => seekStep(queue.position - 1));
next.addEventListener("click", () => seekStep(queue.position + 1));
stop.addEventListener("click", stopProgram);
player.addEventListener("volumechange", () => {
  if (live) live.gain.gain.value = player.muted ? 0 : player.volume;
});
player.addEventListener("playing", () => { status.textContent = ""; });
player.addEventListener("timeupdate", updatePosition);
player.addEventListener("ended", () => {
  if (queue && player.ended) status.textContent = `${queue.program.name} finished.`;
});
function updateProgramDefaults() {
  const name = catalog.programs[Number(programSelect.value)].name;
  for (const select of [mixSelect, tempoSelect, moodSelect]) {
    select.options[0].textContent = name;
  }
}

programSelect.addEventListener("change", updateProgramDefaults);
player.addEventListener("error", () => {
  if (selected) status.textContent = "Could not load this sample.";
});
table.addEventListener("change", render);
order.addEventListener("change", render);
search.addEventListener("input", render);

(window.nwoCatalogReady ?? fetch("/catalog.json").then((response) => {
  if (!response.ok) throw new Error("Catalog unavailable");
  return response.json();
})).then((data) => {
  catalog = data;
  for (const [index, program] of data.programs.entries()) {
    programSelect.add(new Option(`${program.name} (${program.samples.length} steps)`, String(index)));
  }
  programSelect.selectedIndex = data.programs.findIndex((program) => program.name === "TR-I");
  if (programSelect.selectedIndex < 0) programSelect.selectedIndex = 0;
  updateProgramDefaults();
  for (const [index, name] of data.mixLabels.entries()) {
    mixSelect.add(new Option(name, String(index)));
  }
  for (const [index, name] of data.directionLabels.entries()) {
    directionSelect.add(new Option(name, String(index)));
  }
  for (const [index, name] of data.tempoLabels.entries()) {
    tempoSelect.add(new Option(index === 1 ? `${name} · uses a range` : name, String(index)));
  }
  for (const [index, name] of data.moodLabels.entries()) {
    moodSelect.add(new Option(name, String(index)));
  }
  for (const [index, name] of data.formLabels.entries()) {
    formSelect.add(new Option(name, String(index)));
  }
  formSelect.value = "1";
  formSelect.disabled = tempoSelect.disabled = moodSelect.disabled = false;
  directionSelect.value = String(FORWARD);
  directionSelect.disabled = false;
  mixSelect.disabled = false;
  programSelect.disabled = false;
  byId("reference-control").hidden = !data.referenceSelector;
  playProgram.disabled = false;
  weighted.disabled = Boolean(data.portableSelector);
  weighted.closest("label").hidden = weighted.disabled;
  for (const select of [moodRange, mixRange, directionRange, programRange, formRange]) {
    for (const option of tempoRange.options) select.add(new Option(option.text, option.value));
  }
  tempoRange.disabled = moodRange.disabled = mixRange.disabled = false;
  playLive.disabled = typeof AudioContext === "undefined";
  directionRange.disabled = programRange.disabled = formRange.disabled = playLive.disabled;
  byId("summary").textContent = `${data.normal.length} normal samples · ${data.alternate.length} alternate samples`;
  render();
  document.dispatchEvent(new CustomEvent("nwo-ready", {detail: data}));
  startLive({automatic: true, continuous: true});
}).catch(() => {
  byId("summary").textContent = "Could not load the local sample catalog.";
});
