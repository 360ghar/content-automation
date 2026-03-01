import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { Modal, ModalBody, ModalFooter } from '../ui/Modal'
import { Button } from '../ui/Button'
import { Input } from '../ui/Input'
import { useProjectStore } from '../../stores/projectStore'

interface NewProjectModalProps {
  open: boolean
  onClose: () => void
}

export function NewProjectModal({ open, onClose }: NewProjectModalProps) {
  const navigate = useNavigate()
  const { createProject, isLoading } = useProjectStore()
  const [name, setName] = useState('')
  const [error, setError] = useState('')

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault()
    
    if (!name.trim()) {
      setError('Please enter a project name')
      return
    }

    try {
      const project = await createProject({ name: name.trim() })
      onClose()
      navigate(`/project/${project.id}`)
    } catch {
      setError('Failed to create project. Please try again.')
    }
  }

  const handleClose = () => {
    setName('')
    setError('')
    onClose()
  }

  return (
    <Modal
      open={open}
      onClose={handleClose}
      title="New Project"
      description="Give your project a name to get started"
      size="md"
    >
      <form onSubmit={handleSubmit}>
        <ModalBody>
          <Input
            label="Project Name"
            placeholder="e.g., My Awesome Video"
            value={name}
            onChange={(e) => {
              setName(e.target.value)
              setError('')
            }}
            error={error}
            autoFocus
          />
          <p className="text-sm text-surface-500 dark:text-surface-400 mt-3">
            You'll be able to describe your video idea after creating the project.
          </p>
        </ModalBody>
        <ModalFooter>
          <Button type="button" variant="ghost" onClick={handleClose}>
            Cancel
          </Button>
          <Button type="submit" variant="primary" loading={isLoading}>
            Create Project
          </Button>
        </ModalFooter>
      </form>
    </Modal>
  )
}