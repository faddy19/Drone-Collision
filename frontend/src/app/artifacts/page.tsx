'use client'

import { useQuery } from '@tanstack/react-query'
import { useState } from 'react'
import Link from 'next/link'
import Layout from '@/components/Layout'
import { api } from '@/lib/api'
import { useWorkspaceStore } from '@/lib/store'
import { formatRelativeTime } from '@/lib/utils'
import { Package, Database, FileCode, Image, ChevronRight } from 'lucide-react'

const typeIcons: Record<string, any> = {
  model: Package,
  dataset: Database,
  code: FileCode,
  image: Image,
  file: Package,
}

export default function ArtifactsPage() {
  const { currentProject } = useWorkspaceStore()
  const [typeFilter, setTypeFilter] = useState<string>('')

  const { data, isLoading } = useQuery({
    queryKey: ['artifacts', currentProject?.id, typeFilter],
    queryFn: async () => {
      const response = await api.get('/artifacts', {
        params: {
          project_id: currentProject?.id,
          type_filter: typeFilter || undefined,
        },
      })
      return response.data
    },
    enabled: !!currentProject,
  })

  return (
    <Layout>
      <div className="space-y-6">
        <div className="flex items-center justify-between">
          <div>
            <h1 className="text-2xl font-bold text-gray-900">Artifacts</h1>
            <p className="text-gray-600">
              Manage datasets, models, and files
            </p>
          </div>

          <select
            className="input w-40"
            value={typeFilter}
            onChange={(e) => setTypeFilter(e.target.value)}
          >
            <option value="">All types</option>
            <option value="model">Models</option>
            <option value="dataset">Datasets</option>
            <option value="code">Code</option>
            <option value="file">Files</option>
          </select>
        </div>

        {!currentProject ? (
          <div className="card p-8 text-center text-gray-500">
            Please select a project to view artifacts
          </div>
        ) : isLoading ? (
          <div className="card p-8 text-center">
            <div className="animate-spin rounded-full h-8 w-8 border-b-2 border-primary-600 mx-auto"></div>
          </div>
        ) : (
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
            {data?.items?.map((artifact: any) => {
              const Icon = typeIcons[artifact.type] || Package
              return (
                <Link
                  key={artifact.id}
                  href={`/artifacts/${artifact.id}`}
                  className="card p-4 hover:shadow-md transition-shadow"
                >
                  <div className="flex items-start space-x-3">
                    <div className="p-2 bg-primary-50 rounded-lg">
                      <Icon className="h-5 w-5 text-primary-600" />
                    </div>
                    <div className="flex-1 min-w-0">
                      <h3 className="font-medium text-gray-900 truncate">
                        {artifact.name}
                      </h3>
                      <p className="text-sm text-gray-500">
                        {artifact.type} • v{artifact.latest_version}
                      </p>
                      <p className="text-xs text-gray-400 mt-1">
                        Updated {formatRelativeTime(artifact.updated_at)}
                      </p>
                    </div>
                    <ChevronRight className="h-5 w-5 text-gray-400" />
                  </div>
                </Link>
              )
            })}
          </div>
        )}

        {data?.items?.length === 0 && (
          <div className="card p-8 text-center text-gray-500">
            No artifacts found
          </div>
        )}
      </div>
    </Layout>
  )
}
