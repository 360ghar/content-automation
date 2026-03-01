import { useEffect, useState } from 'react'
import { User, Mail } from 'lucide-react'
import { Card, CardBody, CardFooter, CardHeader } from '../components/ui/Card'
import { Input } from '../components/ui/Input'
import { Button } from '../components/ui/Button'
import { useAuthStore } from '../stores/authStore'

export function ProfilePage() {
  const { user, isLoading, error, updateProfile, clearError } = useAuthStore()
  const [fullName, setFullName] = useState('')
  const [avatarUrl, setAvatarUrl] = useState('')
  const [saved, setSaved] = useState(false)

  useEffect(() => {
    setFullName(user?.full_name || '')
    setAvatarUrl(user?.avatar_url || '')
  }, [user])

  const handleSave = async () => {
    clearError()
    await updateProfile({
      full_name: fullName.trim() || null,
      avatar_url: avatarUrl.trim() || null,
    })
    setSaved(true)
  }

  return (
    <div className="max-w-2xl space-y-6">
      <div>
        <h1 className="text-2xl font-semibold text-surface-900 dark:text-surface-100">Profile</h1>
        <p className="text-sm text-surface-500 dark:text-surface-400">Manage your personal account details.</p>
      </div>

      <Card>
        <CardHeader title="Account details" />
        <CardBody className="space-y-4">
          <Input
            label="Email"
            value={user?.email || ''}
            disabled
            leftIcon={<Mail className="h-4 w-4" />}
          />
          <Input
            label="Full name"
            value={fullName}
            onChange={(e) => {
              setSaved(false)
              setFullName(e.target.value)
            }}
            leftIcon={<User className="h-4 w-4" />}
          />
          <Input
            label="Avatar URL"
            value={avatarUrl}
            onChange={(e) => {
              setSaved(false)
              setAvatarUrl(e.target.value)
            }}
            placeholder="https://..."
          />
          {error && <p className="text-sm text-error-600 dark:text-error-400">{error}</p>}
          {saved && <p className="text-sm text-success-600 dark:text-success-400">Profile updated successfully.</p>}
        </CardBody>
        <CardFooter>
          <Button loading={isLoading} onClick={handleSave}>Save changes</Button>
        </CardFooter>
      </Card>
    </div>
  )
}
