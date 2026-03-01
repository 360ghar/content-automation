-- Madnis Media Video Generation Platform - Billing Schema
-- Migration: 002_billing_schema.sql

-- ============================================================================
-- ENUM TYPES
-- ============================================================================

CREATE TYPE subscription_tier AS ENUM (
  'free',
  'pro',
  'enterprise'
);

CREATE TYPE subscription_status AS ENUM (
  'active',
  'canceled',
  'past_due',
  'trialing',
  'incomplete',
  'incomplete_expired',
  'unpaid',
  'paused'
);

CREATE TYPE payment_method_type AS ENUM (
  'card',
  'paypal'
);

CREATE TYPE invoice_status AS ENUM (
  'paid',
  'pending',
  'failed',
  'void',
  'refunded'
);

-- ============================================================================
-- SUBSCRIPTION PLANS TABLE
-- ============================================================================

CREATE TABLE subscription_plans (
  id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
  name TEXT NOT NULL,
  tier subscription_tier NOT NULL DEFAULT 'free',
  description TEXT,
  price_monthly INTEGER NOT NULL DEFAULT 0, -- in cents
  price_yearly INTEGER NOT NULL DEFAULT 0, -- in cents
  currency TEXT NOT NULL DEFAULT 'usd',
  features JSONB DEFAULT '[]'::jsonb, -- array of feature strings
  limits JSONB DEFAULT '{
    "max_projects": 3,
    "storage_gb": 5,
    "max_video_length_minutes": 5,
    "priority": "low"
  }'::jsonb,
  is_active BOOLEAN DEFAULT TRUE,
  stripe_price_id_monthly TEXT,
  stripe_price_id_yearly TEXT,
  sort_order INTEGER DEFAULT 0,
  created_at TIMESTAMPTZ DEFAULT NOW(),
  updated_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE INDEX idx_subscription_plans_tier ON subscription_plans(tier);
CREATE INDEX idx_subscription_plans_is_active ON subscription_plans(is_active);
CREATE INDEX idx_subscription_plans_sort_order ON subscription_plans(sort_order);

-- ============================================================================
-- USER SUBSCRIPTIONS TABLE
-- ============================================================================

