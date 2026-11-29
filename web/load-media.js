"use strict";
(() => {
  const byId = id => document.getElementById(id);
  const picker = byId("local-files");
  const chooseFolder = byId("choose-folder");
  const reconnect = byId("reconnect-folder");
  const forget = byId("forget-files");
  const notice = byId("media-notice");
  const panel = byId("media-setup");
  const message = byId("media-status");
  const deck = byId("browser-deck"), catalog = byId("browser-catalog");
  const key = globalThis.crypto?.randomUUID?.();
  const folderPicker = typeof window.showDirectoryPicker === "function";
  const accepted = new Map([["NWO.DLL", "dll"], ["NWO.SND", "snd"], ["NWO.EXE", "exe"]]);
  const storeName = "nwo-media:" + new URL(".", location.href).pathname;
  let saved, files, resolveCatalog;
  let active = false;

  window.nwoCatalogReady = new Promise(resolve => { resolveCatalog = resolve; });
  window.nwoMediaPath = path => new URL(`./media/${key}${path}`, location.href).href;
  if (!("serviceWorker" in navigator) || !key) {
    message.textContent = "This player needs a browser with module service workers, served over HTTPS or localhost.";
    return;
  }

  navigator.serviceWorker.addEventListener("message", event => {
    if (event.data?.type === "nwo-local-files" && event.data.id === key && files) {
      event.ports[0]?.postMessage(files);
    }
  });

  async function selection(mode = "readonly", value) {
    const db = await new Promise((resolve, reject) => {
      const request = indexedDB.open(storeName, 1);
      request.onupgradeneeded = () => request.result.createObjectStore("selection");
      request.onsuccess = () => resolve(request.result);
      request.onerror = () => reject(request.error);
    });
    try {
      return await new Promise((resolve, reject) => {
        const tx = db.transaction("selection", mode);
        const store = tx.objectStore("selection");
        const request = mode === "readonly" ? store.get("cd")
          : value ? store.put(value, "cd") : store.delete("cd");
        tx.oncomplete = () => resolve(request.result);
        tx.onabort = () => reject(tx.error);
      });
    } finally {
      db.close();
    }
  }

  function showChooser(text = "") {
    message.textContent = text;
    picker.disabled = chooseFolder.disabled = reconnect.disabled = false;
    chooseFolder.hidden = !folderPicker;
    reconnect.hidden = !saved;
    forget.hidden = !saved;
    picker.value = "";
  }

  function lock(text) {
    picker.disabled = chooseFolder.disabled = reconnect.disabled = true;
    forget.disabled = true;
    message.textContent = text;
  }

  function matchingFiles(items) {
    const matches = {};
    for (const item of items) {
      const name = item.name.toUpperCase();
      const type = accepted.get(name);
      if (!type) continue;
      if (matches[type]) throw Error(`Choose only one copy of ${name}.`);
      matches[type] = item;
    }
    if (!matches.dll || !matches.snd) throw Error("The selection must contain both NWO.DLL and NWO.SND.");
    return matches;
  }

  async function folderFiles(directory, needsArtwork = false) {
    const handles = [];
    for await (const [name, entry] of directory.entries()) {
      if (entry.kind === "file" && accepted.has(name.toUpperCase())) handles.push(entry);
    }
    const matches = matchingFiles(handles);
    if (needsArtwork && !matches.exe) throw Error("NWO.EXE is missing.");
    const entries = await Promise.all(Object.entries(matches).map(async ([type, handle]) =>
      [type, await handle.getFile()]));
    return Object.fromEntries(entries);
  }

  async function play(chosen, returning, directory = null) {
    files = chosen;
    message.textContent = "Checking the Windows CD files…";
    const reply = await fetch(window.nwoMediaPath("/catalog.json"));
    if (!reply.ok) throw Error(await reply.text() || "Could not read these files.");
    const result = await reply.json();
    if (directory) {
      const next = {directory, artwork: Boolean(chosen.exe)};
      try {
        await selection("readwrite", next);
        saved = next;
      } catch (_) {
        notice.textContent = "This browser couldn’t remember the CD folder.";
      }
    }
    active = true;
    panel.hidden = !result.warning;
    message.textContent = result.warning;
    chooseFolder.hidden = reconnect.hidden = picker.hidden = picker.labels[0].hidden = true;
    byId("browser-header").hidden = deck.hidden = catalog.hidden = false;
    forget.hidden = false;
    resolveCatalog({...result, returning});
  }

  function fail(text) {
    files = undefined;
    showChooser(text);
  }

  async function trySaved(ask) {
    if (!saved) return;
    lock("Checking the remembered CD folder…");
    let permission;
    try {
      permission = await saved.directory[ask ? "requestPermission" : "queryPermission"]({mode: "read"});
    } catch (_) {
      permission = "denied";
    }
    if (permission !== "granted") {
      showChooser("Reconnect the remembered CD folder, or choose the files again.");
      return;
    }
    try {
      await play(await folderFiles(saved.directory, saved.artwork), true);
    } catch (error) {
      fail(`The remembered CD files could not be opened. ${error.message} Choose the folder or files again.`);
    }
  }

  chooseFolder.addEventListener("click", async () => {
    lock("");
    try {
      const directory = await window.showDirectoryPicker({mode: "read", id: "nwo-cd"});
      await play(await folderFiles(directory), false, directory);
    } catch (error) {
      fail(error.name === "AbortError" ? "" : `${error.message} You can also choose individual CD files.`);
    } finally {
      forget.disabled = false;
    }
  });

  reconnect.addEventListener("click", () => trySaved(true).finally(() => { forget.disabled = false; }));

  picker.addEventListener("change", async () => {
    if (!picker.files.length) return;
    lock("");
    try {
      await play(matchingFiles(picker.files), false);
    } catch (error) {
      fail(error.message);
    } finally {
      forget.disabled = false;
    }
  });

  forget.addEventListener("click", async () => {
    forget.disabled = true;
    try {
      if (saved) await selection("readwrite");
      saved = files = undefined;
      navigator.serviceWorker.controller?.postMessage({type: "nwo-forget-files", id: key});
      if (active) location.reload();
      else showChooser("CD files cleared.");
    } catch (_) {
      notice.textContent = "Couldn’t clear the remembered folder. Try again or clear this site’s storage.";
    } finally {
      forget.disabled = false;
    }
  });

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
      if (folderPicker) saved = await selection().catch(() => undefined);
      if (saved) await trySaved(false);
      else showChooser();
    } catch (error) {
      message.textContent = error.message;
    } finally {
      forget.disabled = false;
    }
  }
  prepare();
})();
