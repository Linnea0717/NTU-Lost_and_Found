---
title: DB project - service setting

---

# 資料庫環境及相關設定
## supabase
- [DBM final project](https://supabase.com/dashboard/org/xlzorqrnzukuzqnpkcwk)
- 建好帳號可以聯絡 Peggy 幫你們加進 project

## mongoDB
- [NTU-Lost-and-Found](https://cloud.mongodb.com/v2/6afddec3e8254df051ccf133#/overview)
- 建好帳號可以聯絡 Peggy 幫你們加進 project

### NoSQL 設計
**位置**
- Atlas 叢集 `lostfound` → 資料庫 `lost_and_found` → collection `user_event`
- 叢集裡另有 `ntu_lost_found` → `user_events`（5 筆舊的範例資料），後端請連 `lost_and_found.user_event`，舊的可刪
- 共 17,680 筆：`search` 16,863 筆、`view_listing` 817 筆

**共通欄位**

所有事件都存在同一個 collection，以 `event_type` 區分。

| 欄位 | 型別 | 說明 |
| --- | --- | --- |
| `event_type` | string | `search` 或 `view_listing` |
| `ts` | Date | 事件時間，一律 UTC |
| `user_id` | string \| null | 對應 PostgreSQL `users.user_id`（如 `USER1036`）；未登入為 `null` |
| `session_key` | string | 12 碼 hex，前端存在 `sessionStorage`，以 `X-Session-Key` header 傳給後端，讓未登入者的行為也能串起來 |
| `device` | string | `desktop`／`mobile`，後端由 `User-Agent` 判定 |
| `payload` | object | 依事件類型不同，見下方 |

**有兩種 event_type：**
- search
    - 就是使用者搜尋的紀錄
    - 後端處理 `GET /api/items` 且帶有關鍵字或任一篩選條件時寫入。
    - `keyword`：使用者原始輸入；`keyword_norm`：正規化後的關鍵字，分析用這個欄位分組
      - 規則：NFKC（全形轉半形）→ 去頭尾空白 → 英文轉小寫 → 合併連續空白
      - 沒輸入關鍵字時兩者都是 `null`
    - `filters`：未使用的條件為 `null` 或空陣列；`type_ids`、`building_ids`、`colors` 都可複選（例如錢包＋證件 `["TYPE16", "TYPE03"]`）
    - `result_count`：搜尋結果筆數
```json
{
  "event_type": "search",
  "ts": { "$date": "2026-11-10T13:25:41Z" },
  "user_id": "USER1036",
  "session_key": "9f8e7d6c5b4a",
  "device": "desktop",
  "payload": {
    "keyword": "雨傘 ",
    "keyword_norm": "雨傘",
    "filters": {
      "type_ids": [],
      "building_ids": [],
      "colors": [],
      "found_date_from": null,
      "found_date_to": null
    },
    "result_count": 0
  }
}
```

- view_listing
    - 使用者點進 selling_item 商品詳情頁的紀錄
    - 前端打 `GET /selling-items/:item_id?session=:session_id` 拿商品詳情資訊時，後端在處理這支 API 的同時寫入事件
        - 這 API route 只是示意，應該是變成下面這條？
    - 後端處理販售商品詳情 `GET /api/sessions/{session_id}/items/{item_id}` 時寫入。
    - 前端要做商品詳情頁面！
        - 要讓使用者可以有看到商品，點進商品詳情頁面這個動作
    - `type_id`、`type_name`、`price`：寫入當下的快照，分析時不用再 join PostgreSQL
    - `already_reserved`：瀏覽當下是否已有 `pending_payment`／`completed` 的交易
    - `session_live`：瀏覽當下場次是否進行中
    - `seconds_to_start`：距離場次開始的秒數，負數代表已開始

```json
{
  "event_type": "view_listing",
  "ts": { "$date": "2026-11-10T12:05:00Z" },
  "user_id": null,
  "session_key": "0a1b2c3d4e5f",
  "device": "mobile",
  "payload": {
    "item_id": "ITEM1201291",
    "sell_session_id": "SESSION49001",
    "type_id": "TYPE18",
    "type_name": "雨傘",
    "price": 50,
    "already_reserved": true,
    "session_live": true,
    "seconds_to_start": -300
  }
}
```

**Index**
| Index | 用途 |
| --- | --- |
| `{ event_type: 1, ts: -1 }` | 依事件類型＋時間區間查詢（分析的主要入口） |
| `{ user_id: 1, ts: -1 }` | 查某使用者的行為紀錄 |
| `{ "payload.keyword_norm": 1 }` | 依關鍵字分組／查詢 |
| `{ "payload.item_id": 1, ts: -1 }` | 查某商品的瀏覽紀錄 |

## cloudflare r2
- [R2 Object Storage](https://dash.cloudflare.com/4d4eb6da75e35d2fa8f13e7e334a49cf/r2/overview)
> 建好帳號可以聯絡方婷幫你們加進 project
- 這是存每場 session 內 `selling_item` 的照片的地方
- 目前的目錄結構是
```
/
├── SESSIONxxxxx/          # session_id
│   │
│   ├── ITEMxxxxx.*         # item_id.<filetype>
│   └── ...
└── ...
SESSIONxxxxx (session_id) / ITEMxxxxx (item_id)
```
- 圖片 url 會是 
    - `https://pub-dd46c1d64e9249e59c26a8e9d4b80c5e.r2.dev/<檔案路徑>`
    - 例如：
    - `https://pub-dd46c1d64e9249e59c26a8e9d4b80c5e.r2.dev/SESSION49001/ITEM1201291.jpg`

R2 網站示意圖
![image](https://hackmd.io/_uploads/rJi6zuhAfx.png)
![image](https://hackmd.io/_uploads/HyIAG_hRMg.png)
![image](https://hackmd.io/_uploads/HybJXd2Rfl.png)

## 密碼的 hash function
- 目前資料庫存的密碼的 hash 是如下生出來的
    - 後端如果要用其他套件可以協助更改！
```python
import bcrypt

def hash_password(password):
    return bcrypt.hashpw(
        password.encode("utf-8"),
        bcrypt.gensalt(rounds=12)
    ).decode("utf-8")
```
- 原始 user 資料：[users_include_original_passwd.csv](https://drive.google.com/file/d/17NrpvE_w6-2z_hxXWwjqR67LPDiSpW-N/view?usp=drive_link)