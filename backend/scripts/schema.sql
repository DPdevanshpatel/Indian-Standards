-- Database Schema for IS Recommendation Engine
CREATE EXTENSION IF NOT EXISTS vector;

CREATE TABLE IF NOT EXISTS profiles (
    id UUID PRIMARY KEY REFERENCES auth.users(id) ON DELETE CASCADE,
    full_name TEXT, role TEXT NOT NULL DEFAULT 'user' CHECK (role IN ('user', 'admin')),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(), updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
ALTER TABLE profiles ENABLE ROW LEVEL SECURITY;
CREATE POLICY "Users can view own profile" ON profiles FOR SELECT USING (auth.uid() = id);
CREATE POLICY "Users can update own profile" ON profiles FOR UPDATE USING (auth.uid() = id);
CREATE POLICY "Admins can view all profiles" ON profiles FOR SELECT USING (EXISTS (SELECT 1 FROM profiles WHERE id = auth.uid() AND role = 'admin'));

CREATE TABLE IF NOT EXISTS standards (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(), is_code VARCHAR(50) NOT NULL UNIQUE, title TEXT NOT NULL,
    description TEXT, category VARCHAR(100), technical_keywords TEXT[], edition VARCHAR(50),
    status VARCHAR(20) NOT NULL DEFAULT 'active' CHECK (status IN ('active', 'withdrawn', 'superseded', 'under_review')),
    source_url TEXT, embedding VECTOR(384),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(), updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS idx_standards_is_code ON standards(is_code);
CREATE INDEX IF NOT EXISTS idx_standards_category ON standards(category);
CREATE INDEX IF NOT EXISTS idx_standards_status ON standards(status);
CREATE INDEX IF NOT EXISTS idx_standards_embedding ON standards USING ivfflat (embedding vector_cosine_ops) WITH (lists = 100);
ALTER TABLE standards ENABLE ROW LEVEL SECURITY;
CREATE POLICY "Anyone can view active standards" ON standards FOR SELECT USING (status = 'active');
CREATE POLICY "Admins can manage standards" ON standards FOR ALL USING (EXISTS (SELECT 1 FROM profiles WHERE id = auth.uid() AND role = 'admin'));

CREATE TABLE IF NOT EXISTS recommendation_history (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(), user_id UUID NOT NULL REFERENCES auth.users(id) ON DELETE CASCADE,
    requirement_text TEXT NOT NULL, result_count INTEGER NOT NULL DEFAULT 0,
    decision VARCHAR(30) NOT NULL CHECK (decision IN ('matches_found', 'no_confident_match', 'ambiguous_match', 'review_required')),
    processing_time_ms INTEGER NOT NULL, created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS idx_history_user_id ON recommendation_history(user_id);
CREATE INDEX IF NOT EXISTS idx_history_created_at ON recommendation_history(created_at DESC);
ALTER TABLE recommendation_history ENABLE ROW LEVEL SECURITY;
CREATE POLICY "Users can view own history" ON recommendation_history FOR SELECT USING (auth.uid() = user_id);
CREATE POLICY "Users can insert own history" ON recommendation_history FOR INSERT WITH CHECK (auth.uid() = user_id);

CREATE TABLE IF NOT EXISTS recommendation_results (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(), history_id UUID NOT NULL REFERENCES recommendation_history(id) ON DELETE CASCADE,
    standard_id UUID NOT NULL REFERENCES standards(id) ON DELETE CASCADE, similarity_score REAL NOT NULL CHECK (similarity_score >= 0 AND similarity_score <= 1),
    rank INTEGER NOT NULL CHECK (rank > 0 AND rank <= 3), explanation TEXT, created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS idx_results_history_id ON recommendation_results(history_id);
CREATE INDEX IF NOT EXISTS idx_results_standard_id ON recommendation_results(standard_id);
ALTER TABLE recommendation_results ENABLE ROW LEVEL SECURITY;
CREATE POLICY "Users can view own results" ON recommendation_results FOR SELECT USING (EXISTS (SELECT 1 FROM recommendation_history WHERE id = history_id AND user_id = auth.uid()));

CREATE OR REPLACE FUNCTION search_standards(query_embedding VECTOR(384), match_threshold FLOAT DEFAULT 0.60, match_count INT DEFAULT 10, status_filter VARCHAR(20) DEFAULT 'active')
RETURNS TABLE (id UUID, is_code VARCHAR(50), title TEXT, description TEXT, category VARCHAR(100), technical_keywords TEXT[], edition VARCHAR(50), status VARCHAR(20), source_url TEXT, similarity FLOAT)
LANGUAGE sql STABLE AS $$
    SELECT s.id, s.is_code, s.title, s.description, s.category, s.technical_keywords, s.edition, s.status, s.source_url, 1 - (s.embedding <=> query_embedding) AS similarity
    FROM standards s WHERE s.status = status_filter AND s.embedding IS NOT NULL AND 1 - (s.embedding <=> query_embedding) > match_threshold
    ORDER BY s.embedding <=> query_embedding LIMIT match_count;
$$;

CREATE OR REPLACE FUNCTION update_updated_at_column() RETURNS TRIGGER LANGUAGE plpgsql AS $$ BEGIN NEW.updated_at = NOW(); RETURN NEW; END; $$;
CREATE TRIGGER update_profiles_updated_at BEFORE UPDATE ON profiles FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();
CREATE TRIGGER update_standards_updated_at BEFORE UPDATE ON standards FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();

GRANT USAGE ON SCHEMA public TO anon, authenticated;
GRANT ALL ON ALL TABLES IN SCHEMA public TO anon, authenticated;
GRANT ALL ON ALL SEQUENCES IN SCHEMA public TO anon, authenticated;
GRANT EXECUTE ON FUNCTION search_standards TO anon, authenticated;