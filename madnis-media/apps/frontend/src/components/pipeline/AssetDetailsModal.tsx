import React, { useState } from 'react'
import { Card } from '../ui/Card'
import { Badge } from '../ui/Badge'
import type { AssetDetails } from './types'
import {
  Image,
  AlertCircle,
  Sparkles,
  X,
  Copy,
  CheckCircle2,
} from 'lucide-react'

interface AssetDetailsModalProps {
  asset: AssetDetails
  onClose: () => void
}

const CopyButton: React.FC<{ text: string }> = ({ text }) => {
  const [copied, setCopied] = useState(false)

  const handleCopy = async () => {
    await navigator.clipboard.writeText(text)
    setCopied(true)
    setTimeout(() => setCopied(false), 2000)
  }

  return (
    <button
      onClick={handleCopy}
      className="p-1.5 rounded-md hover:bg-surface-100 dark:hover:bg-surface-800 text-surface-500 hover:text-surface-700 dark:text-surface-400 dark:hover:text-surface-200 transition-colors"
      title={copied ? 'Copied!' : 'Copy to clipboard'}
    >
      {copied ? <CheckCircle2 className="h-4 w-4 text-success-500" /> : <Copy className="h-4 w-4" />}
    </button>
  )
}

export const AssetDetailsModal: React.FC<AssetDetailsModalProps> = ({ asset, onClose }) => {
  const [activeTab, setActiveTab] = useState<'preview' | 'prompt' | 'params' | 'qc' | 'history'>('preview')

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/50">
      <div className="bg-white dark:bg-surface-900 rounded-xl shadow-2xl w-full max-w-4xl max-h-[90vh] overflow-hidden flex flex-col">
        {/* Header */}
        <div className="flex items-center justify-between px-6 py-4 border-b border-surface-200 dark:border-surface-800">
          <div>
            <h2 className="text-xl font-semibold text-surface-800 dark:text-surface-200">{asset.name}</h2>
            <p className="text-sm text-surface-500 dark:text-surface-400">{asset.type} • {asset.id}</p>
          </div>
          <div className="flex items-center gap-2">
            <Badge variant={asset.status === 'complete' ? 'success' : asset.status === 'failed' ? 'error' : 'info'}>
              {asset.status}
            </Badge>
            <button
              onClick={onClose}
              className="p-2 rounded-lg hover:bg-surface-100 dark:hover:bg-surface-800 text-surface-500"
            >
              <X className="h-5 w-5" />
            </button>
          </div>
        </div>

        {/* Tabs */}
        <div className="flex items-center gap-1 px-6 py-2 border-b border-surface-200 dark:border-surface-800">
          {(['preview', 'prompt', 'params', 'qc', 'history'] as const).map((tab) => (
            <button
              key={tab}
              onClick={() => setActiveTab(tab)}
              className={`px-4 py-2 rounded-lg text-sm font-medium transition-colors ${
                activeTab === tab
                  ? 'bg-primary-50 dark:bg-primary-950 text-primary-600 dark:text-primary-400'
                  : 'text-surface-600 dark:text-surface-400 hover:bg-surface-100 dark:hover:bg-surface-800'
              }`}
            >
              {tab.charAt(0).toUpperCase() + tab.slice(1)}
            </button>
          ))}
        </div>

        {/* Content */}
        <div className="flex-1 overflow-auto p-6">
          {activeTab === 'preview' && (
            <div className="space-y-4">
              {asset.fileUrl ? (
                <img
                  src={asset.fileUrl}
                  alt={asset.name}
                  className="w-full max-h-[60vh] object-contain rounded-lg"
                />
              ) : asset.thumbnail ? (
                <img
                  src={asset.thumbnail}
                  alt={asset.name}
                  className="w-full max-h-[60vh] object-contain rounded-lg"
                />
              ) : (
                <div className="h-64 flex items-center justify-center bg-surface-100 dark:bg-surface-800 rounded-lg">
                  <Image className="h-16 w-16 text-surface-400" />
                </div>
              )}
              {asset.references.length > 0 && (
                <div>
                  <h4 className="text-sm font-medium text-surface-700 dark:text-surface-300 mb-2">References Used</h4>
                  <div className="flex gap-2 flex-wrap">
                    {asset.references.map((ref) => (
                      <div key={ref.id} className="relative">
                        <img
                          src={ref.thumbnail}
                          alt={ref.name}
                          className="w-20 h-20 object-cover rounded-lg"
                        />
                        <span className="absolute bottom-0 right-0 bg-black/50 text-white text-xs px-1 rounded">
                          {Math.round(ref.weight * 100)}%
                        </span>
                      </div>
                    ))}
                  </div>
                </div>
              )}
            </div>
          )}

          {activeTab === 'prompt' && (
            <div className="space-y-4">
              <div>
                <div className="flex items-center justify-between mb-2">
                  <label className="text-sm font-medium text-surface-700 dark:text-surface-300">Positive Prompt</label>
                  <CopyButton text={asset.prompt.positive} />
                </div>
                <div className="p-3 bg-surface-50 dark:bg-surface-800 rounded-lg text-sm text-surface-700 dark:text-surface-300 font-mono whitespace-pre-wrap">
                  {asset.prompt.positive}
                </div>
              </div>
              {asset.prompt.negative && (
                <div>
                  <div className="flex items-center justify-between mb-2">
                    <label className="text-sm font-medium text-surface-700 dark:text-surface-300">Negative Prompt</label>
                    <CopyButton text={asset.prompt.negative} />
                  </div>
                  <div className="p-3 bg-surface-50 dark:bg-surface-800 rounded-lg text-sm text-surface-700 dark:text-surface-300 font-mono whitespace-pre-wrap">
                    {asset.prompt.negative}
                  </div>
                </div>
              )}
              {asset.prompt.full && (
                <div>
                  <div className="flex items-center justify-between mb-2">
                    <label className="text-sm font-medium text-surface-700 dark:text-surface-300">Full Prompt</label>
                    <CopyButton text={asset.prompt.full} />
                  </div>
                  <div className="p-3 bg-surface-50 dark:bg-surface-800 rounded-lg text-sm text-surface-700 dark:text-surface-300 font-mono whitespace-pre-wrap max-h-64 overflow-y-auto">
                    {asset.prompt.full}
                  </div>
                </div>
              )}
            </div>
          )}

          {activeTab === 'params' && (
            <div className="space-y-4">
              <h4 className="font-medium text-surface-800 dark:text-surface-200">Generation Parameters</h4>
              <div className="grid grid-cols-2 gap-4">
                {Object.entries(asset.generationParams).map(([key, value]) => (
                  <div key={key} className="p-3 bg-surface-50 dark:bg-surface-800 rounded-lg">
                    <label className="text-xs text-surface-500 dark:text-surface-400 uppercase">{key}</label>
                    <p className="text-sm font-medium text-surface-800 dark:text-surface-200">
                      {typeof value === 'object' ? JSON.stringify(value) : String(value)}
                    </p>
                  </div>
                ))}
              </div>
              {asset.inferenceTimeMs && (
                <div className="p-3 bg-primary-50 dark:bg-primary-950/30 rounded-lg">
                  <label className="text-xs text-primary-600 dark:text-primary-400 uppercase">Inference Time</label>
                  <p className="text-sm font-medium text-primary-800 dark:text-primary-200">
                    {(asset.inferenceTimeMs / 1000).toFixed(2)}s
                  </p>
                </div>
              )}
            </div>
          )}

          {activeTab === 'qc' && asset.qcResult && (
            <div className="space-y-4">
              <div className="flex items-center gap-4">
                <div className="text-4xl font-bold text-surface-800 dark:text-surface-200">
                  {asset.qcResult.score}
                </div>
                <div>
                  <Badge variant={asset.qcResult.passed ? 'success' : 'error'}>
                    {asset.qcResult.passed ? 'PASSED' : 'FAILED'}
                  </Badge>
                </div>
              </div>
              {asset.qcResult.issues.length > 0 && (
                <div>
                  <h4 className="font-medium text-error-700 dark:text-error-300 mb-2">Issues</h4>
                  <ul className="space-y-1">
                    {asset.qcResult.issues.map((issue, idx) => (
                      <li key={idx} className="flex items-start gap-2 text-sm text-error-600 dark:text-error-400">
                        <AlertCircle className="h-4 w-4 mt-0.5 flex-shrink-0" />
                        {issue}
                      </li>
                    ))}
                  </ul>
                </div>
              )}
              {asset.qcResult.suggestions.length > 0 && (
                <div>
                  <h4 className="font-medium text-surface-700 dark:text-surface-300 mb-2">Suggestions</h4>
                  <ul className="space-y-1">
                    {asset.qcResult.suggestions.map((suggestion, idx) => (
                      <li key={idx} className="flex items-start gap-2 text-sm text-surface-600 dark:text-surface-400">
                        <Sparkles className="h-4 w-4 mt-0.5 flex-shrink-0" />
                        {suggestion}
                      </li>
                    ))}
                  </ul>
                </div>
              )}
            </div>
          )}

          {activeTab === 'history' && (
            <div className="space-y-3">
              {asset.generationHistory.length === 0 ? (
                <p className="text-surface-500 dark:text-surface-400">No generation history available</p>
              ) : (
                asset.generationHistory.map((attempt) => (
                  <Card key={attempt.id} className="p-4">
                    <div className="flex items-center justify-between">
                      <span className="font-medium text-surface-800 dark:text-surface-200">
                        Attempt #{attempt.attemptNumber}
                      </span>
                      <Badge variant={attempt.status === 'complete' ? 'success' : attempt.status === 'failed' ? 'error' : 'info'}>
                        {attempt.status}
                      </Badge>
                    </div>
                    {attempt.errorMessage && (
                      <p className="mt-2 text-sm text-error-600 dark:text-error-400">{attempt.errorMessage}</p>
                    )}
                    {attempt.qcScore !== undefined && (
                      <p className="mt-1 text-sm text-surface-600 dark:text-surface-400">
                        QC Score: {attempt.qcScore}
                      </p>
                    )}
                    {attempt.createdAt && (
                      <p className="mt-1 text-xs text-surface-400 dark:text-surface-500">
                        {new Date(attempt.createdAt).toLocaleString()}
                      </p>
                    )}
                  </Card>
                ))
              )}
            </div>
          )}
        </div>
      </div>
    </div>
  )
}

export default AssetDetailsModal
