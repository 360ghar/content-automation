import { ErrorBoundary } from '@/components/ui/ErrorBoundary'
import { AppRouter } from '@/app/AppRouter'

function App() {
  return (
    <ErrorBoundary>
      <AppRouter />
    </ErrorBoundary>
  )
}

export default App
