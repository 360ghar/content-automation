import { useState, useEffect } from 'react'
import { cn } from '../lib/utils'
import { useAuthStore } from '../stores/authStore'
import { useBillingStore } from '../stores/billingStore'
import { billingService, type ApiAccess } from '../services/billingService'
import { Button } from '../components/ui/Button'
import { Input } from '../components/ui/Input'
import { Card, CardHeader, CardBody } from '../components/ui/Card'
import { Toggle } from '../components/ui/Toggle'
import { Select, SelectOption } from '../components/ui/Select'
import { Avatar } from '../components/ui/Avatar'
import { Badge } from '../components/ui/Badge'
import type { InvoiceStatus } from '@/types'

const aspectRatioOptions: SelectOption[] = [
  { value: '16:9', label: '16:9 (Landscape)' },
  { value: '9:16', label: '9:16 (Portrait)' },
  { value: '1:1', label: '1:1 (Square)' },
  { value: '4:3', label: '4:3 (Standard)' },
]

const frameRateOptions: SelectOption[] = [
  { value: '24', label: '24 fps (Cinematic)' },
  { value: '30', label: '30 fps (Standard)' },
  { value: '60', label: '60 fps (Smooth)' },
]

const languageOptions: SelectOption[] = [
  { value: 'en', label: 'English' },
  { value: 'es', label: 'Spanish' },
  { value: 'fr', label: 'French' },
  { value: 'de', label: 'German' },
  { value: 'ja', label: 'Japanese' },
]

type SettingsTab = 'account' | 'preferences' | 'notifications' | 'billing' | 'api'

