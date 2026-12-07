-- 設計 C：部分索引（只包含招領中的物品）
CREATE INDEX idx_item_claiming_record
    ON item (record_time DESC, item_id DESC)
    WHERE current_status = 'claiming';

-- 設計 D：在 C 之上，再加依建築物、依類別的部分索引
CREATE INDEX idx_item_claiming_building
    ON item (found_building_id, record_time DESC, item_id DESC)
    WHERE current_status = 'claiming';

CREATE INDEX idx_item_claiming_type
    ON item (type_id, record_time DESC, item_id DESC)
    WHERE current_status = 'claiming';
