/* Browser port of the verified portable selector. Keep draw order and integer rounding. */
const floor = Math.floor;
const mod = (value, divisor) => ((value % divisor) + divisor) % divisor;
const five = [[100, 0, 0, 0, 0], [100, 2, 0, 0, 2], [100, 41, 2, 2, 41],
  [100, 82, 54, 54, 82], [100, 100, 100, 100, 100]];
const seven = [[100, 0, 0, 0, 0, 0, 0], [100, 16, 0, 0, 0, 0, 16],
  [100, 63, 16, 1, 1, 16, 63], [100, 91, 69, 52, 52, 69, 91],
  [100, 100, 100, 100, 100, 100, 100]];
const fiveScore = (tag, target, width) => five[width / 25][mod(tag - target, 5)];
const coordinates = [9, 6, 4, 1, 11, 8, 6, 3, 1, 10, 8, 5, 3, 0, 10, 7, 5, 2, 0, 9, 7, 4, 2, 11];
const penalty12 = [12, 10, 6, 3, 1, 0, 0, 0, 1, 3, 6, 10], penalty5 = [12, 5, 0, 0, 5];
export const RNG_MODULUS = 0x7fffffff;

export function drawSlot(size, center, width, seed) {
  if (!width) return [center, seed];
  const draw = () => {
    seed = (16807 * seed) % RNG_MODULUS;
    return (seed << 16) >> 16;
  };
  let spread;
  if (width === 100) spread = draw();
  else {
    const sum = Array.from({length: 4}, draw).reduce((a, b) => a + (b === -32768 ? 0 : b), 0);
    spread = (((Math.trunc(sum / 4) * ({25: 128, 50: 256, 75: 512}[width])) >> 8) << 16) >> 16;
  }
  return [mod(center + ((spread * size + 0x8000) >> 16), size), seed];
}

function advanceValue(value, cursor, fraction, first) {
  if (value < 40) {
    const increment = value < 20 ? floor(((19 - value) * 0x6200 + 0x2800) / 20)
      : floor((59 - value) * 256 / 20);
    return [cursor + floor((increment + fraction) / 256) - Number(first), (increment + fraction) % 256];
  }
  return [cursor + (value < 60 ? Number(!first) : value < 80 ? 0 : -1), fraction];
}

function positions(length, direction) {
  const value = 20 * direction + 10;
  let [cursor, fraction] = advanceValue(value, 0, 0, true);
  if (direction === 4) cursor += length;
  if (direction === 3) return 1;
  let count = 0;
  while (cursor >= 0 && cursor < length) {
    ++count;
    [cursor, fraction] = advanceValue(value, cursor, fraction, false);
  }
  return count;
}

export class SelectorData {
  constructor(dll, catalog) {
    this.programs = catalog.programs;
    const data = new DataView(dll.buffer, dll.byteOffset, dll.byteLength);
    this.tags = catalog.normal.map(({id}) => {
      const row = 0x148e + 32 * id + 0x0e;
      const [family, tempo, phrase, mix, formIndex, formTag, m1, m2, m3, marker] =
        Array.from({length: 10}, (_, j) => data.getInt16(row + 2 * j, true));
      return {family, tempo, phrase, mix, formIndex, formTag, marker, moods: [m1, m2, m3].filter(m => m >= 0)};
    });
    this.counts = Array.from({length: 12}, (_, f) => Array.from({length: 10},
      (_, p) => data.getUint16(0xca58 + 40 * f + 4 * p, true)));
    this.bounds = [];
    this.starts = new Map();
    this.markers = new Map();
    for (let first = 0; first < this.tags.length;) {
      const {family, phrase, marker} = this.tags[first];
      let end = first + 1;
      while (end < this.tags.length) {
        const tag = this.tags[end];
        if (tag.family !== family || tag.phrase !== phrase || tag.marker !== marker) break;
        ++end;
      }
      const phraseKey = family * 10 + phrase, markerKey = family * 65536 + marker;
      if (!this.starts.has(phraseKey)) this.starts.set(phraseKey, first);
      if (!this.markers.has(markerKey)) this.markers.set(markerKey, []);
      this.markers.get(markerKey).push(first);
      for (let i = first; i < end; ++i) this.bounds[i] = [first, end];
      first = end;
    }
  }

  plan(s) {
    const count = positions(this.programs[s.program].samples.length, s.direction);
    const selector = new Selector(this, s);
    return Array.from({length: count}, () => selector.next().selected);
  }

  fixedAudioPlan(s) {
    return s.direction === 2 && s.form === 1 && s.scriptedMix && s.scriptedMood && s.scriptedTempo
      ? this.programs[s.program].samples : this.plan(s);
  }

