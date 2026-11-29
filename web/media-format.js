/* Windows CD media layout. Mirrors tools/nwo_{catalog,programs,art}.py and decode_snd.py. */
export const DLL_HASH = "f467634529a6811244042934edf6025184b5d52c9bab794ad41d35f42357fe5c";
export const EXE_HASH = "e955bd004a3046e42d2136cbf3e388c0590c4fffac16bbceacd6e55be7baa4e8";
export const RATE = 37800;
const BLOCK_BYTES = 116, BLOCK_FRAMES = 56, CHUNK_BYTES = 18 * BLOCK_BYTES;
const NORMAL_BASE = 0x148e, NORMAL_STRIDE = 32;
const COEFFICIENTS = [[0, 0], [240, 0], [460, -208], [392, -220]];
const view = bytes => new DataView(bytes.buffer, bytes.byteOffset, bytes.byteLength);
const ascii = bytes => String.fromCharCode(...bytes);

async function verified(file, fingerprint, limit) {
  if (!file || !file.size || file.size > limit) throw Error("Unsupported " + (file?.name ?? "file"));
  const bytes = new Uint8Array(await file.arrayBuffer());
  const hash = [...new Uint8Array(await crypto.subtle.digest("SHA-256", bytes))]
    .map(value => value.toString(16).padStart(2, "0")).join("");
  if (hash !== fingerprint) throw Error("Unsupported " + file.name + ". Choose the matching Windows CD build.");
  return bytes;
}

function neHeader(bytes) {
  if (bytes.length < 64 || ascii(bytes.subarray(0, 2)) !== "MZ") throw Error("Invalid MZ image");
  const data = view(bytes), ne = data.getUint32(0x3c, true);
  if (ne + 0x34 > bytes.length || ascii(bytes.subarray(ne, ne + 2)) !== "NE") throw Error("Invalid NE image");
  return [data, ne];
}

function dataSegment(bytes) {
  const [data, ne] = neHeader(bytes);
  const record = ne + data.getUint16(ne + 0x22, true) + 16;
  const start = data.getUint16(record, true) * 2 ** data.getUint16(ne + 0x32, true);
  const size = data.getUint16(record + 2, true) || 65536;
  if (!start || start + size > bytes.length) throw Error("Invalid NE data segment");
  return bytes.subarray(start, start + size);
}

function artResources(bytes) {
  const [data, ne] = neHeader(bytes);
  let pos = ne + data.getUint16(ne + 0x24, true);
  const end = ne + data.getUint16(ne + 0x26, true);
  if (pos + 2 > end || end > bytes.length) throw Error("Invalid NE resource bounds");
  const shift = data.getUint16(pos, true);
  if (shift > 16) throw Error("Invalid NE resource alignment");
  pos += 2;
  const art = new Map();
  while (pos + 2 <= end) {
    const kind = data.getUint16(pos, true);
    if (!kind) return art;
    if (pos + 8 > end) break;
    const count = data.getUint16(pos + 2, true);
    pos += 8;
    if (pos + 12 * count > end) break;
    for (let i = 0; i < count; ++i, pos += 12) {
      const start = data.getUint16(pos, true) * 2 ** shift;
      const size = data.getUint16(pos + 2, true) * 2 ** shift;
      if (start + size > bytes.length) throw Error("Truncated NE resource");
      if (kind === 0x8002) art.set(data.getUint16(pos + 6, true), bytes.subarray(start, start + size));
    }
  }
  throw Error("Unterminated NE resources");
}

export function bitmap(dib) {
  if (!dib || dib.length < 40) return null;
  const d = view(dib);
  const width = d.getInt32(4, true), height = d.getInt32(8, true);
  if (width < 1 || height < 1 || d.getUint32(0, true) !== 40 ||
      d.getUint16(12, true) !== 1 || d.getUint16(14, true) !== 24 || d.getUint32(16, true)) return null;
  const size = 40 + Math.ceil(width * 3 / 4) * 4 * height;
  if (size > dib.length) return null;
  const header = new Uint8Array(14), h = view(header);
  header.set([66, 77]);
  h.setUint32(2, 14 + size, true);
  h.setUint32(10, 54, true);
  return new Blob([header, dib.subarray(0, size)], {type: "image/bmp"});
}