CREATE TABLE user_subscriptions (
  id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
  user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  plan_id UUID NOT NULL REFERENCES subscription_plans(id),
  status subscription_status NOT NULL DEFAULT 'incomplete',
  stripe_subscription_id TEXT,
  stripe_customer_id TEXT,
  current_period_start TIMESTAMPTZ,
  current_period_end TIMESTAMPTZ,
  cancel_at_period_end BOOLEAN DEFAULT FALSE,
  canceled_at TIMESTAMPTZ,
  trial_start TIMESTAMPTZ,
  trial_end TIMESTAMPTZ,
  metadata JSONB DEFAULT '{}'::jsonb,
  created_at TIMESTAMPTZ DEFAULT NOW(),
  updated_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE INDEX idx_user_subscriptions_user_id ON user_subscriptions(user_id);
CREATE INDEX idx_user_subscriptions_plan_id ON user_subscriptions(plan_id);
CREATE INDEX idx_user_subscriptions_status ON user_subscriptions(status);
CREATE INDEX idx_user_subscriptions_current_period_end ON user_subscriptions(current_period_end);
CREATE INDEX idx_user_subscriptions_stripe_subscription_id ON user_subscriptions(stripe_subscription_id);

-- ============================================================================
-- PAYMENT METHODS TABLE
-- ============================================================================

CREATE TABLE payment_methods (
  id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
  user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  type payment_method_type NOT NULL DEFAULT 'card',
  stripe_payment_method_id TEXT,
  brand TEXT, -- visa, mastercard, amex, etc.
  last_four TEXT, -- last 4 digits
  expiry_month INTEGER,
  expiry_year INTEGER,
  is_default BOOLEAN DEFAULT FALSE,
  billing_name TEXT,
  billing_email TEXT,
  billing_address JSONB DEFAULT '{}'::jsonb,
  created_at TIMESTAMPTZ DEFAULT NOW(),
  updated_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE INDEX idx_payment_methods_user_id ON payment_methods(user_id);
CREATE INDEX idx_payment_methods_is_default ON payment_methods(user_id, is_default) WHERE is_default = TRUE;
CREATE INDEX idx_payment_methods_stripe_id ON payment_methods(stripe_payment_method_id);

-- ============================================================================
-- INVOICES TABLE
-- ============================================================================

CREATE TABLE invoices (
  id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
  user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  subscription_id UUID REFERENCES user_subscriptions(id) ON DELETE SET NULL,
  stripe_invoice_id TEXT,
  stripe_charge_id TEXT,
  amount INTEGER NOT NULL, -- in cents
  currency TEXT NOT NULL DEFAULT 'usd',
  status invoice_status NOT NULL DEFAULT 'pending',
  description TEXT,
  invoice_number TEXT,
  invoice_date TIMESTAMPTZ DEFAULT NOW(),
  period_start TIMESTAMPTZ,
  period_end TIMESTAMPTZ,
  paid_at TIMESTAMPTZ,
  pdf_url TEXT,
  metadata JSONB DEFAULT '{}'::jsonb,
  created_at TIMESTAMPTZ DEFAULT NOW(),
  updated_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE INDEX idx_invoices_user_id ON invoices(user_id);
CREATE INDEX idx_invoices_subscription_id ON invoices(subscription_id);
CREATE INDEX idx_invoices_status ON invoices(status);
CREATE INDEX idx_invoices_invoice_date ON invoices(invoice_date DESC);
CREATE INDEX idx_invoices_stripe_invoice_id ON invoices(stripe_invoice_id);

-- ============================================================================
-- TRIGGERS FOR updated_at TIMESTAMPS
-- ============================================================================

CREATE TRIGGER update_subscription_plans_updated_at
  BEFORE UPDATE ON subscription_plans
  FOR EACH ROW
  EXECUTE FUNCTION update_updated_at_column();

CREATE TRIGGER update_user_subscriptions_updated_at
  BEFORE UPDATE ON user_subscriptions
  FOR EACH ROW
  EXECUTE FUNCTION update_updated_at_column();

CREATE TRIGGER update_payment_methods_updated_at
  BEFORE UPDATE ON payment_methods
  FOR EACH ROW
  EXECUTE FUNCTION update_updated_at_column();

CREATE TRIGGER update_invoices_updated_at
  BEFORE UPDATE ON invoices
  FOR EACH ROW
  EXECUTE FUNCTION update_updated_at_column();

-- ============================================================================
-- ROW LEVEL SECURITY (RLS) POLICIES
-- ============================================================================

-- Enable RLS on all billing tables
ALTER TABLE subscription_plans ENABLE ROW LEVEL SECURITY;
ALTER TABLE user_subscriptions ENABLE ROW LEVEL SECURITY;
ALTER TABLE payment_methods ENABLE ROW LEVEL SECURITY;
ALTER TABLE invoices ENABLE ROW LEVEL SECURITY;

-- Subscription plans policies (public read-only)
CREATE POLICY "Subscription plans are publicly viewable"
  ON subscription_plans FOR SELECT
  USING (is_active = TRUE);

-- User subscriptions policies
CREATE POLICY "Users can view own subscriptions"
  ON user_subscriptions FOR SELECT
  USING (auth.uid() = user_id);

CREATE POLICY "Users can create own subscriptions"
  ON user_subscriptions FOR INSERT
  WITH CHECK (auth.uid() = user_id);

CREATE POLICY "Users can update own subscriptions"
  ON user_subscriptions FOR UPDATE
  USING (auth.uid() = user_id);

-- Payment methods policies
CREATE POLICY "Users can view own payment methods"
  ON payment_methods FOR SELECT
  USING (auth.uid() = user_id);

CREATE POLICY "Users can create own payment methods"
  ON payment_methods FOR INSERT
  WITH CHECK (auth.uid() = user_id);

CREATE POLICY "Users can update own payment methods"
  ON payment_methods FOR UPDATE
  USING (auth.uid() = user_id);

CREATE POLICY "Users can delete own payment methods"
  ON payment_methods FOR DELETE
  USING (auth.uid() = user_id);

-- Invoices policies
CREATE POLICY "Users can view own invoices"
  ON invoices FOR SELECT
  USING (auth.uid() = user_id);

CREATE POLICY "Users can create own invoices"
  ON invoices FOR INSERT
  WITH CHECK (auth.uid() = user_id);

-- ============================================================================
-- SEED DATA - DEFAULT PLANS
-- ============================================================================

INSERT INTO subscription_plans (name, tier, description, price_monthly, price_yearly, features, limits, sort_order) VALUES
(
  'Free',
  'free',
  'Get started with basic video generation',
  0,
  0,
  '["3 projects", "5 GB storage", "720p export", "Basic support", "Community access"]',
  '{"max_projects": 3, "storage_gb": 5, "max_video_length_minutes": 5, "priority": "low"}'::jsonb,
  1
),
(
  'Pro',
  'pro',
  'Professional video generation for creators',
  4900,
  47040,
  '["Unlimited projects", "100 GB storage", "4K export", "Priority support", "Advanced AI models", "Custom branding", "API access"]',
  '{"max_projects": -1, "storage_gb": 100, "max_video_length_minutes": 30, "priority": "high"}'::jsonb,
  2
),
(
  'Enterprise',
  'enterprise',
  'Custom solutions for teams and businesses',
  29900,
  287040,
  '["Everything in Pro", "Unlimited storage", "Dedicated support", "Custom AI training", "SLA guarantee", "SSO/SAML", "Audit logs", "Team collaboration"]',
  '{"max_projects": -1, "storage_gb": -1, "max_video_length_minutes": 120, "priority": "highest"}'::jsonb,
  3
);

-- ============================================================================
-- HELPER FUNCTIONS
-- ============================================================================

CREATE OR REPLACE FUNCTION get_user_subscription(p_user_id UUID)
RETURNS JSONB AS $$
DECLARE
  result JSONB;
BEGIN
  SELECT jsonb_build_object(
    'subscription', row_to_json(us.*),
    'plan', row_to_json(sp.*)
  ) INTO result
  FROM user_subscriptions us
  JOIN subscription_plans sp ON us.plan_id = sp.id
  WHERE us.user_id = p_user_id
  AND us.status IN ('active', 'trialing', 'past_due')
  ORDER BY us.created_at DESC
  LIMIT 1;

  RETURN result;
END;
$$ LANGUAGE plpgsql SECURITY DEFINER;

CREATE OR REPLACE FUNCTION get_user_usage_stats(p_user_id UUID)
RETURNS JSONB AS $$
DECLARE
  result JSONB;
  storage_bytes BIGINT;
  plan_limits JSONB;
BEGIN
  -- Get storage used (from assets table)
  SELECT COALESCE(SUM((metadata->>'file_size')::bigint), 0)
  INTO storage_bytes
  FROM assets a
  JOIN projects p ON a.project_id = p.id
  WHERE p.user_id = p_user_id;

  -- Get plan limits
  SELECT sp.limits INTO plan_limits
  FROM user_subscriptions us
  JOIN subscription_plans sp ON us.plan_id = sp.id
  WHERE us.user_id = p_user_id
  AND us.status IN ('active', 'trialing')
  ORDER BY us.created_at DESC
  LIMIT 1;

  -- Default to free plan limits if no active subscription
  IF plan_limits IS NULL THEN
    plan_limits := '{"max_projects": 3, "storage_gb": 5}'::jsonb;
  END IF;

  SELECT jsonb_build_object(
    'projects_count', (SELECT COUNT(*) FROM projects WHERE user_id = p_user_id),
    'storage_used_bytes', storage_bytes,
    'storage_limit_bytes', (plan_limits->>'storage_gb')::int * 1024 * 1024 * 1024,
    'monthly_spend', (
      SELECT COALESCE(SUM(amount), 0)
      FROM invoices
      WHERE user_id = p_user_id
      AND status = 'paid'
      AND invoice_date >= date_trunc('month', NOW())
    )
  ) INTO result;

  RETURN result;
END;
$$ LANGUAGE plpgsql SECURITY DEFINER;

-- ============================================================================
-- COMMENTS FOR DOCUMENTATION
-- ============================================================================

COMMENT ON TABLE subscription_plans IS 'Available subscription plans and pricing tiers';
COMMENT ON TABLE user_subscriptions IS 'User subscription records linking users to plans';
COMMENT ON TABLE payment_methods IS 'User payment methods for billing';
COMMENT ON TABLE invoices IS 'Billing invoices and payment history';

COMMENT ON TYPE subscription_tier IS 'Subscription tier levels';
COMMENT ON TYPE subscription_status IS 'Subscription lifecycle status';
COMMENT ON TYPE payment_method_type IS 'Payment method types';
COMMENT ON TYPE invoice_status IS 'Invoice payment status';
