-- NTU Lost & Found — relational schema (PostgreSQL / Supabase)
-- 依 report.typ 2.3 Data Dictionary 建立
-- 註：USER 是 Postgres 保留字，因此資料表命名為 users；時間欄位使用 TIMESTAMPTZ。
-- 固定長度的代碼（building_id、type_id、學號、身分證末四碼）用剛好長度的 CHAR(n)，會持續增加的流水號 ID 用 VARCHAR(n)；電話存純數字（0912345678）。

-- ---------- 基礎資料 ----------
CREATE TABLE users (
  user_id       VARCHAR(10)  PRIMARY KEY,
  user_name     VARCHAR(20)  NOT NULL,
  passwd        VARCHAR(255) NOT NULL,
  phone_number  VARCHAR(20)  NOT NULL UNIQUE CHECK (phone_number ~ '^[0-9]+$'),
  email         VARCHAR(254) NOT NULL UNIQUE,
  role          VARCHAR(20)  NOT NULL CHECK (role IN ('member', 'authority', 'admin')),
  status        VARCHAR(10)  NOT NULL DEFAULT 'active' CHECK (status IN ('active', 'deleted'))
);

CREATE TABLE building (
  building_id  CHAR(5)      PRIMARY KEY,
  name         VARCHAR(100) NOT NULL,
  department   VARCHAR(20)  NOT NULL
);

CREATE TABLE authorities (
  user_id      VARCHAR(10) PRIMARY KEY
               REFERENCES users(user_id) ON DELETE CASCADE ON UPDATE CASCADE,
  building_id  CHAR(5) NOT NULL
               REFERENCES building(building_id) ON DELETE RESTRICT ON UPDATE CASCADE
);

CREATE TABLE type (
  type_id         CHAR(6)     PRIMARY KEY,
  name            VARCHAR(50) NOT NULL UNIQUE,
  max_claim_days  INT         NOT NULL,
  overdue_action  VARCHAR(20) NOT NULL CHECK (overdue_action IN (
                    'discard', 'sell', 'pending', 'donate', 'return_to_bank', 'send_to_police'))
);

CREATE TABLE sell_rule (
  type_id            CHAR(6) PRIMARY KEY
                     REFERENCES type(type_id) ON DELETE CASCADE ON UPDATE CASCADE,
  max_preserve_days  INT      NOT NULL
);

CREATE TABLE color (
  color_id    CHAR(7)     PRIMARY KEY,  
  color_name  VARCHAR(50) NOT NULL UNIQUE
);

-- ---------- 物品 ----------
CREATE TABLE item (
  item_id               VARCHAR(11)  PRIMARY KEY,
  name                  VARCHAR(100) NOT NULL,
  type_id               CHAR(6)      NOT NULL
                        REFERENCES type(type_id) ON DELETE RESTRICT ON UPDATE CASCADE,
  description           TEXT,
  found_time            TIMESTAMPTZ  NOT NULL,
  record_time           TIMESTAMPTZ  NOT NULL DEFAULT CURRENT_TIMESTAMP,
  found_building_id     CHAR(5)      NOT NULL
                        REFERENCES building(building_id) ON DELETE RESTRICT ON UPDATE CASCADE,
  found_floor           VARCHAR(20),
  location_description  TEXT,
  authority_id          VARCHAR(10)  NOT NULL
                        REFERENCES authorities(user_id) ON DELETE RESTRICT ON UPDATE CASCADE,
  current_status        VARCHAR(20)  NOT NULL CHECK (current_status IN (
                          'claiming', 'reclaimed', 'overdue_pending', 'pending_sale', 'selling',
                          'pending_payment', 'sold', 'waiting_disposal', 'disposed'))
);

CREATE TABLE item_colors (
  item_id  VARCHAR(11) REFERENCES item(item_id) ON DELETE CASCADE ON UPDATE CASCADE,
  color_id  CHAR(7)     REFERENCES color(color_id) ON DELETE RESTRICT ON UPDATE CASCADE,
  PRIMARY KEY (item_id, color_id)
);

CREATE TABLE item_status (
  item_id           VARCHAR(11) REFERENCES item(item_id) ON DELETE CASCADE ON UPDATE CASCADE,
  last_update_time  TIMESTAMPTZ,
  status            VARCHAR(20) NOT NULL CHECK (status IN (
                      'claiming', 'reclaimed', 'overdue_pending', 'pending_sale', 'selling',
                      'pending_payment', 'sold', 'waiting_disposal', 'disposed')),
  PRIMARY KEY (item_id, last_update_time)
);

