"use strict";

const mediaPath = window.nwoMediaPath ?? (path => path);

// Windows CD waveOut ring: 60 blocks of 1,890 frames at 37,800 Hz.
// For a sample that ends inside a block, selection can happen when that
// block becomes writable, before the corresponding audio is heard.
const nativeBlockSeconds = .05;
const nativeQueueBlocks = 60;
const webAudioLead = .015;
const nativeCommitTime = (boundary, origin) => origin + nativeBlockSeconds * (
  Math.ceil((boundary - origin) / nativeBlockSeconds - 1e-7) - nativeQueueBlocks
);

class LivePlayback {
  constructor(context, readPath, onStep, onDone, onStatus, onClock = () => {}) {
    this.context = context;
    this.readPath = readPath;
    this.onStep = onStep;
    this.onDone = onDone;
    this.onStatus = onStatus;
    this.onClock = onClock;
    this.queue = [];
    this.scanDirection = null;
    this.gain = context.createGain();
    this.gain.connect(context.destination);
    this.context.addEventListener("statechange", () => {
      this.onClock();
      if (this.context.state === "running") {
        this.prepare();
        this.armScan();
      } else {
        clearTimeout(this.timer);
        clearTimeout(this.scanTimer);
      }
    });
  }

  get next() { return this.queue[0]; }

  committed(slot) {
    return this.context.currentTime >= slot.commitAt;
  }

  lastCommitted() {
    for (let i = this.queue.length - 1; i >= 0; --i) {
      if (this.committed(this.queue[i])) return this.queue[i];
    }
    return this.current;
  }

  async prepare(jump = 0, restart = false) {
    const instant = Boolean(jump || restart);
    if (this.closed || (instant && !this.current)) return;
    const settingsPath = this.readPath(this.scanDirection);
    const reserved = this.request?.replacing;
    if (!instant && reserved && this.queue.includes(reserved) && this.committed(reserved)) {
      // Give an edit made before the cutoff its reserved slot. A later
      // edit will be evaluated from that slot once its audio is ready.
      return;
    }
    const anchor = instant ? this.current : this.lastCommitted();
    const next = this.queue[this.queue.indexOf(anchor) + 1];
    if (!instant && (
      (this.request?.instant) ||
      (this.request && this.request.anchor === anchor && this.request.settingsPath === settingsPath) ||
      (this.endPlan && this.endPlan.anchor === anchor && this.endPlan.settingsPath === settingsPath)
    )) return;
    if (!instant && next?.settingsPath === settingsPath) {
      this.request = null;
      this.armCommit(next);
      return;
    }

    const request = {anchor, settingsPath, instant, restart, replacing: instant ? null : next};
    this.endPlan = null;
    this.request = request;
    const token = anchor?.step.selectorState;
    const cursor = token ? new URLSearchParams({state: token}) : anchor ? new URLSearchParams({
      at: anchor.step.position, fraction: anchor.step.fraction,
      history: anchor.history.join(","), from: anchor.step.program, cursor: anchor.step.cursor,
    }) : null;
    if (cursor && jump) cursor.set("jump", jump);
    if (cursor && anchor.step.seed !== undefined) cursor.set("seed", anchor.step.seed);
    const params = cursor ?? new URLSearchParams();
    if (this.continuous || (token && this.scanDirection !== null)) params.set("continuous", "1");
    const query = params.size ? "?" + params : "";
    const active = () => !this.closed && this.request === request
      && (instant || !anchor || anchor === this.current || this.queue.includes(anchor));

    try {
      const response = await fetch(mediaPath(`/live/${settingsPath}.json${query}`));
      if (!response.ok) throw Error("Live selection failed");
      const step = await response.json();
      if (!active()) return;
      const buffer = step ? await this.load(step.sample) : null;
      if (!active()) return;
      const index = this.queue.indexOf(anchor) + 1;
      if (!instant && this.queue[index]?.start <= this.context.currentTime + webAudioLead) {
        // The selection was allowed when requested, but its PCM did not get
        // here in time. Keep the scheduled audio rather than insert a gap.
        this.request = null;
        this.armCommit(this.queue[index]);
        return;
      }
      if (!step) {
        this.request = null;
        if (instant) {
          this.onStatus("There is no playable entry in that direction.");
          this.prepare();
          return;
        }
        this.removeQueueAfter(index);
        this.endPlan = {anchor, settingsPath};
        this.onClock();
        if (!anchor || anchor.ended) this.finish();
        return;
      }
      // A natural transition while the destination is buffering must not
      // cancel an explicit skip. The target was chosen from the sample
      // audible at the gesture; cut whatever is audible when it is ready.
      this.removeQueueAfter(instant ? 0 : index);
      this.endPlan = null;
      if (instant && this.current && !this.current.ended) this.stopSlot(this.current);
      const earliest = this.context.currentTime + webAudioLead;
      const when = !instant && anchor && !anchor.ended ? Math.max(anchor.end, earliest) : earliest;
      const source = this.context.createBufferSource();
      source.buffer = buffer;
      source.connect(this.gain);
      if (!anchor || instant || anchor.ended) this.origin = when;
      const slot = {
        step, source, settingsPath, start: when, end: when + buffer.duration,
        commitAt: nativeCommitTime(when, this.origin),
        history: [...(anchor?.history ?? []), step.sample].slice(-4),
      };
      source.onended = () => this.ended(slot);
      source.start(when);
      this.request = null;
      if (instant || !anchor || anchor.ended) this.enter(slot);
      else {
        this.queue.push(slot);
        this.onClock();
        this.armCommit(slot);
      }
    } catch (_) {
      if (!active()) return;
      this.request = null;
      this.onStatus(this.next ? "Could not buffer the change; keeping the scheduled audio."
        : "Could not buffer a live sample.");
      if (instant) this.prepare();
      else if (!anchor || anchor.ended) this.finish(false);
      else if (!this.next) this.failed = anchor;
      else this.armCommit(this.queue.at(-1));
    }
  }

