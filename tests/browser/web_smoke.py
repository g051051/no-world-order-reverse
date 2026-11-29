import base64
import json
import os
import socket
import struct
import sys
import time
from pathlib import Path
from urllib.parse import urlsplit
from urllib.request import urlopen

port, page = int(sys.argv[1]), sys.argv[2]
targets = json.load(urlopen(f'http://127.0.0.1:{port}/json/list'))
target = next(t for t in targets if t['type']=='page')
url = urlsplit(target['webSocketDebuggerUrl'])
ws = socket.create_connection((url.hostname,url.port), timeout=40)
wire = ws.makefile('rb')
key=base64.b64encode(os.urandom(16)).decode()
ws.sendall((f'GET {url.path} HTTP/1.1\r\nHost: {url.netloc}\r\nUpgrade: websocket\r\n'
            f'Connection: Upgrade\r\nSec-WebSocket-Key: {key}\r\n'
            'Sec-WebSocket-Version: 13\r\n\r\n').encode())
assert b'101' in wire.readline()
while wire.readline()!=b'\r\n': pass
message_id=0

def call(method, params):
    global message_id
    message_id+=1
    msg=json.dumps({'id':message_id,'method':method,'params':params}).encode()
    n=len(msg)
    length=(bytes([128+n]) if n<126 else b'\xfe'+struct.pack('!H',n))
    mask=os.urandom(4)
    ws.sendall(b'\x81'+length+mask+bytes(c^mask[i%4] for i,c in enumerate(msg)))
    while True:
        frame=wire.read(2)
        if len(frame)!=2: raise RuntimeError('Chrome closed socket')
        op, n=frame[0]&15, frame[1]&127
        if n==126: n=struct.unpack('!H',wire.read(2))[0]
        elif n==127: n=struct.unpack('!Q',wire.read(8))[0]
        data=wire.read(n)
        if op!=1: continue
        result=json.loads(data)
        if result.get('id')==message_id:
            if 'error' in result: raise RuntimeError(result['error'])
            return result['result']

mode = sys.argv[3] if len(sys.argv) > 3 else "blocked"
assert mode in {"blocked", "allowed", "no-art", "remember"}


def evaluate(expression, *, gesture=False):
    result = call("Runtime.evaluate", {"expression": expression, "awaitPromise": True,
                                      "returnByValue": True, "userGesture": gesture})
    if "exceptionDetails" in result:
        raise RuntimeError(result["exceptionDetails"])
    return result["result"].get("value")


def wait_for(expression, message, timeout=10):
    limit = time.monotonic() + timeout
    while time.monotonic() < limit:
        if evaluate(expression):
            return
        time.sleep(.05)
    raise AssertionError(message)


def click(selector):
    x, y = evaluate(f"""(async () => {{
      const el = document.querySelector({json.dumps(selector)});
      el.scrollIntoView({{block:"center"}});
      await new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve)));
      const rect = el.getBoundingClientRect();
      const x = rect.x + rect.width / 2, y = rect.y + rect.height / 2;
      if (!el.contains(document.elementFromPoint(x, y))) throw Error("Cannot click " + el.id);
      return [x, y];
    }})()""")
    for kind in ("mouseMoved", "mousePressed", "mouseReleased"):
        call("Input.dispatchMouseEvent", {"type": kind, "x": x, "y": y,
                                         "button": "left", "clickCount": 1})


if mode == "remember":
    # Headless Chrome cannot operate the OS directory dialog. Substitute a
    # real, serializable origin-private directory handle and simulate the
    # permission UI. The application's IndexedDB and media worker stay real.
    call("Page.enable", {})
    call("Page.addScriptToEvaluateOnNewDocument", {"source": """
      Object.defineProperty(window, 'showDirectoryPicker', {configurable: true, value: async () =>
        (await navigator.storage.getDirectory()).getDirectoryHandle('test-disc', {create: true})});
      Object.defineProperties(FileSystemHandle.prototype, {
        queryPermission: {configurable: true, value: async () =>
          localStorage.getItem('test-permission') || 'granted'},
        requestPermission: {configurable: true, value: async () => {
          if (!navigator.userActivation.isActive) throw Error('Permission needs a click');
          if (localStorage.getItem('test-reject') === 'yes') return 'denied';
          localStorage.setItem('test-permission', 'granted');
          return 'granted';
        }}
      });
    """})