CREATE TABLE item_reclaimed (
  item_id                VARCHAR(11) PRIMARY KEY
                         REFERENCES item(item_id) ON DELETE RESTRICT ON UPDATE CASCADE,
  claimant_user_id       VARCHAR(10)
                         REFERENCES users(user_id) ON DELETE SET NULL ON UPDATE CASCADE,
  claimant_student_id    CHAR(9),
  claimant_name          VARCHAR(50) NOT NULL,
  claimant_phone_number  VARCHAR(20) NOT NULL CHECK (claimant_phone_number ~ '^[0-9]+$'),
  claimant_id_last4      CHAR(4),
  reclaimed_time         TIMESTAMPTZ NOT NULL
);

-- 招領中物品的部分索引（報告 3.3、docs/DECISION.md）：只包含 current_status = 'claiming'（約 6%）。
-- 搜尋、依地點、依類別的列表與招領數都靠這三個索引；
-- 查詢的狀態條件必須是單一值 current_status = 'claiming'（見 backend/app/item_search.py）。
CREATE INDEX idx_item_claiming_record
  ON item (record_time DESC, item_id DESC)
  WHERE current_status = 'claiming';
CREATE INDEX idx_item_claiming_building
  ON item (found_building_id, record_time DESC, item_id DESC)
  WHERE current_status = 'claiming';
CREATE INDEX idx_item_claiming_type
  ON item (type_id, record_time DESC, item_id DESC)
  WHERE current_status = 'claiming';
-- ---------- 逾期販售 ----------
CREATE TABLE selling_session (
  session_id    VARCHAR(12) PRIMARY KEY,
  authority_id  VARCHAR(10) NOT NULL
                REFERENCES authorities(user_id) ON DELETE RESTRICT ON UPDATE CASCADE,
  start_time    TIMESTAMPTZ NOT NULL,
  end_time      TIMESTAMPTZ NOT NULL,
  CHECK (end_time > start_time)
);

CREATE TABLE selling_item (
  item_id       VARCHAR(11)   REFERENCES item(item_id) ON DELETE CASCADE ON UPDATE CASCADE,
  session_id    VARCHAR(12)   REFERENCES selling_session(session_id) ON DELETE CASCADE ON UPDATE CASCADE,
  selling_name  VARCHAR(100)  NOT NULL,
  photo_url     VARCHAR(2048),
  price         INT           NOT NULL,
  PRIMARY KEY (item_id, session_id)
);

CREATE TABLE sales (
  sale_id        VARCHAR(10) PRIMARY KEY,
  item_id        VARCHAR(11) NOT NULL,
  session_id     VARCHAR(12) NOT NULL,
  buyer_user_id  VARCHAR(10) NOT NULL
                 REFERENCES users(user_id) ON DELETE RESTRICT ON UPDATE CASCADE,
  order_time     TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
  pickup_time    TIMESTAMPTZ,
  status         VARCHAR(20) NOT NULL CHECK (status IN ('pending_payment', 'completed', 'cancelled', 'expired')),
  FOREIGN KEY (item_id, session_id) REFERENCES selling_item(item_id, session_id)
    ON DELETE RESTRICT ON UPDATE CASCADE
);

-- 同一件物品在任一時刻最多一筆有效交易（pending_payment 或 completed）。
-- 後端預約時以 FOR UPDATE 鎖住物品，此 index 是 DB 層的最後防線；
-- 後端以此名稱辨識違反並回 409 ITEM_ALREADY_RESERVED（docs/index-proposal.md）
CREATE UNIQUE INDEX sales_one_active_per_item
  ON sales (item_id)
  WHERE status IN ('pending_payment', 'completed');

-- ---------- 失物追蹤 ----------
CREATE TABLE member_track (
  track_id    VARCHAR(10) PRIMARY KEY,
  user_id     VARCHAR(10) NOT NULL
              REFERENCES users(user_id) ON DELETE CASCADE ON UPDATE CASCADE,
  created_at  TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
  expires_at  TIMESTAMPTZ NOT NULL,
  status      VARCHAR(20) NOT NULL CHECK (status IN ('active', 'paused', 'expired', 'found'))
);

CREATE TABLE track_item_types (
  track_id  VARCHAR(10) REFERENCES member_track(track_id) ON DELETE CASCADE ON UPDATE CASCADE,
  type_id   CHAR(6) REFERENCES type(type_id) ON DELETE CASCADE ON UPDATE CASCADE,
  PRIMARY KEY (track_id, type_id)
);

CREATE TABLE track_item_buildings (
  track_id     VARCHAR(10) REFERENCES member_track(track_id) ON DELETE CASCADE ON UPDATE CASCADE,
  building_id  CHAR(5) REFERENCES building(building_id) ON DELETE CASCADE ON UPDATE CASCADE,
  PRIMARY KEY (track_id, building_id)
);

