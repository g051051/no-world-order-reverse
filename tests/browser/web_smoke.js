(async () => {
  const $ = id => document.getElementById(id);
  const wait = async (condition, message, ms = 5000) => {
    const until = performance.now() + ms;
    while (!condition()) {
      if (performance.now() > until) throw Error(message);
      await new Promise(r => setTimeout(r, 10));
    }
  };
  const assert = (ok, message) => { if (!ok) throw Error(message); };
  const key = (key, type = 'keydown', repeat = false) =>
    document.body.dispatchEvent(new KeyboardEvent(type, {key, bubbles:true, cancelable:true, repeat}));
  const change = (id, value) => {
    $(id).value = value;
    $(id).dispatchEvent(new Event('change'));
  };
  change('direction', '4');
  change('direction-range', '50');
  key('Shift');
  key('Shift', 'keydown', true);
  assert($('direction').value === '3' && $('direction-range').value === '0', 'Shift exact Hold');
  assert($('art-flavor-direction').getAttribute('aria-pressed') === 'true', 'Shift highlight');
  key('Shift', 'keyup');
  assert($('art-flavor-program').getAttribute('aria-pressed') === 'true', 'Shift highlight restoration');
  key('Shift');
  key('Shift', 'keyup');
  assert($('direction').value === '4' && $('direction-range').value === '50', 'Shift restores range');

  $('art-flavor-direction').click();
  $('art-flavor-direction').click();
  assert($('direction').value === '2' && $('direction-range').value === '0', 'Direction default preview');
  $('art-flavor-direction').click();
  assert($('direction').value === '4' && $('direction-range').value === '50', 'Direction user settings restored');
  $('art-flavor-program').click();
  $('art-flavor-program').click();
  assert($('direction').value === '2' && $('direction-range').value === '0', 'Program previews all defaults');
  change('direction', '2');
  change('direction-range', '0');

  // The original editor uses odd-length, cyclic lists, not the dropdowns'
  // additional scripted preset. The selected row must sit over the range center.
  const checkEditorRows = (id, labels, center) => {
    const list = $('original-screen').querySelector('.options');
    const rows = [...list.children];
    assert(rows.map(row => row.textContent).join('|') === labels.join('|'), id + ' native labels/order');
    const selected = list.querySelector('[aria-pressed="true"]');
    assert(selected?.textContent === center, id + ' selected row');
    const mid = el => el.getBoundingClientRect().top + el.getBoundingClientRect().height / 2;
    assert(Math.abs(mid(list) - mid(selected)) < 0.5, id + ' range highlight centered on text');
    assert(rows.every(row => getComputedStyle(row).whiteSpace === 'nowrap'), id + ' single-line rows');
  };
  for (const [id, labels, center] of [
    ['tempo', ['Fastest (132 bpm)', 'Faster (126 bpm)', 'Fast (120 bpm)', 'Medium (110 bpm)',
      'Slow (100 bpm)', 'Slower (92 bpm)', 'Slowest (86 bpm)'], '3'],
    ['mood', ['Bright', 'Happy', 'Thoughtful', 'Sad', 'Dark'], '2'],
    ['mix', ['Karaoke', 'Thick', 'Natural', 'Spacious', 'Sparse'], '2'],
  ]) {
    $('art-flavor-' + id).click();
    checkEditorRows(id, labels, labels[Number(center)]);
    assert($(id).value === '' && $(id).options[0].text === 'TR-I', id + ' scripted playback preserved');
    $('art-narrow').click();
    assert($(id).value === center && $(id + '-range').value === '75', id + ' narrows native open range');
    for (let step = 0; step < 3; ++step) $('art-narrow').click();
    checkEditorRows(id, labels, labels[Number(center)]);
    $('art-down').click();
    const rotated = [...labels.slice(1), labels[0]];
    checkEditorRows(id, rotated, labels[Number(center) + 1]);
    $('art-flavor-' + id).click();
    assert($(id).value === '', id + ' default comparison restores scripted playback');
  }
  $('art-flavor-program').click();

  await wait(() => !!live?.current && !!live.next, 'Startup playback buffer');
  key('1');
  await wait(() => Math.abs(live.gain.gain.value - .6) < 1e-6, 'Volume updates current live session');
  key('7');
  await wait(() => live.gain.gain.value === 1, 'Volume key 7');
  key('ArrowUp');
  await wait(() => live.context.state === 'suspended', 'Arrow pause');
  key('ArrowUp');
  await wait(() => live.context.state === 'running', 'Arrow resume');

  // The first prefetch can already be ready. Stall an explicit skip on the
  // browser side, let the current audio end naturally, then release it.
  const session = live;
  const anchor = session.current;
  const originalFetch = window.fetch;
  let releaseJump, jumpResult;
  window.fetch = async (url, ...rest) => {
    const response = await originalFetch(url, ...rest);
    if (String(url).includes('jump=1') && !releaseJump) {
      jumpResult = await response.clone().json();
      await new Promise(r => { releaseJump = r; });
    }
    return response;
  };
  key('ArrowUp');
  await wait(() => session.context.state === 'suspended', 'Setup paused theme skip');
  key('ArrowRight');
  key('ArrowRight', 'keyup');
  await wait(() => !!releaseJump && session.context.state === 'running', 'Right resumes and selects a theme');
  const untilBoundary = Math.max(1000, 2000 + (anchor.end - session.context.currentTime) * 1000);
  await wait(() => session.current !== anchor, 'Natural transition during fetch', untilBoundary);
  const intervening = session.current;
  releaseJump();
  await wait(() => session.current !== intervening, 'Skip was dropped after the boundary');
  assert(session.current.step.sample === jumpResult.sample && intervening.ended, 'Wrong destination or prior slot not cut');
  window.fetch = originalFetch;

  // Force distinguishable responses so the test does not depend on an
  // arbitrary native visual draw choosing the same mode twice.
  let draws = 0;
  window.fetch = (url, ...rest) => String(url).includes('/video-choice/')
    ? Promise.resolve(new Response(JSON.stringify({choice: [0, 4][draws++ % 2], seed: draws + 1})))
    : originalFetch(url, ...rest);
  $('art-flavor-video').click();
  $('art-widen').click();
  $('original-realtime').click();
  const screen = $('original-screen');
  await wait(() => screen.dataset.page === 'swarm', 'Ranged Video did not enter Swarm');
  const boundary = session.current;
  await wait(() => session.current !== boundary && draws >= 2, 'No new draw on real audible boundary',
    Math.max(1000, 2000 + (boundary.end - session.context.currentTime) * 1000));
  await wait(() => screen.dataset.page === 'warp', 'Boundary draw did not change the display');
  key('Escape');
  window.fetch = originalFetch;
  assert(session.continuous, 'Original-interface playback must not end after one lap');
  change('direction', '3');
  change('direction-range', '50');
  key('ArrowLeft');
  assert(session.scanDirection === null, 'Short keydown starts no scan');
  await wait(() => session.scanDirection === 4, 'One-second hold enters reverse scan', 1700);
  await wait(() => session.current.step.direction === 4, 'Hold did not cut to exact Reverse');
  const scanned = session.current;
  if (scanned.end - scanned.start > 2.6) {
    await wait(() => session.current !== scanned, 'Scan did not advance at 2.5 s', 3500);
    assert(session.current.start - scanned.start >= 2.48 && session.current.start - scanned.start < 3.4,
      'Scan transition was not near the binary timing gate');
  }
  key('ArrowLeft', 'keyup');
  assert(session.scanDirection === null && $('direction').value === '3' && $('direction-range').value === '50',
    'Scan release changed user settings');
  key('ArrowDown');
  assert(!live, 'Arrow Down did not stop');
  return 'Chrome verified aligned Tempo/Mood/Mix rows, Shift Hold/restore, default/user comparison, hardware-style shortcuts, a delayed theme skip across a natural transition, a Video range redraw at a real audible boundary, and a held Reverse scan';
})()
