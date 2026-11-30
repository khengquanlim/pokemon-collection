CREATE INDEX IF NOT EXISTS idx_members_user ON collection_members(user_id);
CREATE INDEX IF NOT EXISTS idx_custom_collection ON custom_cards(collection_id,created_at DESC);
