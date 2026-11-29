(async () => {
  const expected = await (await fetch("../parity.json")).json();
  const run = (route, extra) => fetch(mediaPath(route), extra);
  const canonical = value => JSON.stringify(value, (_, item) =>
    item && typeof item === "object" && !Array.isArray(item)
      ? Object.fromEntries(Object.keys(item).sort().map(key => [key, item[key]]))
      : item);
  const same = (actual, expected) => canonical(actual) === canonical(expected);
  const assert = (value, details) => { if (!value) throw Error(details); };
  const data = await (await run("/catalog.json")).json();
  for (const key of Object.keys(expected.catalog)) {
    assert(same(data[key], expected.catalog[key]), "Catalog mismatch: " + key);
  }

  for (const [route, samples] of expected.plans) {
    const data = await (await run(route)).json();
    assert(same(data.samples, samples), "Fixed plan mismatch: " + route);
  }
  let steps = 0;
  for (const series of expected.series) {
    let state;
    for (const [route, jump, step] of series) {
      const query = new URLSearchParams({continuous: 1, jump});
      if (state) query.set("state", state);
      const result = await run(route + "?" + query);
      assert(result.ok, `${route} ${steps}: ${result.status} ${result.ok ? "" : await result.text()}`);
      const {selectorState, ...actual} = await result.json();
      for (const key of Object.keys(step)) assert(actual[key] === step[key], `Live ${steps} ${route}: ${key}`);
      state = selectorState;
      steps++;
    }
  }

  for (const [route, range, hash] of expected.audio) {
    const response = await run(route, range ? {headers: {Range: range}} : undefined);
    assert(response.status === (range ? 206 : 200), "Incorrect audio range status: " + route);
    const actual = [...new Uint8Array(await crypto.subtle.digest("SHA-256", await response.arrayBuffer()))]
      .map(value => value.toString(16).padStart(2, "0")).join("");
    assert(actual === hash, "Audio mismatch: " + route + " " + range);
  }
  for (const [route, cues] of expected.help) {
    const actual = await (await run(route)).json();
    assert(same(actual, cues), "Help cue mismatch: " + route);
  }
  const blocked = await run("/NWO.SND");
  assert(blocked.status === 404, "Raw file route unexpectedly accessible");
  return `Python parity: ${expected.plans.length} fixed plans, ${steps} live steps, ${expected.audio.length} PCM comparisons and ${expected.help.length} Help cue timelines.`;
})()