  live(s, anchor, jump, continuous) {
    if (![0, 1, -1].includes(jump) || (jump && !anchor)) throw Error("Invalid playback jump");
    const selector = new Selector(this, s, anchor?.snapshot);
    if (jump) selector.skip(jump);
    const row = selector.next();
    const length = this.programs[row.program].samples.length;
    const previous = anchor?.row;
    if (previous?.program === row.program && !jump && !continuous && !s.directionWidth && !s.programWidth) {
      const crossed = floor(row.cursor / length) !== floor(previous.cursor / length);
      if ((s.direction <= 2 && crossed) || (s.direction === 4 && previous.cursor % length === 0)) return null;
    }
    return {anchor: {snapshot: selector.snapshot(), row}, selectorMode: "portable",
      sample: row.selected, program: row.program, position: row.cursor % length,
      cursor: row.cursor, fraction: row.fraction, direction: row.direction, form: row.form};
  }
}

function formScore(form, base, source, tag, repeatedMix) {
  let score = base;
  if (form === 0) {
    score -= penalty12[mod(coordinates[tag.formIndex] - coordinates[source.formIndex], 12)];
    score -= penalty5[mod(tag.formTag - source.formTag, 5)];
    if (tag.mix === repeatedMix) score >>= 1;
  } else if (form === 2 && tag.mix === repeatedMix) score *= 2;
  return score;
}

class Selector {
  constructor(data, settings, state) {
    this.data = data; this.s = settings;
    Object.assign(this, state ?? {seed: 1, cursor: 0, fraction: 0, cursorProgram: null,
      program: 0, direction: 0, preview: null, history: [], step: 0, started: false});
  }

  snapshot() {
    const {seed, cursor, fraction, cursorProgram, program, direction, preview, history, step, started} = this;
    return {seed, cursor, fraction, cursorProgram, program, direction, preview, history, step, started};
  }

  draw(size, center = 0, width = 100) {
    let choice;
    [choice, this.seed] = drawSlot(size, center, width, this.seed);
    return choice;
  }

  advance(program, cursor, fraction, first = false) {
    const value = this.draw(100, 20 * this.s.direction + 10, this.s.directionWidth);
    [cursor, fraction] = advanceValue(value, cursor, fraction, first);
    if (cursor < 0) cursor += this.data.programs[program].samples.length;
    return [cursor >>> 0, fraction, floor(value / 20)];
  }

  scripted(program, cursor) {
    const script = this.data.programs[program].samples;
    return script[cursor % script.length];
  }

  repeat(form, history) {
    const found = [null, null, null];
    if (form === 1) return found;
    const threshold = form === 0 ? 3 : 2, counts = found.map(() => new Map());
    for (const sample of history) {
      const tag = this.data.tags[sample];
      const keys = sample < 0 ? [0, 0, 0] : [tag.family, tag.phrase, tag.mix];
      keys.forEach((key, i) => {
        const count = (counts[i].get(key) ?? 0) + 1;
        counts[i].set(key, count);
        if (count >= threshold && found[i] === null) found[i] = key;
      });
    }
    if (form === 2 && found[0] === null && this.history.length) {
      found[0] = this.data.tags[this.history[0]]?.family ?? 0;
    }
    return found;
  }

  stageOne(index, form, repeatedFamily, repeatedPhrase) {
    const {tags, counts, starts, markers} = this.data, s = this.s;
    const source = tags[index];
    const families = source.family ? [...Array.from({length: 11}, (_, i) => mod(source.family + 10 - i, 11) + 1), 0] : [0];
    let winner = index, best = 0;
    const candidates = [];
    const tempoWidth = s.tempo === 1 ? Math.max(25, s.tempoWidth) : s.tempoWidth;
    for (const family of families) {
      let phrase = source.phrase;
      const banned = form === 0 ? repeatedPhrase : null;
      if (phrase === banned || !counts[family][phrase]) {
        phrase = this.draw(10, phrase);
        for (let n = 0; phrase === banned || !counts[family][phrase]; ++n) {
          if (n === 10) throw Error("No eligible catalog phrase");
          phrase = (phrase + 1) % 10;
        }
      }
      const start = starts.get(family * 10 + phrase);
      candidates[family] = start;
      const count = counts[family][phrase];
      let marker = floor(source.marker * count / counts[source.family][source.phrase]);
      if (((marker ^ source.marker) & 1) && count > 1) {
        marker += 2 * this.draw(2) - 1;
        if (marker < 0) marker = 1;
        else if (marker === count) marker = count - 2;
      }
      const item = markers.get(family * 65536 + marker).find(i => i >= start);
      const tag = tags[item];
      let score = this.draw(100) < seven[tempoWidth / 25][mod(tag.tempo - s.tempo, 7)] ? 100 : 0;
      if (this.draw(100) < Math.max(0, ...tag.moods.map(m => fiveScore(m, s.mood, s.moodWidth)))) score += 50;
      if (form === 2 && family === repeatedFamily) score *= 2;
      if (score > best || (score === best && family === source.family)) [winner, best] = [item, score];
    }
    return [winner, candidates];
  }

