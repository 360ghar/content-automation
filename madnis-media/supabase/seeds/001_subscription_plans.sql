-- Madnis Media - Subscription Plans Seed Data
-- File: seeds/001_subscription_plans.sql-- Purpose: Default subscription plans fornew installations
-- Run after: 002_billing_schema.sql

INSERT INTO subscription_plans (name, tier, description, price_monthly, price_yearly, features, limits, sort_order) VALUES('Free','free','Get started with basic video generation',0,0,'["3 projects", "5 GB storage", "720p export", "Basic support", "Community access"]'::jsonb,'{"max_projects": 3, "storage_gb": 5, "max_video_length_minutes": 5, "priority": "low"}'::jsonb,1
),('Pro','pro','Professional video generation for creators',4900,47040,'["Unlimited projects", "100 GB storage", "4K export", "Priority support", "Advanced AI models", "Custom branding", "API access"]'::jsonb,'{"max_projects": -1,"storage_gb": 100, "max_video_length_minutes": 30, "priority": "high"}'::jsonb,2
),('Enterprise','enterprise','Custom solutions for teams and businesses',29900,287040,'["Everything in Pro", "Unlimited storage", "Dedicated support", "Custom AI training", "SLA guarantee", "SSO/SAML", "Audit logs", "Team collaboration"]'::jsonb,'{"max_projects": -1,"storage_gb": -1, "max_video_length_minutes": 120, "priority": "highest"}'::jsonb,3
);