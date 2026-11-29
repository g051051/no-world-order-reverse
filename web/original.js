"use strict";

document.addEventListener("nwo-ready", ({detail}) => {
  if (!detail.originalArt) return;
  const view = byId("original-interface");
  const screen = byId("original-screen");
  const message = byId("original-status");
  const nowPlaying = byId("original-now");
  const toggle = byId("open-original");
  const realtimeButton = byId("original-realtime");
  const videoHint = byId("original-video-hint");
  const saveButton = byId("original-save");
  const narrationPlayer = byId("original-narration");
  const stopHelp = byId("original-stop-help");
  let narration = null;
  let savedDirection = null;
  let shiftFlavor = null;
  let keyTheme = null;
  let defaultPreview = null;
  const axes = {center: {}, range: {}};
  const videoChoices = ["Swarm", "Title", "Editor", "Blank", "Warp"];
  const flavors = [
    ["Program", "program", 0x731, 0x73f],
    ["Direction", "direction", 0x75b, 0x769],
    ["Form", "form", 0x785, 0x793],
    ["Tempo", "tempo", 0x7af, 0x7bd],
    ["Mood", "mood", 0x7d9, 0x7e7],
    ["Mix", "mix", 0x803, 0x811],
    ["Video", "video", 0x82d, 0x83b],
  ];
  // The selector uses these centers with an open range for scripted playback.
  // The sample browser's extra scripted option is not a native editor row.
  const scriptedCenters = {tempo: "3", mood: "2", mix: "2"};
  const editorChoices = select => Array.from(select.options).filter(option =>
    !option.disabled && !(Object.hasOwn(scriptedCenters, select.id) && option.value === ""));
  const isScripted = select => Object.hasOwn(scriptedCenters, select.id) && select.value === "";
  const editorLabel = (id, option) => id === "program" ? detail.programs[Number(option.value)].name
    : id === "tempo" ? detail.tempoLabels[Number(option.value)] : option.text;
  const editorCenter = select => isScripted(select) ? scriptedCenters[select.id] : select.value;

  function setEditorRange(id, value) {
    const select = byId(id);
    if (isScripted(select)) {
      if (Number(value) === 100) return;
      select.value = editorCenter(select);
      const range = byId(id + "-range");
      range.value = value;
      range.dispatchEvent(new Event("change"));
    } else {
      setControl(byId(id + "-range"), value);
    }
  }

  const help = [
    "Choose a flavor on the left, then click one of its settings in the center.",
    "The green arrows change the selection. The orange arrows widen or narrow its range. The small buttons link the mouse to a setting in real-time mode.",
    "Play or pause, stop, or skip between musical themes using the blue controls on the right.",
  ];
  const backgrounds = {title: 0x6f9, editor: 0x707, credits: 0x715};
  let active = 0;
  let page = "editor";
  let intro = !detail.returning;
  let video = "Editor";
  let videoWidth = 0;
  let videoSeed = 1;
  let videoEpoch = 0;
  const ranges = [0, 25, 50, 75, 100];
  const rangeNames = ["Exact", "Narrow", "Medium", "Wide", "Any"];
  let realTime = false;
  let saving = false;
  let animation = 0;
  let options;
  let pendingBar, pendingFrame = 0;
  let idleTimer, idleTarget;
  const pointer = {x: .5, y: .5};
  const note = (text) => { message.textContent = text; };
  const art = (id) => mediaPath(`/art/${id.toString(16)}.bmp`);
  const controls = () => ["program", "program-range", "direction", "direction-range", "form", "form-range", "tempo", "tempo-range",
    "mood", "mood-range", "mix", "mix-range"].map(byId);
  const setControl = (select, value) => {
    if (select.disabled || select.value === value) return;
    select.value = value;
    select.dispatchEvent(new Event("change"));
  };

  function button(id, label, x, y, width, height, hover, action, selected = null, cadence = 0) {
    const el = document.createElement("button");
    el.id = "art-" + id;
    el.className = "art-control";
    el.type = "button";
    el.title = label;
    el.setAttribute("aria-label", label);
    if (selected !== null) el.setAttribute("aria-pressed", String(selected));
    Object.assign(el.style, {left: `${x / 6.4}%`, top: `${y / 4.8}%`,
      width: `${width / 6.4}%`, height: `${height / 4.8}%`});
    if (hover) {
      const img = new Image();
      img.alt = "";
      img.src = art(hover);
      el.append(img);
    }
    el.addEventListener("click", action);
    if (cadence) repeatWhileHeld(el, action, cadence);
    screen.append(el);
    return el;
  }

  function repeatWhileHeld(button, action, cadence) {
    let timer;
    let held = false;
    let repeated = false;
    let gesture = 0;
    function release() {
      held = false;
      ++gesture;
      clearTimeout(timer);
    }
    button.addEventListener("pointerdown", event => {
      if (event.button !== 0 || !event.isPrimary) return;
      release();
      held = true;
      repeated = false;
      const current = gesture;
      button.setPointerCapture(event.pointerId);
      async function repeat() {
        if (!held || !button.isConnected || current !== gesture) return;
        repeated = true;
        await action();
        if (held && button.isConnected && current === gesture) timer = setTimeout(repeat, cadence);
      }
      repeat();
    });
    for (const type of ["pointerup", "pointercancel", "lostpointercapture"]) {
      button.addEventListener(type, release);
    }
    // Suppress the normal release click after the repeating action already ran.
    button.addEventListener("click", event => {
      if (repeated && event.detail > 0) {
        repeated = false;
        event.stopImmediatePropagation();
      }
    }, true);
  }

  function updateVideoEntry() {
    const showHint = !realTime && page === "editor" && flavors[active][1] === "video";
    const exact = videoWidth === 0;
    realtimeButton.textContent = realTime ? "Leave real-time mode"
      : showHint && exact ? `Enter real-time mode: ${video}` : "Enter real-time mode";
    videoHint.hidden = !showHint;
    if (showHint) {
      const extra = !exact ? "The Video range can pick a different display."
        : video === "Editor" ? "Editor keeps this screen visible and enables any mouse links." : "";
      videoHint.textContent = ["Video changes apply in real-time mode. Use the button above or right-click the editor.", extra]
        .filter(Boolean).join(" ");
    } else {
      videoHint.textContent = "";
    }
  }

  function showOptions() {
    if (page !== "editor") return;
    updateVideoEntry();
    const [name, id] = flavors[active];
    const select = byId(id);
    const values = id === "video" ? videoChoices.map(value => [value, value, false])
      : editorChoices(select).map(option => [option.value, editorLabel(id, option), select.disabled]);
    options.setAttribute("aria-label", name + " options");
    const chosen = select ? editorCenter(select) : video;
    const width = id === "video" ? videoWidth
      : isScripted(select) ? 100 : Number(byId(id + "-range").value);
    const colors = detail.editorRangeColors[width];
    options.style.backgroundImage = colors ? `linear-gradient(to bottom, ${colors.map(
      (rgb, i) => `rgb(${rgb.join(" ")}) ${(i + .5) / colors.length * 100}%`).join(",")})` : "";
    // The native editor keeps its chosen setting centered and rolls the
    // text cyclically instead of moving the gradient away from the center.
    const center = values.findIndex(([value]) => value === chosen);
    const first = (center + 1 + Math.floor(values.length / 2)) % values.length;
    const focused = options.contains(document.activeElement) ? document.activeElement.value : null;
    options.replaceChildren();
    for (let i = 0; i < values.length; i++) {
      const [value, label, disabled] = values[(first + i) % values.length];
      const el = document.createElement("button");
      el.type = "button";
      el.value = value;
      el.textContent = label;
      el.title = label;
      el.disabled = disabled;
      el.setAttribute("aria-pressed", String(value === chosen));
      el.addEventListener("click", () => {
        defaultPreview = null;
        if (select) setControl(select, value);
        else {
          video = value;
          if (realTime) applyVideo();
          showOptions();
        }
        note(select && select.value === value ? `${name}: ${label}` : `Video: ${video}`);
      });
      options.append(el);
    }
    if (focused !== null) [...options.children].find(el => el.value === focused)?.focus({preventScroll: true});
  }

  function clearIdleFlash() {
    clearTimeout(idleTimer);
    idleTarget?.classList.remove("idle-flash");
    idleTarget = null;
  }

  function resetIdleFlash() {
    clearIdleFlash();
    if (page !== "editor" || view.hidden || narration) return;
    const now = performance.now();
    // Native 4de5: idle for more than 100 ten-millisecond ticks.
    // Native 4df8: pulse when bits 3–6 of the absolute tick are clear.
    const nextPulse = Math.ceil((now + 1010) / 1280) * 1280;
    idleTimer = setTimeout(() => {
      idleTarget = screen.querySelector(".art-control:hover")
        ?? byId("art-flavor-" + flavors[active][1]);
      idleTarget?.classList.add("idle-flash");
    }, nextPulse - now);
  }

  function updatePendingBar() {
    pendingFrame = 0;
    if (!pendingBar || page !== "editor" || view.hidden) return;
    const seconds = live?.pendingSeconds() ?? null;
    pendingBar.hidden = seconds === null;
    if (seconds === null) return;
    // 29cf: two seven-pixel strokes under the native 186-pixel panel.
    // At 29f5–2a37 the remaining audio is counted in 10 ms ticks.
    const offset = Math.floor(89 * Math.max(0, Math.min(1000, Math.floor(seconds * 100) - 300)) / 1000);
    pendingBar.style.setProperty("--travel", `${offset / 186 * 100}%`);
    if (live.context.state === "running") pendingFrame = requestAnimationFrame(updatePendingBar);
  }

  function showPendingChange() {
    if (!pendingFrame) updatePendingBar();
  }

  document.addEventListener("nwo-live-clock", showPendingChange);

  function scrollSelection(delta, range = false) {
    defaultPreview = null;
    const [name, id] = flavors[active];
    if (id === "video") {
      if (range) {
        const index = Math.max(0, Math.min(ranges.length - 1, ranges.indexOf(videoWidth) + delta));
        videoWidth = ranges[index];
        note(`Video range: ${rangeNames[index]}`);
      } else {
        video = videoChoices[(videoChoices.indexOf(video) + delta + videoChoices.length) % videoChoices.length];
        note(`Video: ${video}`);
      }
      if (realTime) applyVideo();
      showOptions();
      return;
    }
    const select = byId(range ? `${id}-range` : id);
    if (!select || select.disabled) {
      note(range ? `${name} does not have a range in this player.` : "This control is not available right now.");
      return;
    }
    const choices = editorChoices(select);
    const current = range && isScripted(byId(id)) ? "100" : editorCenter(select);
    const index = choices.findIndex(option => option.value === current);
    const target = range ? Math.max(0, Math.min(choices.length - 1, index + delta))
      : (index + delta + choices.length) % choices.length;
    if (range) setEditorRange(id, choices[target].value);
    else setControl(select, choices[target].value);
    note(`${name}${range ? " range" : ""}: ${range ? choices[target].text : editorLabel(id, choices[target])}`);
  }

  function clickFlavor(index) {
    if (active !== index) {
      defaultPreview = null;
      selectFlavor(index);
      return;
    }
    // 59a2–5a19: a second click swaps the user/default comparison
    // context. Program compares all flavors; the others compare one.
    const affected = index === 0 ? flavors : [flavors[index]];
    const defaults = {program: String(detail.programs.findIndex(p => p.name === "TR-I")),
      direction: String(FORWARD), form: "1", tempo: "", mood: "", mix: "", video: "Editor"};
    if (defaults.program === "-1") defaults.program = "0";
    const saveOrRestore = defaultPreview?.index === index;
    const previous = saveOrRestore ? defaultPreview.values : {};
    for (const [, id] of affected) {
      const select = byId(id);
      const range = byId(id + "-range");
      if (id !== "video" && (!select || select.disabled)) continue;
      const values = id === "video" ? [video, videoWidth] : [select.value, range.value];
      const snapshot = [...values, axes.center[id] || 0, axes.range[id] || 0];
      const [center, width, centerLink, rangeLink] = saveOrRestore
        ? previous[id] ?? snapshot : [defaults[id], 0, 0, 0];
      previous[id] = snapshot;
      if (id === "video") {
        video = center;
        videoWidth = width;
      } else {
        select.value = center;
        range.value = String(width);
      }
      axes.center[id] = centerLink;
      axes.range[id] = rangeLink;
    }
    // Publish the full context together; the playback change listener
    // reads every flavor when it builds its next selection request.
    if (index === 0) programSelect.dispatchEvent(new Event("change"));
    else if (index !== 6) byId(flavors[index][1]).dispatchEvent(new Event("change"));
    if (realTime && (index === 0 || index === 6)) applyVideo();
    defaultPreview = {index, values: previous, isDefault: !saveOrRestore || !defaultPreview.isDefault};
    showOptions();
    updateAxes();
    note(`${flavors[index][0]}: ${defaultPreview.isDefault ? "default" : "user"} settings.`);
  }

  function cycleAxis(type) {
    defaultPreview = null;
    const [name, id] = flavors[active];
    if (type === "range" && id !== "video" && !byId(`${id}-range`)) {
      note(`${name} does not have a range in this player.`);
      return;
    }
    const mode = ((axes[type][id] || 0) + 1) % 3;
    axes[type][id] = mode;
    updateAxes();
    note(`${name} ${type === "range" ? "range" : "selection"} mouse link: ${["off", "vertical", "horizontal"][mode]}.`);
  }

  function updateAxes() {
    const id = flavors[active][1];
    for (const [type, images] of [["center", [0x88f, 0x89d, 0x8b9]], ["range", [0x90d, 0x91b, 0x937]]]) {
      const value = axes[type][id] || 0;
      const el = byId("art-axis-" + type);
      if (!el) continue;
      el.querySelector("img").src = art(images[value]);
      el.setAttribute("aria-pressed", String(value !== 0));
    }
  }

  function selectFlavor(index) {
    active = index;
    flavors.forEach(([name, id, hover, pressed], i) => {
      const el = byId("art-flavor-" + id);
      el.setAttribute("aria-pressed", String(i === active));
      el.querySelector("img").src = art(i === active ? pressed : hover);
    });
    showOptions();
    updateAxes();
  }

  function demoTarget(request, column, row) {
    if (request.page === "credits" && row === 0)
      return ["editor", ...request.slots.map(slot => "slot-" + slot), "exit"][column];
    if (page !== "editor") return;
    if (column === 0 && flavors[row]) return "flavor-" + flavors[row][1];
    if (column === 1) return ["up", "axis-center", "down", "widen", "axis-range", "narrow", "help-1"][row];
    if (column === 2) return ["credits", "play", "stop", "previous", "next", "help-2"][row];
  }

  function clearDemo(request) {
    request.highlight?.classList.remove("help-point", "help-press");
    request.highlight = null;
    request.caption?.remove();
    request.caption = null;
  }

  function animateDemo(request, clips) {
    const update = () => {
      if (narration !== request) return;
      const time = narrationPlayer.currentTime;

      let target = request.target, pressed = false, caption = "", flavor = request.flavor;
      const values = new Map(), widths = new Map();
      if (page === request.page) {
        for (const clip of clips) {
          if (clip.start > time) break;
          const elapsed = Math.floor((time - clip.start) * 100 + 1e-6) / 100;
          for (const event of clip.events) {
            if (event.at > elapsed || event.at >= clip.duration) break;
            if (event.action === "point") {
              target = demoTarget(request, event.column, event.row);
              if (page === "editor" && event.column === 0) flavor = event.row;
            } else if (event.action === "press") {
              pressed = elapsed < Math.min(event.until, clip.duration);
            } else if (event.action === "restore") {
              target = request.target;
              flavor = request.flavor;
            } else if (event.action === "value") values.set(event.flavor, event.value);
            else if (event.action === "range") widths.set(event.flavor, event.value);
          }
        }
      } else target = undefined;
      if (flavors[flavor] && (values.has(flavor) || widths.has(flavor))) {
        const [name, id] = flavors[flavor];
        const value = values.get(flavor);
        const choices = id === "video" ? videoChoices
          : editorChoices(byId(id)).map(option => editorLabel(id, option));
        const info = [];
        if (value !== undefined) info.push(choices[value] ?? String(value));
        if (widths.has(flavor)) info.push(`${widths.get(flavor)}% range`);
        caption = `Demo: ${name}: ${info.join(", ")}`;
      }
      const button = target ? byId("art-" + target) : null;
      if (request.highlight !== button || request.caption?.textContent !== (caption || undefined)) {
        clearDemo(request);
        request.highlight = button;
        if (caption) {
          request.caption = document.createElement("span");
          request.caption.className = "help-caption";
          request.caption.textContent = caption;
          screen.append(request.caption);
        }
      }
      button?.classList.add("help-point");
      button?.classList.toggle("help-press", pressed);
      request.frame = requestAnimationFrame(update);
    };
    update();
  }

  async function narrate(text, name, argument = null, slots = []) {
    note(text);
    const held = narration ? narration.held : {
      live, liveRunning: live?.context.state === "running",
      fixedRunning: Boolean(player.src && !player.paused),
    };
    if (narration) {
      cancelAnimationFrame(narration.frame);
      narration.lamp?.classList.remove("help-lamp");
      clearDemo(narration);
    }
    clearIdleFlash();
    const target = ({flavors: "help-0", editor: "help-1", transport: "help-2", credits: "credits-help"})[name];
    const lamp = byId("art-" + target);
    lamp?.style.setProperty("--help-phase", `-${(performance.now() + 20) % 640}ms`);
    lamp?.classList.add("help-lamp");
    const request = {held, page, flavor: active, target, lamp, slots};
    narration = request;
    stopHelp.hidden = false;
    try {
      if (held.liveRunning && held.live === live) await live.context.suspend();
      if (narration !== request) return;
      if (held.fixedRunning) player.pause();
      narrationPlayer.muted = player.muted;
      narrationPlayer.volume = player.volume;
      const path = `/help/${name}${argument === null ? "" : "/" + argument}`;
      // Request the demo before starting the audio, so its first cue is
      // available without waiting for a second request after playback starts.
      const demo = fetch(mediaPath(path + ".json")).then(response => response.ok ? response.json() : null)
        .then(clips => { if (clips && narration === request) animateDemo(request, clips); })
        .catch(() => {});
      narrationPlayer.src = mediaPath(path + ".wav");
      await narrationPlayer.play();
      await demo;
    } catch (_) {
      if (narration !== request) return;
      await finishHelp(true);
      note(text + " Spoken help could not play.");
    }
  }

  async function finishHelp(resume) {
    if (!narration) return;
    const {held} = narration;
    cancelAnimationFrame(narration.frame);
    narration.lamp?.classList.remove("help-lamp");
    clearDemo(narration);
    narration = null;
    resetIdleFlash();
    narrationPlayer.pause();
    narrationPlayer.removeAttribute("src");
    narrationPlayer.load();
    stopHelp.hidden = true;
    if (!resume) return;
    try {
      if (held.liveRunning && held.live === live) await live.context.resume();
      else if (held.fixedRunning && player.src) await player.play();
    } catch (_) {
      note("Playback is paused. Use Play to resume.");
    }
  }

  stopHelp.addEventListener("click", () => finishHelp(true));
  narrationPlayer.addEventListener("ended", () => finishHelp(true));

  function stopOriginal() {
    finishHelp(false);
    stop.click();
  }

  function playPause() {
    if (narration) {
      finishHelp(true);
      return;
    }
    if (live) livePause.click();
    else if (player.src && !player.ended) {
      if (player.paused) player.play().catch(() => note("Playback did not start."));
      else player.pause();
    } else if (!playLive.disabled) playLive.click();
    else playProgram.click();
  }

  async function skip(delta) {
    await finishHelp(true);
    if (live) {
      const session = live;
      if (session.context.state === "suspended") {
        try {
          await session.context.resume();
          if (live !== session) return;
          livePause.textContent = "Pause live";
        } catch (_) {
          note("Could not resume playback to skip.");
          return;
        }
      }
      return session.prepare(delta);
    }
    else {
      const control = delta < 0 ? previous : next;
      if (!control.disabled) control.click();
      else note("There is no playable entry in that direction.");
    }
  }

  function themeGesture(delta) {
    let session, didScan = false;
    const timer = setTimeout(() => {
      if (view.hidden) return;
      session = live;
      didScan = session?.startScan(delta > 0 ? FORWARD : REVERSE) ?? false;
    }, 1000);
    return () => {
      clearTimeout(timer);
      if (didScan) session.endScan();
      return didScan;
    };
  }

  function themeButton(id, label, y, icon, delta) {
    let finish, scanned = false;
    const el = button(id, label, id === "next" ? 506 : 505, y, 97, 35, icon, event => {
      if (!scanned || event.detail === 0) skip(delta);
      scanned = false;
    });
    el.addEventListener("pointerdown", event => {
      if (event.button !== 0 || !event.isPrimary) return;
      finish?.();
      scanned = false;
      el.setPointerCapture(event.pointerId);
      finish = themeGesture(delta);
    });
    for (const type of ["pointerup", "pointercancel", "lostpointercapture"]) {
      el.addEventListener(type, () => {
        if (finish) scanned = finish();
        finish = null;
      });
    }
  }

  function showEditor() {
    flavors.forEach(([name, id, hover, pressed], i) => {
      button("flavor-" + id, name, 41, 40 + i * 50, 183, 40,
        i === active ? pressed : hover, () => clickFlavor(i), i === active);
    });
    options = document.createElement("div");
    options.className = "options";
    options.setAttribute("role", "group");
    screen.append(options);
    pendingBar = document.createElement("div");
    pendingBar.className = "pending-range";
    pendingBar.setAttribute("role", "status");
    pendingBar.setAttribute("aria-label", "Playback setting change pending at a sample boundary");
    pendingBar.hidden = true;
    screen.append(pendingBar);
    button("up", "Previous flavor value", 297, 202, 128, 20, 0x881, () => scrollSelection(-1), null, 300);
    button("axis-center", "Cycle mouse link for selection", 349, 228, 22, 19, 0x88f, () => cycleAxis("center"), false);
    button("down", "Next flavor value", 296, 252, 128, 20, 0x8e3, () => scrollSelection(1), null, 300);
    button("widen", "Widen range", 296, 282, 128, 20, 0x8ff, () => scrollSelection(1, true), null, 750);
    button("axis-range", "Cycle mouse link for range", 349, 308, 22, 19, 0x90d, () => cycleAxis("range"), false);
    button("narrow", "Narrow range", 295, 332, 128, 20, 0x961, () => scrollSelection(-1, true), null, 750);
    button("credits", "Credits and memory settings", 508, 42, 88, 167, 0x999, () => setPage("credits"));
    button("play", "Play or pause", 505, 233, 97, 35, 0x9b5, playPause);
    button("stop", "Stop", 505, 271, 97, 35, 0x9df, stopOriginal);
    themeButton("previous", "Previous theme", 309, 0xa09, -1);
    themeButton("next", "Next theme", 347, 0xa33, 1);
    [[114, 413, 0x857], [342, 414, 0x97d], [536, 414, 0xa5d]].forEach(([x, y, id], i) => {
      button(`help-${i}`, `Help: ${["flavors", "editor", "playback"][i]}`, x, y, 36, 31, id,
        () => narrate(help[i], ["flavors", "editor", "transport"][i], i === 1 ? active : null));
    });
    showOptions();
    updateAxes();
  }

  function slot(index, save) {
    const key = "nwo-memory-" + index;
    try {
      if (save) {
        localStorage.setItem(key, JSON.stringify({
          values: Object.fromEntries(controls().map(control => [control.id, control.value])),
          video, videoWidth, axes,
        }));
        saving = false;
        saveButton.textContent = "Save settings to a slot";
        note(`Saved settings to slot ${index}.`);
      } else {
        const value = localStorage.getItem(key);
        if (!value) {
          note(`Slot ${index} is empty. Hold it or choose Save settings first.`);
          return;
        }
        const settings = JSON.parse(value);
        defaultPreview = null;
        savedDirection = null;
        for (const control of controls()) {
          if (!control.disabled && Array.from(control.options).some(o => o.value === settings.values[control.id])) {
            setControl(control, settings.values[control.id]);
          }
        }
        video = videoChoices.includes(settings.video) ? settings.video : "Editor";
        videoWidth = ranges.includes(settings.videoWidth) ? settings.videoWidth : 0;
        Object.assign(axes, settings.axes);
        note(`Restored settings from slot ${index}.`);
      }
    } catch (_) {
      note("Could not access saved settings in this browser.");
    }
  }

  function showCredits() {
    button("editor", "Return to editor", 79, 354, 110, 30, 0xa79, () => setPage("editor"));
    for (let i = 1; i <= 5; i++) {
      let timer, held = false;
      const el = button("slot-" + i, "Memory slot " + i, 203 + 50 * (i - 1), 354, 32, 28, 0xa95,
        event => {
          if (!held) slot(i, saving || event.shiftKey);
          held = false;
        });
      el.addEventListener("pointerdown", () => {
        held = false;
        timer = setTimeout(() => { held = true; slot(i, true); }, 1000);
      });
      for (const type of ["pointerup", "pointercancel", "pointerleave"]) {
        el.addEventListener(type, () => clearTimeout(timer));
      }
    }
    button("exit", "Exit original interface", 450, 354, 110, 30, 0xab1, () => {
      finishHelp(false);
      stop.click();
      if (player.src) player.pause();
      closeView();
    });
    button("credits-help", "Help: memory slots", 302, 414, 36, 31, 0xacd,
      () => {
        const slots = [1, 2, 3, 4, 5].filter(i => localStorage.getItem("nwo-memory-" + i));
        narrate("Click a slot to recall settings. Hold it, Shift-click, or use Save settings to store them.",
          "credits", slots.length, slots);
      });
  }

  function setPage(value) {
    cancelAnimationFrame(animation);
    cancelAnimationFrame(pendingFrame);
    pendingFrame = 0;
    pendingBar = null;
    clearIdleFlash();
    page = value;
    updateVideoEntry();
    screen.dataset.page = value;
    screen.replaceChildren();
    screen.style.backgroundImage = backgrounds[page] ? `url(${art(backgrounds[page])})` : "none";
    saveButton.hidden = page !== "credits";
    if (page !== "credits") {
      saving = false;
      saveButton.textContent = "Save settings to a slot";
    }
    if (page === "editor") {
      showEditor();
      resetIdleFlash();
      showPendingChange();
    }
    if (page === "credits") showCredits();
    if (page === "title") button("title-enter", "Open main player", 0, 0, 640, 480, null, () => {
      if (!intro) return toggleRealtimeOrEditor();
      intro = false;
      view.removeAttribute("data-intro");
      setPage("editor");
      // A trusted click/keyboard activation also unlocks Web Audio on
      // browsers that did not allow the startup attempt.
      if (live?.context.state === "suspended") livePause.click();
      else if (!live) playPause();
      byId("art-flavor-program").focus({preventScroll: true});
    });
    if (page === "blank") button("blank-return", "Return to editor", 0, 0, 640, 480, null, toggleRealtimeOrEditor);
    if (page === "swarm" || page === "warp") showEffect();
  }

  function toggleRealtimeOrEditor() {
    if (realTime) toggleRealtime();
    else setPage("editor");
  }

  async function applyVideo() {
    const current = ++videoEpoch;
    let choice = video;
    if (videoWidth) {
      try {
        const response = await fetch(mediaPath(`/video-choice/${videoChoices.indexOf(video)}/${videoWidth}/${videoSeed}.json`));
        if (!response.ok) throw Error("Could not choose a Video mode");
        const result = await response.json();
        if (!realTime || current !== videoEpoch) return;
        videoSeed = result.seed;
        choice = videoChoices[result.choice];
      } catch (_) {
        if (!realTime || current !== videoEpoch) return;
      }
    }
    if (!realTime || current !== videoEpoch) return;
    if (page !== choice.toLowerCase()) setPage(choice.toLowerCase());
    note(`Real-time mode: ${choice}. Right-click or press Escape to return.`);
  }

  function toggleRealtime() {
    realTime = !realTime;
    updateVideoEntry();
    if (realTime) applyVideo();
    else {
      ++videoEpoch;
      setPage("editor");
      note("Returned to the editor.");
    }
  }

  function showEffect() {
    const canvas = document.createElement("canvas");
    canvas.width = 640;
    canvas.height = 480;
    screen.append(canvas);
    const ctx = canvas.getContext("2d");
    const swarm = page === "swarm";
    const Model = swarm ? SwarmEffect : WarpEffect;
    const coords = () => [Math.round(pointer.x * 639), Math.round(pointer.y * 479)];
    const model = new Model(videoSeed, ...coords());
    const interval = swarm ? 5 : 3;
    let paintedTick = -Infinity;
    animation = requestAnimationFrame(function draw(time) {
      // The DLL measures from the last actual draw, not from a repeating
      // deadline. A slow paint does not advance extra unseen frames.
      const tick = Math.floor(time / 10);
      if (tick - paintedTick >= interval) {
        const rects = model.advance(...coords());
        paintedTick = tick;
        ctx.fillStyle = "#000";
        ctx.fillRect(0, 0, canvas.width, canvas.height);
        for (const [left, top, width, height, r, g, b] of rects) {
          ctx.fillStyle = `rgb(${r} ${g} ${b})`;
          ctx.fillRect(left, top, width, height);
        }
      }
      animation = requestAnimationFrame(draw);
    });
    button("effect-return", "Return to editor", 0, 0, 640, 480, null, toggleRealtime);
  }

  function closeView() {
    ++videoEpoch;
    restoreShiftFlavor();
    keyTheme?.finish();
    keyTheme = null;
    if (live && live.scanDirection !== null) live.endScan();
    finishHelp(true);
    cancelAnimationFrame(animation);
    cancelAnimationFrame(pendingFrame);
    pendingFrame = 0;
    clearIdleFlash();
    realTime = false;
    view.hidden = true;
    byId("browser-header").hidden = byId("browser-deck").hidden = byId("browser-catalog").hidden = false;
    toggle.hidden = false;
    toggle.focus();
  }

  function openView(nextPage) {
    view.hidden = false;
    byId("browser-header").hidden = byId("browser-deck").hidden = byId("browser-catalog").hidden = true;
    toggle.hidden = true;
    setPage(nextPage);
    note("Original editor. Click controls directly.");
    updateNowPlaying();
  }

  toggle.addEventListener("click", () => {
    openView("editor");
    byId("art-flavor-program").focus({preventScroll: true});
  });
  byId("original-return").addEventListener("click", closeView);
  realtimeButton.addEventListener("click", toggleRealtime);
  saveButton.addEventListener("click", () => {
    saving = !saving;
    saveButton.textContent = saving ? "Cancel save" : "Save settings to a slot";
    note(saving ? "Choose a slot to save the current settings." : "Save canceled.");
  });
  screen.addEventListener("contextmenu", event => {
    event.preventDefault();
    if (!intro) toggleRealtime();
  });
  document.addEventListener("nwo-live-sample", () => {
    // 4a09/53cf: the native real-time mode redraws its Video choice
    // at the audible sample boundary, not at the decoder's commit point.
    if (realTime && videoWidth && !narration) applyVideo();
  });

  function toggleDirectionHold() {
    const width = byId("direction-range");
    const value = directionSelect.value;
    if (directionSelect.disabled || width.disabled) return;
    if (Number(value) === HOLD && width.value === "0") {
      if (!savedDirection) return;
      directionSelect.value = savedDirection.value;
      width.value = savedDirection.width;
      savedDirection = null;
    } else {
      savedDirection = {value, width: width.value};
      directionSelect.value = String(HOLD);
      width.value = "0";
    }
    // Set both values before emitting change, so the selector never sees
    // a transient Hold with the old range.
    directionSelect.dispatchEvent(new Event("change"));
    defaultPreview = null;
    if (page === "editor") {
      shiftFlavor = active;
      selectFlavor(flavors.findIndex(([, id]) => id === "direction"));
    }
    note(`Direction: ${directionSelect.selectedOptions[0].text}.`);
  }

  function restoreShiftFlavor() {
    if (shiftFlavor !== null && !view.hidden && page === "editor" && flavors[active][1] === "direction") {
      selectFlavor(shiftFlavor);
    }
    shiftFlavor = null;
  }

  document.addEventListener("keyup", event => {
    if (event.key === "Shift") restoreShiftFlavor();
    if (keyTheme?.key === event.key) {
      const {finish, delta} = keyTheme;
      keyTheme = null;
      if (!finish() && !view.hidden) skip(delta);
    }
  });
  window.addEventListener("blur", () => {
    restoreShiftFlavor();
    keyTheme?.finish();
    keyTheme = null;
  });
  document.addEventListener("keydown", event => {
    if (view.hidden || intro || event.altKey || event.ctrlKey || event.metaKey || event.isComposing ||
        event.target.closest?.("input, select, textarea, [contenteditable=true]")) return;
    if (event.key === "Escape" && realTime) {
      event.preventDefault();
      toggleRealtime();
      return;
    }
    if (event.key === "ArrowLeft" || event.key === "ArrowRight") {
      event.preventDefault();
      if (!event.repeat && !keyTheme) {
        const delta = event.key === "ArrowRight" ? 1 : -1;
        keyTheme = {key: event.key, delta, finish: themeGesture(delta)};
      }
      return;
    }
    const action = {ArrowUp: playPause, ArrowDown: stopOriginal}[event.key];
    if (action) {
      event.preventDefault();
      if (!event.repeat) action();
    } else if (event.key === "Shift" && !event.repeat && page !== "credits" && !narration) {
      toggleDirectionHold();
    } else if (/^[1-7]$/.test(event.key) && !event.repeat) {
      // The DLL sends the same 16-bit word for both channels (2c42–2d02).
      // Scale the player's own gain, leaving the browser/OS mixer unchanged.
      const value = (8 + Number(event.key)) / 15;
      player.volume = value;
      narrationPlayer.volume = value;
      note(`Volume: ${event.key} of 7.`);
    }
  });
  for (const type of ["pointermove", "pointerleave", "click", "keydown"]) {
    screen.addEventListener(type, resetIdleFlash);
  }
  screen.addEventListener("pointermove", event => {
    const rect = screen.getBoundingClientRect();
    pointer.x = videoClamp((event.clientX - rect.left) / rect.width, 1);
    pointer.y = videoClamp((event.clientY - rect.top) / rect.height, 1);
    if (!realTime) return;
    for (const [type, links] of Object.entries(axes)) {
      for (const [id, mode] of Object.entries(links)) {
        if (!mode) continue;
        const value = mode === 1 ? pointer.y : pointer.x;
        if (id === "video") {
          const values = type === "range" ? ranges : videoChoices;
          const index = Math.max(0, Math.min(values.length - 1, Math.floor(value * values.length)));
          if (type === "range" && videoWidth !== values[index]) {
            videoWidth = values[index];
            applyVideo();
          } else if (type === "center" && video !== values[index]) {
            video = values[index];
            applyVideo();
          }
          showOptions();
          continue;
        }
        const control = byId(type === "range" ? `${id}-range` : id);
        if (!control || control.disabled) continue;
        const choices = editorChoices(control);
        const index = Math.max(0, Math.min(choices.length - 1, Math.floor(value * choices.length)));
        if (type === "range") setEditorRange(id, choices[index].value);
        else setControl(control, choices[index].value);
      }
    }
  });
  for (const control of controls()) control.addEventListener("change", () => {
    if (!view.hidden && page === "editor") {
      showOptions();
      showPendingChange();
    }
  });
  const activeSample = byId("selection");
  const details = byId("details");
  function updateNowPlaying() {
    nowPlaying.textContent = activeSample.textContent === "No sample selected"
      ? "" : `${activeSample.textContent} · ${details.textContent}`;
  }
  const playbackDetails = new MutationObserver(updateNowPlaying);
  for (const element of [activeSample, details]) playbackDetails.observe(element, {childList: true});
  const playbackStatus = byId("playback");
  new MutationObserver(() => {
    if (!view.hidden && playbackStatus.textContent) note(playbackStatus.textContent);
  }).observe(playbackStatus, {childList: true});
  view.toggleAttribute("data-intro", intro);
  openView(intro ? "title" : "editor");
});
