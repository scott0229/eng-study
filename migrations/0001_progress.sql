-- 整個網站共用一列（id = 'shared'）。
-- data 是 JSON：{"marks":{"invoice":{"r":1,"w":3,"c":0}, ...}, "right":n, "wrong":n, "rightBase":n, "wrongBase":n}
CREATE TABLE IF NOT EXISTS progress (
  id         TEXT PRIMARY KEY,
  data       TEXT    NOT NULL,
  updated_at INTEGER NOT NULL
);
