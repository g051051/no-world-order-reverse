/* Private virtual HTTP endpoints, never forwarded to the static host. */
import {bitmap, decodeSample, readMedia, wavHeader} from "./media-format.js";
import {drawSlot, RNG_MODULUS, SelectorData, settings} from "./selector.js";
import {help} from "./help.js";

function requestedRange(header, total) {
  if (!header) return [0, total - 1];
  const match = /^bytes=([0-9]{0,12})-([0-9]{0,12})$/.exec(header);
  if (!match || !(match[1] || match[2])) return null;
  const [, first, last] = match;
  const start = first ? Number(first) : Math.max(0, total - Number(last));
  const end = first && last ? Math.min(Number(last), total - 1) : total - 1;
  return start <= end ? [start, end] : null;
}

export class MediaService {
  static async open(files) {
    return new MediaService(await readMedia(files));
  }

  constructor({dll, art, catalog, snd}) {
    Object.assign(this, {dll, art, catalog, snd});
    this.selector = new SelectorData(dll, catalog);
  }

  audio(entries, request) {
    const starts = [];
    let frames = 0;
    for (const entry of entries) {
      starts.push(44 + 4 * frames);
      frames += entry.frames;
    }
    const header = wavHeader(frames), total = 44 + 4 * frames;
    const range = request.headers.get("Range"), bounds = requestedRange(range, total);
    if (!bounds) return new Response(null, {status: 416, headers: {"Content-Range": `bytes */${total}`}});
    const [start, end] = bounds;
    const headers = {"Content-Type": "audio/wav", "Accept-Ranges": "bytes", "Content-Length": end - start + 1,
      "Cache-Control": "no-store"};
    if (range) headers["Content-Range"] = `bytes ${start}-${end}/${total}`;
    let pos = start;
    let lo = -1, hi = starts.length;
    while (lo + 1 < hi) {
      const mid = (lo + hi) >> 1;
      if (starts[mid] <= pos) lo = mid;
      else hi = mid;
    }
    let index = lo;
    const body = request.method === "HEAD" ? null : new ReadableStream({
      pull: async controller => {
        if (pos > end) { controller.close(); return; }
        const from = index < 0 ? 0 : starts[index];
        const pcm = index < 0 ? header : await decodeSample(this.snd, entries[index]);
        const chunk = pcm.subarray(pos - from, Math.min(end - from + 1, pcm.length));
        pos += chunk.length;
        index++;
        controller.enqueue(chunk);
        if (pos > end) controller.close();
      },
    });
    return new Response(body, {status: range ? 206 : 200, headers});
  }

  route(path, query, request) {
    const json = data => new Response(JSON.stringify(data), {headers: {
      "Content-Type": "application/json", "Cache-Control": "no-store",
    }});
    const missing = () => new Response(null, {status: 404});
    if (path === "/catalog.json") return json(this.catalog);
    let match;
    if ((match = /^\/art\/([0-9a-f]{3})\.bmp$/.exec(path))) {
      const data = bitmap(this.art.get(parseInt(match[1], 16)));
      return data ? new Response(data, {headers: {"Cache-Control": "no-store"}}) : missing();
    }
    if ((match = /^\/audio\/(normal|alternate)\/(\d{1,3})\.wav$/.exec(path))) {
      const entry = this.catalog[match[1]][Number(match[2])];
      return entry ? this.audio([entry], request) : missing();
    }
    if ((match = /^\/help\/(flavors|editor|transport|credits)(?:\/([0-6]))?\.(wav|json)$/.exec(path))) {
      const {samples, timeline} = help(this.dll, this.catalog.alternate, match[1], Number(match[2] || 0));
      return match[3] === "json" ? json(timeline) : this.audio(samples.map(id => this.catalog.alternate[id]), request);
    }
    if ((match = /^\/video-choice\/([0-4])\/(25|50|75|100)\/(\d{1,10})\.json$/.exec(path))) {
      const [, center, width, seed] = match.map(Number);
      if (seed < 1 || seed >= RNG_MODULUS) return missing();
      const [choice, nextSeed] = drawSlot(5, center, width, seed);
      return json({choice, seed: nextSeed});
    }
    match = /^\/(live|plan|program)\/([0-4])((?:\/[a-z-]+\/\d+)*?)\.(json|wav)$/.exec(path);
    if (!match) return missing();
    const [, mode, program, tail, extension] = match;
    if ((mode === "program") !== (extension === "wav")) return missing();
    const controls = Object.fromEntries([...tail.matchAll(/\/([a-z-]+)\/(\d+)/g)].map(([, key, value]) => [key, +value]));
    const maxima = {direction: 4, form: 2, tempo: 6, mood: 4, mix: 4};
    for (const [key, value] of Object.entries(controls)) {
      if (key in maxima && value <= maxima[key]) continue;
      if (["program-range", "direction-range", "form-range", "mood-range", "mix-range", "slack"].includes(key) &&
          [0, 25, 50, 75, 100].includes(value)) continue;
      return missing();
    }
    const s = settings(Number(program), controls);
    if (mode === "plan") return json({samples: this.selector.plan(s), selectorMode: "portable"});
    if (mode === "program") return this.audio(this.selector.fixedAudioPlan(s).map(id => this.catalog.normal[id]), request);
    // State is carried by the browser, so seeking and look-ahead survive a
    // worker restart without any persistent storage of the chosen files.
    const state = query.get("state");
    if (state && state.length > 2000) return missing();
    const step = this.selector.live(s, state ? JSON.parse(state) : null,
      Number(query.get("jump") || 0), query.get("continuous") === "1");
    if (!step) return json(null);
    const {anchor, ...result} = step;
    return json({selectorState: JSON.stringify(anchor), ...result});
  }
}
