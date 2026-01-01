'use client'

import { useQuery } from '@tanstack/react-query'
import Link from 'next/link'
import Layout from '@/components/Layout'
import { api } from '@/lib/api'
import { useWorkspaceStore } from '@/lib/store'
import { formatRelativeTime } from '@/lib/utils'
import { Box, ChevronRight, Check, Clock } from 'lucide-react'

const stageColors: Record<string, string> = {
  none: 'bg-gray-100 text-gray-600',
  staging: 'bg-yellow-100 text-yellow-700',
  production: 'bg-green-100 text-green-700',
  archived: 'bg-gray-100 text-gray-500',
}

export default function ModelsPage() {
  const { currentProject } = useWorkspaceStore()

  const { data, isLoading } = useQuery({
    queryKey: ['models', currentProject?.id],
    queryFn: async () => {
      const response = await api.get('/models', {
        params: { project_id: currentProject?.id },
      })
      return response.data
    },
    enabled: !!currentProject,
  })

  return (
    <Layout>
      <div className="space-y-6">
        <div>
          <h1 className="text-2xl font-bold text-gray-900">Model Registry</h1>
          <p className="text-gray-600">
            Manage registered models and their versions
          </p>
        </div>

        {!currentProject ? (
          <div className="card p-8 text-center text-gray-500">
            Please select a project to view models
          </div>
        ) : isLoading ? (
          <div className="card p-8 text-center">
            <div className="animate-spin rounded-full h-8 w-8 border-b-2 border-primary-600 mx-auto"></div>
          </div>
        ) : (
          <div className="card">
            <table className="w-full">
              <thead className="bg-gray-50">
                <tr>
                  <th className="px-4 py-3 text-left text-xs font-medium text-gray-500 uppercase">
                    Model
                  </th>
                  <th className="px-4 py-3 text-left text-xs font-medium text-gray-500 uppercase">
                    Staging
                  </th>
                  <th className="px-4 py-3 text-left text-xs font-medium text-gray-500 uppercase">
                    Production
                  </th>
                  <th className="px-4 py-3 text-left text-xs font-medium text-gray-500 uppercase">
                    Updated
                  </th>
                  <th className="px-4 py-3"></th>
                </tr>
              </thead>
              <tbody className="divide-y divide-gray-200">
                {data?.items?.map((model: any) => (
                  <tr key={model.id} className="hover:bg-gray-50">
                    <td className="px-4 py-4">
                      <div className="flex items-center space-x-3">
                        <div className="p-2 bg-primary-50 rounded-lg">
                          <Box className="h-5 w-5 text-primary-600" />
                        </div>
                        <div>
                          <p className="font-medium text-gray-900">{model.name}</p>
                          <p className="text-sm text-gray-500">
                            {model.description || 'No description'}
                          </p>
                        </div>
                      </div>
                    </td>
                    <td className="px-4 py-4">
                      <StageIndicator stage="staging" version="--" />
                    </td>
                    <td className="px-4 py-4">
                      <StageIndicator stage="production" version="--" />
                    </td>
                    <td className="px-4 py-4 text-sm text-gray-500">
                      {formatRelativeTime(model.updated_at)}
                    </td>
                    <td className="px-4 py-4">
                      <Link
                        href={`/models/${model.id}`}
                        className="text-primary-600 hover:text-primary-700"
                      >
                        <ChevronRight className="h-5 w-5" />
                      </Link>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>

            {data?.items?.length === 0 && (
              <div className="p-8 text-center text-gray-500">
                No models registered
              </div>
            )}
          </div>
        )}
      </div>
    </Layout>
  )
}

function StageIndicator({ stage, version }: { stage: string; version: string }) {
  if (version === '--') {
    return <span className="text-sm text-gray-400">--</span>
  }

  return (
    <span
      className={`inline-flex items-center px-2 py-1 rounded-full text-xs font-medium ${stageColors[stage]}`}
    >
      {stage === 'production' && <Check className="h-3 w-3 mr-1" />}
      {stage === 'staging' && <Clock className="h-3 w-3 mr-1" />}
      v{version}
    </span>
  )
}