  stageTwo(index, chosen, candidates, form, repeatedMix) {
    const {tags, bounds} = this.data, source = tags[index], picked = tags[chosen];
    const [a, b] = bounds[index], [lo, hi] = bounds[chosen];
    const offset = index - a, width = b - a;
    let best = 0, winner = chosen + floor((hi - lo) * offset / width);
    const visit = (start, mixWidth, parity = false) => {
      const [lower, upper] = bounds[start];
      const pos = start + floor((upper - lower) * offset / width);
      for (let i = 0; i < upper - lower; ++i) {
        const item = lower + (pos - lower + i) % (upper - lower), tag = tags[item];
        let score = formScore(form, fiveScore(tag.mix, this.s.mix, mixWidth), source, tag, repeatedMix);
        if (parity && ((tag.marker ^ source.marker) & 1) === 0) score *= 3;
        if (score > best) [best, winner] = [score, item];
      }
      return upper;
    };
    let end = visit(chosen, this.s.mixWidth);
    if (!best) {
      const base = candidates[picked.family], visited = new Set();
      for (;;) {
        let probe = end === tags.length ? base : end;
        while (tags[probe].phrase === picked.phrase && tags[probe].family !== picked.family) {
          if (++probe === tags.length) probe = base;
        }
        if (tags[probe].phrase !== picked.phrase || tags[probe].family !== picked.family) probe = base;
        if (visited.has(probe)) throw Error("Repeated Mix fallback");
        visited.add(probe);
        const again = tags[probe].marker === picked.marker;
        if (again && best) break;
        end = visit(probe, again ? 50 : this.s.mixWidth, true);
        if (again) break;
      }
    }
    return winner;
  }

  choose(index, form = 1, history = []) {
    const [family, phrase, mix] = this.repeat(form, history);
    const [chosen, candidates] = this.stageOne(index, form, family, phrase);
    return this.stageTwo(index, chosen, candidates, form, mix);
  }

  skip(step) {
    const length = this.data.programs[this.cursorProgram].samples.length;
    const theme = () => this.data.tags[this.scripted(this.cursorProgram, this.cursor)].family;
    const leave = () => {
      const original = theme();
      for (let i = 1; i <= length; ++i) {
        this.cursor += step;
        if (this.cursor < 0) this.cursor += length;
        this.cursor >>>= 0;
        if (theme() !== original) return i;
      }
      throw Error("No other theme");
    };
    this.preview = null;
    if (this.history.length) this.history = [-1, ...this.history.slice(1)];
    const distance = leave(), direction = this.s.direction;
    if (step > 0 && direction <= 2) this.cursor = this.cursor ? (this.cursor - 1) >>> 0 : length - 1;
    else if (step > 0 && direction === 4 && distance === 1) leave();
    else if (step < 0) {
      if (direction !== 4 && distance === 1) leave();
      if (direction >= 3) this.cursor = (this.cursor + 1) >>> 0;
    }
  }

  next() {
    const s = this.s, form = this.draw(3, s.form, s.formWidth), p = this.preview;
    let raw;
    if (p && this.cursor === p.origin && this.cursorProgram === p.originProgram &&
        fiveScore(p.program, s.program, s.programWidth) && fiveScore(p.direction, s.direction, s.directionWidth)) {
      this.cursor = p.cursor; this.fraction = p.fraction; this.program = this.cursorProgram = p.program;
      this.direction = p.direction; raw = p.sample;
    } else {
      this.program = this.cursorProgram = this.draw(5, s.program, s.programWidth);
      [this.cursor, this.fraction, this.direction] = this.advance(this.program, this.cursor, this.fraction, !this.started);
      this.started = true;
      raw = this.scripted(this.program, this.cursor);
    }
    const nextProgram = this.draw(5, s.program, s.programWidth);
    const [cursor, fraction, direction] = this.advance(nextProgram, this.cursor, this.fraction);
    const sample = this.scripted(nextProgram, cursor);
    this.preview = {origin: this.cursor, originProgram: this.cursorProgram, cursor, fraction, program: nextProgram, sample, direction};
    const preview = this.choose(sample);
    const selected = this.choose(raw, form, [preview, raw, ...this.history]);
    this.history = [selected, ...this.history.slice(0, 2)];
    return {step: this.step++, program: this.program, direction: this.direction, form,
      cursor: this.cursor, fraction: this.fraction, selected, preview, seed: this.seed};
  }
}

export function settings(program, entries = {}) {
  const width = key => Number(entries[key] ?? 0);
  return {
    program, direction: Number(entries.direction ?? 2), form: Number(entries.form ?? 1),
    tempo: Number(entries.tempo ?? 3), mood: Number(entries.mood ?? 2), mix: Number(entries.mix ?? 2),
    programWidth: width("program-range"), directionWidth: width("direction-range"), formWidth: width("form-range"),
    tempoWidth: entries.tempo === undefined ? 100 : width("slack"),
    moodWidth: entries.mood === undefined ? 100 : width("mood-range"),
    mixWidth: entries.mix === undefined ? 100 : width("mix-range"),
    scriptedTempo: entries.tempo === undefined, scriptedMood: entries.mood === undefined,
    scriptedMix: entries.mix === undefined,
  };
}
