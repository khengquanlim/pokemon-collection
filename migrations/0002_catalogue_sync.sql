CREATE TABLE IF NOT EXISTS catalogue_sync_requests (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  requested_by TEXT NOT NULL REFERENCES users(id),
  requested_at INTEGER NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_catalogue_sync_requested ON catalogue_sync_requests(requested_at DESC);