CREATE TABLE track_item_keywords (
  track_id  VARCHAR(10)  REFERENCES member_track(track_id) ON DELETE CASCADE ON UPDATE CASCADE,
  keyword   VARCHAR(100),
  PRIMARY KEY (track_id, keyword)
);

CREATE TABLE track_item_colors (
  track_id  VARCHAR(10) REFERENCES member_track(track_id) ON DELETE CASCADE ON UPDATE CASCADE,
  color_id  CHAR(7)     REFERENCES color(color_id) ON DELETE CASCADE ON UPDATE CASCADE,
  PRIMARY KEY (track_id, color_id)
);

CREATE TABLE notification (
  notification_id  VARCHAR(10) PRIMARY KEY,
  track_id         VARCHAR(10) NOT NULL
                   REFERENCES member_track(track_id) ON DELETE CASCADE ON UPDATE CASCADE,
  item_id          VARCHAR(11) NOT NULL
                   REFERENCES item(item_id) ON DELETE CASCADE ON UPDATE CASCADE,
  notify_date      TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
  UNIQUE (track_id, item_id)
);
-- ---------- 其他索引（報告 3.3、docs/DECISION.md）----------
-- 管理者系統紀錄：每個來源依時間由新到舊讀取，再合併取前 N 筆（backend/app/logs.py）
CREATE INDEX idx_item_status_update
  ON item_status (last_update_time DESC, item_id DESC);
CREATE INDEX idx_item_reclaimed_time
  ON item_reclaimed (reclaimed_time DESC, item_id DESC);
CREATE INDEX idx_sales_order_time
  ON sales (order_time DESC, sale_id DESC);
CREATE INDEX idx_sales_pickup_time
  ON sales (pickup_time DESC, sale_id DESC)
  WHERE pickup_time IS NOT NULL;
CREATE INDEX idx_member_track_created
  ON member_track (created_at DESC, track_id DESC);
CREATE INDEX idx_notification_date
  ON notification (notify_date DESC, notification_id DESC);
-- 會員自己的領回與訂單紀錄
CREATE INDEX idx_item_reclaimed_claimant
  ON item_reclaimed (claimant_user_id, reclaimed_time DESC, item_id DESC)
  WHERE claimant_user_id IS NOT NULL;
CREATE INDEX idx_sales_buyer
  ON sales (buyer_user_id, order_time DESC);
-- 販售場次的物品與訂單（PostgreSQL 不會自動替外鍵欄位建索引）
CREATE INDEX idx_selling_item_session
  ON selling_item (session_id);
CREATE INDEX idx_sales_session_status
  ON sales (session_id, status);

-- ---------- Row Level Security ----------
-- 本系統由後端伺服器連線資料庫（不讓前端直接透過 Supabase Data API 存取），
-- 因此所有表開啟 RLS 且不設 policy：anon / authenticated 一律無法存取，
-- 後端以 postgres 或 service_role 連線則不受影響。
ALTER TABLE users                ENABLE ROW LEVEL SECURITY;
ALTER TABLE building             ENABLE ROW LEVEL SECURITY;
ALTER TABLE authorities          ENABLE ROW LEVEL SECURITY;
ALTER TABLE type                 ENABLE ROW LEVEL SECURITY;
ALTER TABLE sell_rule            ENABLE ROW LEVEL SECURITY;
ALTER TABLE color                ENABLE ROW LEVEL SECURITY;
ALTER TABLE item                 ENABLE ROW LEVEL SECURITY;
ALTER TABLE item_colors          ENABLE ROW LEVEL SECURITY;
ALTER TABLE item_status          ENABLE ROW LEVEL SECURITY;
ALTER TABLE item_reclaimed       ENABLE ROW LEVEL SECURITY;
ALTER TABLE selling_session      ENABLE ROW LEVEL SECURITY;
ALTER TABLE selling_item         ENABLE ROW LEVEL SECURITY;
ALTER TABLE sales                ENABLE ROW LEVEL SECURITY;
ALTER TABLE member_track         ENABLE ROW LEVEL SECURITY;
ALTER TABLE track_item_types     ENABLE ROW LEVEL SECURITY;
ALTER TABLE track_item_buildings ENABLE ROW LEVEL SECURITY;
ALTER TABLE track_item_keywords  ENABLE ROW LEVEL SECURITY;
ALTER TABLE track_item_colors    ENABLE ROW LEVEL SECURITY;
ALTER TABLE notification         ENABLE ROW LEVEL SECURITY;