call("Page.navigate", {"url": page})
host_files = sys.argv[4:]
wait_for('Boolean(document.querySelector("#local-files:enabled"))', 'File picker did not become available')
assert evaluate("""(() => {
  const picker = document.querySelector("#local-files");
  const link = document.querySelector("#project-repo");
  return getComputedStyle(picker).fontSize === "16px"
    && picker.offsetWidth >= 400 && picker.offsetHeight >= 48
    && link.getBoundingClientRect().height > 0 && link.target === "_blank"
    && link.href === "https://github.com/g051051/no-world-order-reverse";
})()"""), "File picker is too small or the GitHub link is missing"
call("Emulation.setDeviceMetricsOverride", {"width": 320, "height": 640,
                                           "deviceScaleFactor": 1, "mobile": True})
wait_for("""(() => {
  const picker = document.querySelector("#local-files");
  const bounds = picker.getBoundingClientRect();
  return window.innerWidth === 320 && bounds.width >= 220 && bounds.right <= 320
    && document.documentElement.scrollWidth === 320;
})()""", "File picker does not fit a narrow viewport")
call("Emulation.clearDeviceMetricsOverride", {})
print("Chrome verified the larger file picker on desktop and a 320px viewport, and the GitHub link.")
document = call("DOM.getDocument", {})["root"]["nodeId"]
picker = call("DOM.querySelector", {"nodeId":document, "selector":"#local-files"})["nodeId"]
if mode == "remember":
    evaluate("""(() => {
      const input = document.querySelector('#local-files');
      input.addEventListener('change', event => event.stopImmediatePropagation(),
        {capture: true, once: true});
    })()""")
    call("DOM.setFileInputFiles", {"nodeId": picker, "files": host_files})
    evaluate("""(async () => {
      const root = await showDirectoryPicker();
      for (const file of document.querySelector('#local-files').files) {
        const handle = await root.getFileHandle(file.name.toLowerCase(), {create: true});
        const stream = await handle.createWritable();
        // Only the size matters for catalog validation. Do not copy the music.
        if (file.name.toLowerCase() === 'nwo.snd') await stream.truncate(file.size);
        else await stream.write(file);
        await stream.close();
      }
    })()""")
    click("#choose-folder")
    wait_for("document.querySelector('#original-screen').dataset.page === 'title'",
             "First remembered selection did not open the title")
    call("Page.reload", {})
    wait_for("document.querySelector('#original-screen').dataset.page === 'editor'",
             "Remembered folder did not reopen the player directly")
    click("#forget-files")
    wait_for("!document.querySelector('#local-files').disabled",
             "Forgetting an active remembered selection did not return to the chooser")
    assert evaluate("document.querySelector('#reconnect-folder').hidden")
    click("#choose-folder")
    wait_for("document.querySelector('#original-screen').dataset.page === 'title'",
             "Choosing a new folder after forgetting did not reopen the title")
    evaluate("localStorage.setItem('test-permission', 'prompt')")
    call("Page.reload", {})
    wait_for("!document.querySelector('#reconnect-folder').hidden",
             "Permission was not prompted on return")
    assert evaluate("document.querySelector('#original-interface').hidden")
    evaluate("localStorage.setItem('test-reject', 'yes')")
    click("#reconnect-folder")
    wait_for("!document.querySelector('#local-files').disabled",
             "Denial did not return to chooser")
    assert evaluate("document.querySelector('#original-interface').hidden")
    evaluate("localStorage.removeItem('test-reject')")
    click("#reconnect-folder")
    wait_for("document.querySelector('#original-screen').dataset.page === 'editor'",
             "Reconnect did not reopen the player")
    evaluate("(async () => (await showDirectoryPicker()).removeEntry('nwo.snd'))()")
    call("Page.reload", {})
    wait_for("document.querySelector('#media-status').textContent.includes('could not be opened')",
             "Missing media was not detected")
    assert evaluate("document.querySelector('#original-interface').hidden")
    click("#forget-files")
    wait_for("document.querySelector('#media-status').textContent === 'CD files cleared.'",
             "The remembered selection was not cleared")
    call("Page.reload", {})
    wait_for("!document.querySelector('#local-files').disabled",
             "Chooser did not return after forgetting")
    assert evaluate("document.querySelector('#reconnect-folder').hidden")
    assert evaluate("document.querySelector('#original-interface').hidden")
    # Exercise clear from an active player through the individual-files path
    # and confirm that this fallback never adds a saved folder.
    document = call("DOM.getDocument", {})["root"]["nodeId"]
    picker = call("DOM.querySelector", {"nodeId": document, "selector": "#local-files"})["nodeId"]
    call("DOM.setFileInputFiles", {"nodeId": picker, "files": host_files})
    wait_for("document.querySelector('#original-screen').dataset.page === 'title'",
             "Individual-files fallback did not open the title")
    click("#forget-files")
    wait_for("!document.querySelector('#local-files').disabled",
             "Forgetting from the player did not reload the chooser")
    assert evaluate("document.querySelector('#reconnect-folder').hidden")
    assert evaluate("document.querySelector('#original-interface').hidden")
    print("Chrome verified remembered-folder startup, denied and granted reconnect, missing media, "
          "and clearing back to the chooser.")
    sys.exit()