export async function readMedia(files) {
  const dll = dataSegment(await verified(files.dll, DLL_HASH, 2 ** 20));
  const d = view(dll), word = at => d.getUint16(at, true);
  const long = at => d.getUint32(at, true);
  const normal = Array.from({length: (0x8930 - NORMAL_BASE) / NORMAL_STRIDE}, (_, id) => {
    const at = NORMAL_BASE + id * NORMAL_STRIDE;
    return {id, chunk: long(at + 6), frames: long(at + 10)};
  });
  const alternate = Array.from({length: 26}, (_, id) => ({
    id, chunk: long(0x1078 + 4 * id), frames: long(0x1010 + 4 * id),
  }));
  let end = 0;
  for (const entry of [...normal, ...alternate].sort((a, b) => a.chunk - b.chunk)) {
    if (!entry.frames || entry.chunk !== end) throw Error("Invalid sample catalog");
    end += Math.ceil(entry.frames / (18 * BLOCK_FRAMES));
  }
  if (end * CHUNK_BYTES !== files.snd?.size) throw Error("NWO.SND does not match this catalog; use the complete Windows CD file.");
  const boundaries = [0x8930, 0x8a68, 0x8ba0, 0x8e6a, 0x8f20, 0x9014];
  const programs = boundaries.slice(0, -1).map((start, slot) => {
    const count = word(start);
    if (!count || start + 2 + 2 * count !== boundaries[slot + 1]) throw Error("Invalid program length");
    const label = word(0x12d4 + 2 * slot);
    const bytes = dll.subarray(label, label + 40);
    const labelEnd = bytes.indexOf(0);
    const samples = Array.from({length: count}, (_, i) => word(start + 2 + i * 2));
    if (labelEnd < 1 || samples.some(id => id >= normal.length)) throw Error("Invalid program catalog");
    return {name: ascii(bytes.subarray(0, labelEnd)), samples};
  });
  let art = new Map(), warning = "";
  if (files.exe) {
    try { art = artResources(await verified(files.exe, EXE_HASH, 16 * 2 ** 20)); }
    catch (error) { warning = error.message + " The original interface is unavailable."; }
  }
  const originalArt = [0x6f9, 0x707, 0x715].every(id => bitmap(art.get(id)) !== null);
  const catalog = {normal, alternate, programs, rate: RATE, originalArt, warning,
    referenceSelector: false, portableSelector: true, editorRangeColors: originalArt ? rangeColors(d) : {},
    mixLabels: ["Karaoke", "Thick", "Natural", "Spacious", "Sparse"],
    directionLabels: ["Very Fast Forward", "Fast Forward", "Forward", "Hold", "Reverse"],
    tempoLabels: ["Fastest (132 bpm)", "Faster (126 bpm)", "Fast (120 bpm)", "Medium (110 bpm)",
      "Slow (100 bpm)", "Slower (92 bpm)", "Slowest (86 bpm)"],
    moodLabels: ["Bright", "Happy", "Thoughtful", "Sad", "Dark"],
    formLabels: ["Creative", "Standard", "Conservative"]};
  return {dll, art, catalog, snd: files.snd};
}

export async function decodeSample(snd, entry) {
  const start = entry.chunk * CHUNK_BYTES;
  const length = Math.ceil(entry.frames / BLOCK_FRAMES) * BLOCK_BYTES;
  const bytes = new Uint8Array(await snd.slice(start, start + length).arrayBuffer());
  if (bytes.length !== length) throw Error("Truncated audio sample");
  const out = new Uint8Array(entry.frames * 4), pcm = view(out);
  const recent = [0, 0], older = [0, 0];
  let output = 0;
  for (let at = 0; at < length; at += BLOCK_BYTES) {
    for (const pair of [0, 2]) {
      for (let frame = 0; frame < 28; ++frame) {
        for (let ch = 0; ch < 2; ++ch) {
          if (output === out.length) return out;
          const p = bytes[at + pair + ch], [c1, c2] = COEFFICIENTS[(p >> 4) & 3];
          const x = (bytes[at + 4 + pair + frame * 4 + ch] << 24) >> 24;
          const excitation = ((x << ((8 - (p & 15)) & 31)) << 16) >> 16;
          const y = Math.max(-32768, Math.min(32767, excitation + ((c1 * recent[ch] + c2 * older[ch]) >> 8)));
          older[ch] = recent[ch]; recent[ch] = y;
          pcm.setInt16(output, y, true);
          output += 2;
        }
      }
    }
  }
  return out;
}

export function wavHeader(frames) {
  const bytes = new Uint8Array(44), d = view(bytes);
  for (const [offset, text] of [[0, "RIFF"], [8, "WAVEfmt "], [36, "data"]]) {
    bytes.set([...text].map(c => c.charCodeAt(0)), offset);
  }
  for (const [offset, value] of [[4, 36 + frames * 4], [16, 16], [24, RATE], [28, RATE * 4], [40, frames * 4]]) {
    d.setUint32(offset, value, true);
  }
  for (const [offset, value] of [[20, 1], [22, 2], [32, 4], [34, 16]]) d.setUint16(offset, value, true);
  return bytes;
}

function rangeColors(data) {
  const u = at => data.getUint16(at, true);
  const floor = Math.floor, span = 130, half = 66;
  const weight = (distance, width) => {
    if (!distance || width === 100) return 256;
    if (!width) return 0;
    let support, shape;
    if (width >= 75) {
      support = 4096; shape = floor((125 - width) * 512 / 25);
    } else {
      support = floor((25 + width % 25) * (1 << (6 + floor(width / 25))) / 25) * 8;
      if (width < 5) support = floor(support * (4 * span + width) / (4 * span + 5));
      shape = 1024;
    }
    const scaled = floor(distance * 4096 / span);
    let total = 0;
    if (scaled <= support) {
      total = u(0x10 + 2 * floor((scaled - 1) * 2048 / support));
      if (4096 - scaled <= support) total += u(0x10 + 2 * floor((4095 - scaled) * 2048 / support));
    }
    return ((shape - 512) * ((total + 128) >> 8) + (1024 - shape) * 256) >> 9;
  };
  return Object.fromEntries([0, 25, 50, 75, 100].map(width => {
    const rows = Array.from({length: half}, (_, distance) => {
      const w = weight(distance, width || Number(distance < 7));
      return Array.from({length: 3}, (_, ch) => Math.max(0, Math.min(255,
        (u(0xcc68 + 2 * ch) * w + u(0xcc6e + 2 * ch) * (256 - w)) >> 8)));
    });
    return [width, [...rows].reverse().concat(rows)];
  }));
}
