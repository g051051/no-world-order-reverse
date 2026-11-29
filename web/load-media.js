"use strict";
(() => {
  const picker = document.getElementById("local-files");
  const panel = document.getElementById("media-setup");
  const message = document.getElementById("media-status");
  const deck = document.getElementById("browser-deck"), catalog = document.getElementById("browser-catalog");
  const key = globalThis.crypto?.randomUUID?.();
  let files;
  let resolveCatalog;
  window.nwoCatalogReady = new Promise(resolve => { resolveCatalog = resolve; });
  window.nwoMediaPath = path => new URL(`./media/${key}${path}`, location.href).href;
  if (!("serviceWorker" in navigator) || !key) {
    message.textContent = "This player needs a browser with service workers, served over HTTPS or localhost.";
    return;
  }

  navigator.serviceWorker.addEventListener("message", event => {
    if (event.data?.type === "nwo-local-files" && event.data.id === key && files) {
      event.ports[0]?.postMessage(files);
    }
  });
  deck.hidden = catalog.hidden = true;

  async function prepare() {
    try {
      await navigator.serviceWorker.register("./media-worker.js", {type: "module"});
      await navigator.serviceWorker.ready;
      if (!navigator.serviceWorker.controller) {
        await new Promise((resolve, reject) => {
          const changed = () => {
            clearTimeout(timer);
            navigator.serviceWorker.removeEventListener("controllerchange", changed);
            resolve();
          };
          const timer = setTimeout(() => {
            navigator.serviceWorker.removeEventListener("controllerchange", changed);
            reject(Error("Refresh the page to enable the local player."));
          }, 5000);
          navigator.serviceWorker.addEventListener("controllerchange", changed);
          if (navigator.serviceWorker.controller) changed();
        });
      }
      picker.disabled = false;
      message.textContent = "";
    } catch (error) {
      message.textContent = error.message;
    }
  }

  const accepted = {"NWO.DLL": "dll", "NWO.SND": "snd", "NWO.EXE": "exe"};
  picker.addEventListener("change", async () => {
    const chosen = {};
    try {
      for (const file of picker.files) {
        const type = accepted[file.name.toUpperCase()];
        if (!type) continue;
        if (chosen[type]) throw Error(`Choose only one copy of ${file.name}.`);
        chosen[type] = file;
      }
      if (!chosen.dll || !chosen.snd) throw Error("Choose NWO.DLL and NWO.SND together; NWO.EXE is optional.");
      files = chosen;
      picker.disabled = true;
      message.textContent = "Checking the Windows CD files…";
      const reply = await fetch(window.nwoMediaPath("/catalog.json"));
      if (!reply.ok) throw Error(await reply.text() || "Could not read these files.");
      const result = await reply.json();
      panel.hidden = !result.warning;
      message.textContent = result.warning;
      picker.hidden = picker.labels[0].hidden = true;
      document.getElementById("browser-header").hidden = deck.hidden = catalog.hidden = false;
      resolveCatalog(result);
    } catch (error) {
      message.textContent = error.message;
      files = undefined;
      picker.disabled = false;
      picker.value = "";
    }
  });
  prepare();
})();