call("DOM.setFileInputFiles", {"nodeId":picker, "files":host_files})
wait_for('document.querySelector("#local-files").hidden || (!document.querySelector("#local-files").disabled '
         '&& !!document.querySelector("#media-status").textContent)', "File loading stalled")
assert evaluate('document.querySelector("#local-files").hidden'), evaluate('document.querySelector("#media-status").textContent')

wait_for('document.querySelectorAll("#rows tr").length === 933 && Boolean(live)',
         "Catalog or startup live session missing")
if mode == "no-art":
    assert evaluate('document.querySelector("#original-interface").hidden && '
                    '!document.querySelector("#browser-catalog").hidden')
    click("#live-pause")
    wait_for("live?.context.state === 'running' && !!live.current", "Audio did not start without artwork")
    print("Chrome verified the sample browser and start-audio control without the optional EXE.")
    sys.exit()

assert evaluate("""(() => {
    const screen = document.querySelector("#original-screen");
    return screen.dataset.page === "title" && screen.style.backgroundImage.includes("/art/6f9.bmp")
      && !document.querySelector("#original-interface").hidden
      && document.querySelector("#browser-catalog").hidden
      && getComputedStyle(document.querySelector("#original-tools")).display === "none";
  })()"""), "Title art must be the first view with no editor controls"
if mode == "allowed":
    wait_for("live?.context.state === 'running' && !!live.current", "Autoplay did not start on the title")
else:
    assert evaluate("live.context.state === 'suspended' && !live.current && !navigator.userActivation.hasBeenActive"), (
        "Fresh Chrome should block playback until a real click"
    )
assert evaluate('document.querySelector("#original-screen").dataset.page === "title"')
evaluate("window.startupSession = live; true")
click("#art-title-enter")
wait_for("live?.context.state === 'running' && !!live.current", "Title click did not enable audio")
assert evaluate('document.querySelector("#original-screen").dataset.page === "editor" && startupSession === live')
click("#original-return")
wait_for('document.querySelector("#original-interface").hidden && '
         '!document.querySelector("#browser-catalog").hidden && startupSession === live',
         "Sample browser switch did not preserve the startup session", 2)
