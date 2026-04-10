import { useNavigate } from 'react-router-dom'

import { useProjectStore } from '@/stores/projectStore'
import { Modal, ModalBody } from '../ui/Modal'
import { ProjectSetupForm } from './ProjectSetupForm'

interface NewProjectModalProps {
  open: boolean
  onClose: () => void
}

export function NewProjectModal({ open, onClose }: NewProjectModalProps) {
  const navigate = useNavigate()
  const { createProject, isLoading } = useProjectStore()

  return (
    <Modal
      open={open}
      onClose={onClose}
      title="New Project"
      description="Configure your project before generation starts"
      size="lg"
    >
      <ModalBody>
        <ProjectSetupForm
          submitting={isLoading}
          autoFocusName
          onCancel={onClose}
          onSubmit={async (values) => {
            const project = await createProject(values)
            onClose()
            navigate(`/project/${project.id}`)
          }}
        />
      </ModalBody>
    </Modal>
  )
}