export function SettingsPage() {
  const { user, updateProfile, isLoading } = useAuthStore()
  const {
    subscription,
    paymentMethods,
    invoices,
    usageStats,
    isLoadingSubscription,
    isLoadingPaymentMethods,
    isLoadingInvoices,
    isLoadingUsage,
    fetchSubscription,
    fetchPaymentMethods,
    fetchRecentInvoices,
    fetchUsageStats,
  } = useBillingStore()
  const [activeTab, setActiveTab] = useState<SettingsTab>('account')
  const [formData, setFormData] = useState({
    fullName: user?.full_name || '',
    email: user?.email || '',
    defaultAspectRatio: '16:9',
    defaultFrameRate: '30',
    defaultLanguage: 'en',
    emailNotifications: true,
    projectUpdates: true,
    marketingEmails: false,
    weeklyDigest: true,
  })
  const [saved, setSaved] = useState(false)
  const [apiAccess, setApiAccess] = useState<ApiAccess | null>(null)
  const [isLoadingApiAccess, setIsLoadingApiAccess] = useState(false)

  // Fetch billing data when billing tab is active
  useEffect(() => {
    if (activeTab === 'billing') {
      fetchSubscription()
      fetchPaymentMethods()
      fetchRecentInvoices()
      fetchUsageStats()
    }
  }, [activeTab, fetchSubscription, fetchPaymentMethods, fetchRecentInvoices, fetchUsageStats])

  useEffect(() => {
    if (activeTab !== 'api') return

    setIsLoadingApiAccess(true)
    billingService
      .getApiAccess()
      .then((payload) => setApiAccess(payload))
      .catch(() => setApiAccess(null))
      .finally(() => setIsLoadingApiAccess(false))
  }, [activeTab])

  // Helper functions for formatting
  const formatCurrency = (cents: number) => {
    return new Intl.NumberFormat('en-US', {
      style: 'currency',
      currency: 'USD',
    }).format(cents / 100)
  }

  const formatBytes = (bytes: number) => {
    if (bytes === 0) return '0 B'
    const k = 1024
    const sizes = ['B', 'KB', 'MB', 'GB', 'TB']
    const i = Math.floor(Math.log(bytes) / Math.log(k))
    return `${parseFloat((bytes / Math.pow(k, i)).toFixed(1))} ${sizes[i]}`
  }

  const formatDate = (dateString: string | null) => {
    if (!dateString) return 'N/A'
    return new Date(dateString).toLocaleDateString('en-US', {
      year: 'numeric',
      month: 'long',
      day: 'numeric',
    })
  }

  const getInvoiceStatusVariant = (status: InvoiceStatus): 'success' | 'warning' | 'error' | 'info' | 'default' => {
    switch (status) {
      case 'paid':
        return 'success'
      case 'pending':
        return 'warning'
      case 'failed':
        return 'error'
      case 'refunded':
        return 'info'
      default:
        return 'default'
    }
  }

  const getCardBrandIcon = (brand: string | null) => {
    const brandColors: Record<string, string> = {
      visa: 'from-blue-600 to-blue-400',
      mastercard: 'from-red-600 to-orange-400',
      amex: 'from-green-600 to-teal-400',
      discover: 'from-orange-600 to-yellow-400',
      default: 'from-slate-600 to-slate-400',
    }
    return brandColors[brand?.toLowerCase() || ''] || brandColors.default
  }

  const handleSave = async () => {
    try {
      await updateProfile({ full_name: formData.fullName })
      setSaved(true)
      setTimeout(() => setSaved(false), 2000)
    } catch (error) {
      console.error('Failed to save settings:', error)
    }
  }

  const tabs: { id: SettingsTab; label: string; icon: React.ReactNode }[] = [
    {
      id: 'account',
      label: 'Account',
      icon: (
        <svg className="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
          <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M16 7a4 4 0 11-8 0 4 4 0 018 0zM12 14a7 7 0 00-7 7h14a7 7 0 00-7-7z" />
        </svg>
      ),
    },
    {
      id: 'preferences',
      label: 'Preferences',
      icon: (
        <svg className="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
          <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M10.325 4.317c.426-1.756 2.924-1.756 3.35 0a1.724 1.724 0 002.573 1.066c1.543-.94 3.31.826 2.37 2.37a1.724 1.724 0 001.065 2.572c1.756.426 1.756 2.924 0 3.35a1.724 1.724 0 00-1.066 2.573c.94 1.543-.826 3.31-2.37 2.37a1.724 1.724 0 00-2.572 1.065c-.426 1.756-2.924 1.756-3.35 0a1.724 1.724 0 00-2.573-1.066c-1.543.94-3.31-.826-2.37-2.37a1.724 1.724 0 00-1.065-2.572c-1.756-.426-1.756-2.924 0-3.35a1.724 1.724 0 001.066-2.573c-.94-1.543.826-3.31 2.37-2.37.996.608 2.296.07 2.572-1.065z" />
          <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M15 12a3 3 0 11-6 0 3 3 0 016 0z" />
        </svg>
      ),
    },
    {
      id: 'notifications',
      label: 'Notifications',
      icon: (
        <svg className="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
          <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M15 17h5l-1.405-1.405A2.032 2.032 0 0118 14.158V11a6.002 6.002 0 00-4-5.659V5a2 2 0 10-4 0v.341C7.67 6.165 6 8.388 6 11v3.159c0 .538-.214 1.055-.595 1.436L4 17h5m6 0v1a3 3 0 11-6 0v-1m6 0H9" />
        </svg>
      ),
    },
    {
      id: 'billing',
      label: 'Billing',
      icon: (
        <svg className="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
          <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M3 10h18M7 15h1m4 0h1m-7 4h12a3 3 0 003-3V8a3 3 0 00-3-3H6a3 3 0 00-3 3v8a3 3 0 003 3z" />
        </svg>
      ),
    },
    {
      id: 'api',
      label: 'API',
      icon: (
        <svg className="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
          <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M10 20l4-16m4 4l4 4-4 4M6 16l-4-4 4-4" />
        </svg>
      ),
    },
  ]

  return (
    <div className="min-h-screen bg-surface-50 dark:bg-surface-950">
      <main className="max-w-5xl mx-auto px-6 py-8">
        <div className="mb-8 flex items-center justify-between gap-4">
          <h1 className="text-2xl font-semibold text-surface-900 dark:text-surface-100">
            Settings
          </h1>
          <Button variant="primary" onClick={handleSave} loading={isLoading}>
            {saved ? 'Saved!' : 'Save Changes'}
          </Button>
        </div>
        <div className="flex gap-8">
          <nav className="w-48 shrink-0">
            <div className="space-y-1">
              {tabs.map((tab) => (
                <button
                  key={tab.id}
                  onClick={() => setActiveTab(tab.id)}
                  className={cn(
                    'w-full flex items-center gap-3 px-3 py-2 rounded-lg text-sm font-medium transition-colors',
                    activeTab === tab.id
                      ? 'bg-primary-50 text-primary-700 dark:bg-primary-900/30 dark:text-primary-400'
                      : 'text-surface-600 dark:text-surface-400 hover:bg-surface-100 dark:hover:bg-surface-800'
                  )}
                >
                  {tab.icon}
                  {tab.label}
                </button>
              ))}
            </div>
          </nav>

          <div className="flex-1">
            {activeTab === 'account' && (
              <div className="space-y-6">
                <Card>
                  <CardHeader title="Profile Information" subtitle="Update your personal details" />
                  <CardBody>
                    <div className="flex items-start gap-6 mb-6">
                      <Avatar
                        src={user?.avatar_url ?? undefined}
                        name={user?.full_name || user?.email}
                        size="xl"
                      />
                      <div className="flex-1">
                        <Button variant="outline" size="sm">
                          Change Avatar
                        </Button>
                        <p className="text-xs text-surface-500 dark:text-surface-400 mt-2">
                          JPG, PNG or GIF. Max size 2MB.
                        </p>
                      </div>
                    </div>
                    <div className="grid gap-4">
                      <Input
                        label="Full Name"
                        value={formData.fullName}
                        onChange={(e) => setFormData({ ...formData, fullName: e.target.value })}
                      />
                      <Input
                        label="Email Address"
                        type="email"
                        value={formData.email}
                        disabled
                        hint="Contact support to change your email"
                      />
                    </div>
                  </CardBody>
                </Card>

                <Card>
                  <CardHeader title="Password" subtitle="Update your password" />
                  <CardBody>
                    <div className="grid gap-4">
                      <Input label="Current Password" type="password" />
                      <Input label="New Password" type="password" />
                      <Input label="Confirm New Password" type="password" />
                    </div>
                    <Button variant="outline" className="mt-4">
                      Update Password
                    </Button>
                  </CardBody>
                </Card>

                <Card className="border-error-200 dark:border-error-900">
                  <CardHeader title="Danger Zone" subtitle="Irreversible actions" />
                  <CardBody>
                    <div className="flex items-center justify-between">
                      <div>
                        <h4 className="font-medium text-surface-900 dark:text-surface-100">
                          Delete Account
                        </h4>
                        <p className="text-sm text-surface-500 dark:text-surface-400">
                          Permanently delete your account and all data
                        </p>
                      </div>
                      <Button variant="destructive" size="sm">
                        Delete Account
                      </Button>
                    </div>
                  </CardBody>
                </Card>
              </div>
            )}

            {activeTab === 'preferences' && (
              <div className="space-y-6">
                <Card>
                  <CardHeader title="Default Settings" subtitle="Applied to all new projects" />
                  <CardBody>
                    <div className="grid gap-4">
                      <Select
                        label="Default Aspect Ratio"
                        options={aspectRatioOptions}
                        value={formData.defaultAspectRatio}
                        onChange={(e) => setFormData({ ...formData, defaultAspectRatio: e.target.value })}
                      />
                      <Select
                        label="Default Frame Rate"
                        options={frameRateOptions}
                        value={formData.defaultFrameRate}
                        onChange={(e) => setFormData({ ...formData, defaultFrameRate: e.target.value })}
                      />
                      <Select
                        label="Default Language"
                        options={languageOptions}
                        value={formData.defaultLanguage}
                        onChange={(e) => setFormData({ ...formData, defaultLanguage: e.target.value })}
                      />
                    </div>
                  </CardBody>
                </Card>

                <Card>
                  <CardHeader title="Appearance" subtitle="Customize your experience" />
                  <CardBody>
                    <div className="flex items-center justify-between">
                      <div>
                        <h4 className="font-medium text-surface-900 dark:text-surface-100">
                          Theme
                        </h4>
                        <p className="text-sm text-surface-500 dark:text-surface-400">
                          Choose your preferred theme
                        </p>
                      </div>
                      <div className="flex gap-2">
                        <Button variant="outline" size="sm">
                          Light
                        </Button>
                        <Button variant="outline" size="sm">
                          Dark
                        </Button>
                        <Button variant="primary" size="sm">
                          System
                        </Button>
                      </div>
                    </div>
                  </CardBody>
                </Card>
              </div>
            )}

            {activeTab === 'notifications' && (
              <div className="space-y-6">
                <Card>
                  <CardHeader title="Email Notifications" subtitle="Manage your email preferences" />
                  <CardBody>
                    <div className="space-y-4">
                      <div className="flex items-center justify-between">
                        <div>
                          <h4 className="font-medium text-surface-900 dark:text-surface-100">
                            Project Updates
                          </h4>
                          <p className="text-sm text-surface-500 dark:text-surface-400">
                            Get notified when your projects are updated
                          </p>
                        </div>
                        <Toggle
                          checked={formData.projectUpdates}
                          onChange={(checked) => setFormData({ ...formData, projectUpdates: checked })}
                        />
                      </div>
                      <div className="flex items-center justify-between">
                        <div>
                          <h4 className="font-medium text-surface-900 dark:text-surface-100">
                            Weekly Digest
                          </h4>
                          <p className="text-sm text-surface-500 dark:text-surface-400">
                            Weekly summary of your activity
                          </p>
                        </div>
                        <Toggle
                          checked={formData.weeklyDigest}
                          onChange={(checked) => setFormData({ ...formData, weeklyDigest: checked })}
                        />
                      </div>
                      <div className="flex items-center justify-between">
                        <div>
                          <h4 className="font-medium text-surface-900 dark:text-surface-100">
                            Marketing Emails
                          </h4>
                          <p className="text-sm text-surface-500 dark:text-surface-400">
                            News about new features and promotions
                          </p>
                        </div>
                        <Toggle
                          checked={formData.marketingEmails}
                          onChange={(checked) => setFormData({ ...formData, marketingEmails: checked })}
                        />
                      </div>
                    </div>
                  </CardBody>
                </Card>
              </div>
            )}

            {activeTab === 'billing' && (
              <div className="space-y-6">
                {/* Current Plan */}
                <Card>
                  <CardHeader title="Current Plan" subtitle="Your subscription details" />
                  <CardBody>
                    {isLoadingSubscription ? (
                      <div className="flex items-center justify-center p-8">
                        <div className="animate-spin rounded-full h-8 w-8 border-b-2 border-primary-600"></div>
                      </div>
                    ) : subscription ? (
                      <>
                        <div className="flex items-center justify-between p-4 bg-surface-50 dark:bg-surface-800 rounded-xl mb-4">
                          <div>
                            <div className="flex items-center gap-2">
                              <h4 className="font-semibold text-surface-900 dark:text-surface-100 capitalize">
                                {subscription.plan?.name || 'Free'} Plan
                              </h4>
                              <Badge variant={subscription.status === 'active' ? 'success' : 'warning'}>
                                {subscription.status === 'active' ? 'Active' : subscription.status}
                              </Badge>
                              {subscription.cancel_at_period_end && (
                                <Badge variant="warning">Canceling</Badge>
                              )}
                            </div>
                            <p className="text-sm text-surface-500 dark:text-surface-400">
                              {subscription.plan && subscription.plan.price_monthly > 0
                                ? `${formatCurrency(subscription.plan.price_monthly)}/month`
                                : 'Free'}
                              {subscription.current_period_end && (
                                <> • {subscription.cancel_at_period_end ? 'Ends' : 'Renews'} on {formatDate(subscription.current_period_end)}</>
                              )}
                            </p>
                          </div>
                          <Button variant="outline" size="sm">
                            Manage
                          </Button>
                        </div>
                        <div className="grid grid-cols-3 gap-4 text-center">
                          <div className="p-3 bg-surface-50 dark:bg-surface-800 rounded-lg">
                            <p className="text-2xl font-bold text-surface-900 dark:text-surface-100">
                              {isLoadingUsage ? '-' : (usageStats?.projects_count ?? 0)}
                            </p>
                            <p className="text-sm text-surface-500 dark:text-surface-400">Projects</p>
                          </div>
                          <div className="p-3 bg-surface-50 dark:bg-surface-800 rounded-lg">
                            <p className="text-2xl font-bold text-surface-900 dark:text-surface-100">
                              {isLoadingUsage ? '-' : formatBytes(usageStats?.storage_used_bytes ?? 0)}
                            </p>
                            <p className="text-sm text-surface-500 dark:text-surface-400">Storage Used</p>
                          </div>
                          <div className="p-3 bg-surface-50 dark:bg-surface-800 rounded-lg">
                            <p className="text-2xl font-bold text-surface-900 dark:text-surface-100">
                              {isLoadingUsage ? '-' : formatCurrency(usageStats?.monthly_spend ?? 0)}
                            </p>
                            <p className="text-sm text-surface-500 dark:text-surface-400">This Month</p>
                          </div>
                        </div>
                      </>
                    ) : (
                      <div className="text-center py-8">
                        <p className="text-surface-500 dark:text-surface-400 mb-4">
                          You don't have an active subscription
                        </p>
                        <Button variant="primary">View Plans</Button>
                      </div>
                    )}
                  </CardBody>
                </Card>

                {/* Payment Methods */}
                <Card>
                  <CardHeader
                    title="Payment Methods"
                    subtitle="Manage your payment details"
                    action={
                      <Button variant="outline" size="sm">
                        Add New
                      </Button>
                    }
                  />
                  <CardBody>
                    {isLoadingPaymentMethods ? (
                      <div className="flex items-center justify-center p-8">
                        <div className="animate-spin rounded-full h-8 w-8 border-b-2 border-primary-600"></div>
                      </div>
                    ) : paymentMethods.length > 0 ? (
                      <div className="space-y-3">
                        {paymentMethods.map((pm) => (
                          <div
                            key={pm.id}
                            className="flex items-center gap-4 p-4 border border-surface-200 dark:border-surface-700 rounded-xl"
                          >
                            <div className={`w-12 h-8 bg-gradient-to-r ${getCardBrandIcon(pm.brand)} rounded flex items-center justify-center text-white text-xs font-bold`}>
                              {pm.brand?.toUpperCase().slice(0, 4) || 'CARD'}
                            </div>
                            <div className="flex-1">
                              <p className="font-medium text-surface-900 dark:text-surface-100">
                                •••• •••• •••• {pm.last_four || '****'}
                                {pm.is_default && (
                                  <span className="ml-2 text-xs text-primary-600">Default</span>
                                )}
                              </p>
                              <p className="text-sm text-surface-500 dark:text-surface-400">
                                {pm.expiry_month && pm.expiry_year
                                  ? `Expires ${pm.expiry_month.toString().padStart(2, '0')}/${pm.expiry_year}`
                                  : 'No expiration'}
                              </p>
                            </div>
                            <div className="flex items-center gap-2">
                              {!pm.is_default && (
                                <Button variant="ghost" size="sm">
                                  Set Default
                                </Button>
                              )}
                              <Button variant="ghost" size="sm">
                                Edit
                              </Button>
                            </div>
                          </div>
                        ))}
                      </div>
                    ) : (
                      <div className="text-center py-8 border border-dashed border-surface-300 dark:border-surface-700 rounded-xl">
                        <p className="text-surface-500 dark:text-surface-400 mb-4">
                          No payment methods on file
                        </p>
                        <Button variant="outline" size="sm">
                          Add Payment Method
                        </Button>
                      </div>
                    )}
                  </CardBody>
                </Card>

                {/* Billing History */}
                <Card>
                  <CardHeader title="Billing History" subtitle="Past invoices" />
                  <CardBody>
                    {isLoadingInvoices ? (
                      <div className="flex items-center justify-center p-8">
                        <div className="animate-spin rounded-full h-8 w-8 border-b-2 border-primary-600"></div>
                      </div>
                    ) : invoices.length > 0 ? (
                      <div className="space-y-2">
                        {invoices.map((invoice) => (
                          <div
                            key={invoice.id}
                            className="flex items-center justify-between py-3 border-b border-surface-100 dark:border-surface-800 last:border-0"
                          >
                            <div className="flex flex-col">
                              <span className="text-sm text-surface-900 dark:text-surface-100">
                                {invoice.description || 'Subscription'}
                              </span>
                              <span className="text-xs text-surface-500 dark:text-surface-400">
                                {formatDate(invoice.invoice_date)}
                              </span>
                            </div>
                            <div className="flex items-center gap-4">
                              <span className="text-sm font-medium text-surface-900 dark:text-surface-100">
                                {formatCurrency(invoice.amount)}
                              </span>
                              <Badge variant={getInvoiceStatusVariant(invoice.status)} size="sm">
                                {invoice.status.charAt(0).toUpperCase() + invoice.status.slice(1)}
                              </Badge>
                              {invoice.pdf_url && (
                                <Button variant="ghost" size="sm">
                                  <svg className="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                                    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M12 10v6m0 0l-3-3m3 3l3-3m2 8H7a2 2 0 01-2-2V5a2 2 0 012-2h5.586a1 1 0 01.707.293l5.414 5.414a1 1 0 01.293.707V19a2 2 0 01-2 2z" />
                                  </svg>
                                </Button>
                              )}
                            </div>
                          </div>
                        ))}
                      </div>
                    ) : (
                      <div className="text-center py-8">
                        <p className="text-surface-500 dark:text-surface-400">
                          No invoices yet
                        </p>
                      </div>
                    )}
                  </CardBody>
                </Card>
              </div>
            )}

            {activeTab === 'api' && (
              <div className="space-y-6">
                <Card>
                  <CardHeader title="API Keys" subtitle="Manage your API access" />
                  <CardBody>
                    {isLoadingApiAccess ? (
                      <div className="text-sm text-surface-500 dark:text-surface-400">Loading API access…</div>
                    ) : (
                      <div className="bg-surface-50 dark:bg-surface-800 p-4 rounded-xl space-y-2">
                        <p className="text-sm text-surface-700 dark:text-surface-300">
                          Key-based access: {apiAccess?.key_based_access_enabled ? 'Enabled' : 'Not enabled'}
                        </p>
                        <p className="text-xs text-surface-500 dark:text-surface-400">
                          Keys issued: {apiAccess?.keys_issued ?? 0}
                        </p>
                        {!apiAccess?.key_based_access_enabled && (
                          <p className="text-xs text-surface-500 dark:text-surface-400">
                            Upgrade plan to enable long-lived API keys.
                          </p>
                        )}
                      </div>
                    )}
                  </CardBody>
                </Card>

                <Card>
                  <CardHeader title="API Documentation" subtitle="Learn how to use our API" />
                  <CardBody>
                    <p className="text-surface-600 dark:text-surface-400 mb-4">
                      Build custom integrations with the Madnis Media API. Access our comprehensive
                      documentation to get started.
                    </p>
                    <Button variant="outline">
                      View Documentation
                    </Button>
                  </CardBody>
                </Card>

                <Card>
                  <CardHeader title="Rate Limits" subtitle="Current usage and limits" />
                  <CardBody>
                    <div className="space-y-4">
                      <div>
                        <div className="flex justify-between text-sm mb-1">
                          <span className="text-surface-600 dark:text-surface-400">
                            API requests / minute
                          </span>
                          <span className="font-medium text-surface-900 dark:text-surface-100">
                            {(apiAccess?.requests_per_minute ?? 0).toLocaleString()}
                          </span>
                        </div>
                        <div className="h-2 bg-surface-200 dark:bg-surface-700 rounded-full">
                          <div className="h-2 bg-primary-500 rounded-full" style={{ width: '100%' }} />
                        </div>
                      </div>
                      <div>
                        <div className="flex justify-between text-sm mb-1">
                          <span className="text-surface-600 dark:text-surface-400">
                            Concurrent jobs
                          </span>
                          <span className="font-medium text-surface-900 dark:text-surface-100">
                            {apiAccess?.max_concurrent_jobs ?? 0}
                          </span>
                        </div>
                        <div className="h-2 bg-surface-200 dark:bg-surface-700 rounded-full">
                          <div className="h-2 bg-primary-500 rounded-full" style={{ width: '100%' }} />
                        </div>
                      </div>
                    </div>
                  </CardBody>
                </Card>
              </div>
            )}
          </div>
        </div>
      </main>
    </div>
  )
}