click("#open-original")
assert evaluate('document.querySelector("#original-screen").dataset.page === "editor" && '
                '!document.querySelector("#original-interface").hidden && '
                'document.querySelector("#browser-catalog").hidden && startupSession === live && live.continuous')
print(f"Chrome verified title-to-editor startup ({mode} autoplay) and both view switches without a restart.")
if mode == "allowed":
    sys.exit()

print(evaluate(Path(__file__).with_suffix(".js").read_text(), gesture=True))

# Use a physical pointer gesture as well as keyboard events. Releasing a
# long press must not generate a second, short-skip action.
x, y = evaluate("""(async () => {
  document.getElementById("art-play").click();
  while (!live?.current) await new Promise(resolve => setTimeout(resolve, 10));
  const b = document.getElementById("art-next");
  b.scrollIntoView({block:"center"});
  const r = b.getBoundingClientRect();
  return [r.x + r.width / 2, r.y + r.height / 2];
})()""")
for kind in ("mouseMoved", "mousePressed"):
    call("Input.dispatchMouseEvent", {"type": kind, "x": x, "y": y,
                                     "button": "left", "clickCount": 1})
limit = time.monotonic() + 5
while time.monotonic() < limit:
    if evaluate("live?.scanDirection === 2"):
        break
    time.sleep(.05)
else:
    raise AssertionError("Holding the mouse button did not start Forward scan")
call("Input.dispatchMouseEvent", {"type": "mouseReleased", "x": x, "y": y,
                                  "button": "left", "clickCount": 1})
assert evaluate("live?.scanDirection === null"), "Mouse release did not end held scan"
assert evaluate("!live.request?.instant"), "Mouse release triggered an extra theme skip"
evaluate('document.getElementById("art-stop").click()')
print("Chrome verified a physical hold and release on the blue Forward button.")

raw_status = evaluate('fetch(mediaPath("/NWO.SND")).then(response => response.status)')
assert raw_status == 404, "Raw media unexpectedly accessible"
evaluate('document.querySelector("#art-help-0").click()', gesture=True)
wait_for('!document.querySelector("#original-narration").paused && '
         'document.querySelector("#original-narration").currentTime > 0', "Spoken Help audio did not play")
click("#original-stop-help")
click("#original-return")
evaluate('directionSelect.value = "2"; directionRange.value = "0"; '
         'document.querySelector("#play-program").click()', gesture=True)
wait_for('!player.paused && player.currentTime > 0 && player.duration > 35', "Fixed program did not play")
evaluate("player.currentTime = 35")
wait_for('!player.seeking && player.currentTime >= 35 && queue.position > 0', "Fixed program seek failed")
evaluate('document.querySelector("#table").value = "alternate"; '
         'document.querySelector("#table").dispatchEvent(new Event("change")); '
         'document.querySelector("#rows button").click()', gesture=True)
wait_for('!player.paused && player.currentTime > 0 && selected.kind === "alternate"', "Alternate sample did not play")
print("Chrome verified spoken Help, fixed program audio, seeking, and alternate sample audition.")
evaluate("""(async () => {
  player.pause();
  const base = "/live/0.json";
  const step = await (await fetch(mediaPath(base))).json();
  window.resumePath = mediaPath(base + "?" + new URLSearchParams({state: step.selectorState, continuous: 1}));
  window.expectedNext = await (await fetch(resumePath)).text();
})()""")
call("ServiceWorker.enable", {})
call("ServiceWorker.stopAllWorkers", {})
assert evaluate("fetch(resumePath).then(r => r.text()).then(text => text === expectedNext)"), (
    "Restarted worker did not recover local files and the selector cursor"
)
print("Chrome verified local file access and live cursor recovery after a worker restart.")
