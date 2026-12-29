// AGRI LINK SUDAN — IndexedDB Offline Cache & Sync Queue (Decisions 20, 21, 47)
const DB_NAME = "agri_link_sudan_offline";
const DB_VER = 1;

function openOfflineDB() {
  return new Promise((resolve, reject) => {
    const req = indexedDB.open(DB_NAME, DB_VER);
    req.onupgradeneeded = () => {
      const db = req.result;
      if (!db.objectStoreNames.contains("cache")) {
        db.createObjectStore("cache", { keyPath: "key" });
      }
      if (!db.objectStoreNames.contains("sync_queue")) {
        db.createObjectStore("sync_queue", { keyPath: "client_mutation_id" });
      }
    };
    req.onsuccess = () => resolve(req.result);
    req.onerror = () => reject(req.error);
  });
}

window.OfflineStore = {
  async setCache(key, data) {
    try {
      const db = await openOfflineDB();
      const tx = db.transaction("cache", "readwrite");
      tx.objectStore("cache").put({ key, data, saved_at: new Date().toISOString() });
    } catch (_) {}
  },
  async getCache(key) {
    try {
      const db = await openOfflineDB();
      return await new Promise((resolve) => {
        const req = db.transaction("cache", "readonly").objectStore("cache").get(key);
        req.onsuccess = () => resolve(req.result || null);
        req.onerror = () => resolve(null);
      });
    } catch (_) {
      return null;
    }
  },
  async enqueue(entity_type, payload, operation = "create") {
    const db = await openOfflineDB();
    const item = {
      client_mutation_id: `mut_${Date.now()}_${Math.random().toString(36).slice(2, 8)}`,
      entity_type,
      operation,
      payload,
      client_updated_at: new Date().toISOString(),
    };
    return await new Promise((resolve, reject) => {
      const tx = db.transaction("sync_queue", "readwrite");
      tx.objectStore("sync_queue").put(item);
      tx.oncomplete = () => resolve(item);
      tx.onerror = () => reject(tx.error);
    });
  },
  async getQueue() {
    try {
      const db = await openOfflineDB();
      return await new Promise((resolve) => {
        const req = db.transaction("sync_queue", "readonly").objectStore("sync_queue").getAll();
        req.onsuccess = () => resolve(req.result || []);
        req.onerror = () => resolve([]);
      });
    } catch (_) {
      return [];
    }
  },
  async clearQueueIds(ids) {
    const db = await openOfflineDB();
    const tx = db.transaction("sync_queue", "readwrite");
    const store = tx.objectStore("sync_queue");
    ids.forEach((id) => store.delete(id));
    return new Promise((resolve) => { tx.oncomplete = () => resolve(); });
  }
};
