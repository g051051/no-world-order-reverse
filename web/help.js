/* Spoken Help sequence and six editor demo commands. See tools/nwo_help.py. */
import {RATE} from "./media-format.js";
const sequences = {flavors: [0xcc94, 5, 0xcc9a], editor: [0xcd1c, 8, 0xcd24],
  transport: [0xce12, 7, 0xce1a], credits: [0xce84, 3, 0xce88]};
const widths = [0, 1, 2, 1, 0, 2, 2];

export function help(dll, entries, name, argument) {
  const [start, count, demo] = sequences[name];
  const samples = [...dll.subarray(start, start + count)].map(id => id - 1);
  let data = dll, pos = demo, frames = 0;
  if (name === "editor") {
    if (argument > 6) throw Error("Invalid Help flavor");
    samples[2] = argument + 6;
  }
  if (name === "credits") {
    if (argument > 5) throw Error("Invalid Help slot count");
    if (!argument) samples.length = 2;
    else if (argument < 5) {
      data = dll.slice();
      for (let i = 0; i < 5 - argument; ++i) data[0xce90 + 5 * i] = 50 - 2 * argument;
    }
  }
  const timeline = samples.map(id => {
    const events = [];
    let at = 0;
    for (;;) {
      if (pos >= data.length) throw Error("Unterminated Help demo");
      const opcode = data[pos++];
      if (!opcode) break;
      const count = widths[opcode];
      if (count === undefined || pos + count > data.length) throw Error("Invalid Help command");
      const [a, b] = data.subarray(pos, pos + count);
      pos += count;
      if (opcode === 1 || opcode === 3) {
        if (a < at) throw Error("Invalid Help timing");
        if (opcode === 3) events.push({at: at / 10, action: "press", until: a / 10});
        at = a;
      } else if (opcode === 2) events.push({at: at / 10, action: "point",
        column: name === "credits" ? Math.min(a, b ? 0 : argument + 1) : a, row: b});
      else if (opcode === 4) events.push({at: at / 10, action: "restore"});
      else events.push({at: at / 10, action: opcode === 5 ? "value" : "range", flavor: a, value: b});
    }
    const duration = entries[id].frames;
    const item = {start: frames / RATE, duration: duration / RATE, events};
    frames += duration;
    return item;
  });
  return {samples, timeline};
}