  armCommit(slot) {
    clearTimeout(this.timer);
    if (this.closed || this.context.state !== "running") return;
    const delay = Math.max(0, (slot.commitAt - this.context.currentTime) * 1000);
    this.timer = setTimeout(() => {
      if (!this.queue.includes(slot)) return;
      if (!this.committed(slot)) return this.armCommit(slot);
      if (this.request?.replacing === slot) return;
      this.onClock();
      this.prepare();
    }, Math.max(1, delay));
  }

  pendingSeconds() {
    if (this.closed || this.context.state !== "running" || !this.current || this.current.ended) return null;
    const settingsPath = this.readPath(this.scanDirection);
    const committed = this.lastCommitted();
    // The DLL erases the indicator when it selects the new audio, not when
    // the selected sample becomes audible. Include any already committed
    // intervening audio in the countdown to the next undecided boundary.
    if (committed.settingsPath === settingsPath ||
        (this.endPlan?.anchor === committed && this.endPlan.settingsPath === settingsPath)) return null;
    const elapsed = Math.max(0, this.context.currentTime - this.origin);
    const countedThrough = this.origin + Math.floor(elapsed / nativeBlockSeconds) * nativeBlockSeconds;
    return Math.max(0, committed.end - countedThrough);
  }

  async load(sample) {
    if (this.cached?.sample === sample) return this.cached.buffer;
    const response = await fetch(mediaPath(`/audio/normal/${sample}.wav`));
    if (!response.ok) throw Error("Sample unavailable");
    const buffer = await this.context.decodeAudioData(await response.arrayBuffer());
    if (!this.closed) this.cached = {sample, buffer};
    return buffer;
  }

  enter(slot) {
    this.current = slot;
    this.failed = null;
    this.onStep(slot.step);
    this.prepare();
    this.armScan();
  }

  ended(slot) {
    if (this.closed || slot !== this.current) return;
    slot.ended = true;
    if (this.next) {
      this.enter(this.queue.shift());
    } else if (!this.request?.instant && (this.endPlan?.anchor === slot || this.failed === slot)) {
      this.finish(this.failed !== slot);
    } else {
      this.onStatus("Buffering the next sample…");
    }
  }

  startScan(direction) {
    if (this.closed || !this.current || this.context.state !== "running") return false;
    this.scanDirection = direction;
    this.prepare(0, true);
    return true;
  }

  armScan() {
    clearTimeout(this.scanTimer);
    if (this.closed || this.scanDirection === null || !this.current ||
        this.context.state !== "running") return;
    const current = this.current;
    // 5084 checks elapsed time on the last audible record, not a
    // repeating wall-clock timer. Shorter records transition normally.
    const next = current.start + 2.5;
    if (next >= current.end) return;
    this.scanTimer = setTimeout(() => {
      if (this.current !== current || this.scanDirection === null || this.request?.instant) return;
      if (this.context.currentTime < next) return this.armScan();
      this.prepare(0, true);
    }, Math.max(1, (next - this.context.currentTime) * 1000));
  }

  endScan() {
    if (this.scanDirection === null) return;
    this.scanDirection = null;
    clearTimeout(this.scanTimer);
    if (this.request?.restart) this.request = null;
    this.prepare();
  }

  stopSlot(slot) {
    slot.source.onended = null;
    slot.source.stop();
    slot.ended = true;
  }

  removeQueueAfter(index) {
    for (const slot of this.queue.splice(index)) this.stopSlot(slot);
  }

  finish(completed = true) {
    if (this.closed) return;
    this.closed = true;
    clearTimeout(this.timer);
    clearTimeout(this.scanTimer);
    this.request = null;
    this.removeQueueAfter(0);
    if (this.current && !this.current.ended) this.stopSlot(this.current);
    this.context.close().catch(() => {});
    this.onDone(completed);
  }
}
