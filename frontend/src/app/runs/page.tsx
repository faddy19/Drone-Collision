'use client'

import { useQuery } from '@tanstack/react-query'
import { useState } from 'react'
import Link from 'next/link'
import Layout from '@/components/Layout'
import { api } from '@/lib/api'
import { useWorkspaceStore } from '@/lib/store'
import { formatRelativeTime, getStatusColor } from '@/lib/utils'
import { Play, Filter, RefreshCw, ChevronRight } from 'lucide-react'

export default function RunsPage() {
  const { currentProject } = useWorkspaceStore()
  const [statusFilter, setStatusFilter] = useState<string>('')
  const [page, setPage] = useState(1)

  const { data, isLoading, refetch } = useQuery({
    queryKey: ['runs', currentProject?.id, statusFilter, page],
    queryFn: async () => {
      const response = await api.get('/runs', {
        params: {
          project_id: currentProject?.id,
          status_filter: statusFilter || undefined,
          page,
          page_size: 20,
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
            <h1 className="text-2xl font-bold text-gray-900">Runs</h1>
            <p className="text-gray-600">
              View and manage experiment runs
            </p>
          </div>

          <div className="flex items-center space-x-2">
            <select
              className="input w-40"
              value={statusFilter}
              onChange={(e) => setStatusFilter(e.target.value)}
            >
              <option value="">All statuses</option>
              <option value="running">Running</option>
              <option value="completed">Completed</option>
              <option value="failed">Failed</option>
            </select>

            <button
              onClick={() => refetch()}
              className="btn btn-secondary"
            >
              <RefreshCw className="h-4 w-4" />
            </button>
          </div>
        </div>

        {!currentProject ? (
          <div className="card p-8 text-center text-gray-500">
            Please select a project to view runs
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
                    Run
                  </th>
                  <th className="px-4 py-3 text-left text-xs font-medium text-gray-500 uppercase">
                    Status
                  </th>
                  <th className="px-4 py-3 text-left text-xs font-medium text-gray-500 uppercase">
                    Config
                  </th>
                  <th className="px-4 py-3 text-left text-xs font-medium text-gray-500 uppercase">
                    Created
                  </th>
                  <th className="px-4 py-3"></th>
                </tr>
              </thead>
              <tbody className="divide-y divide-gray-200">
                {data?.items?.map((run: any) => (
                  <tr key={run.id} className="hover:bg-gray-50">
                    <td className="px-4 py-3">
                      <div>
                        <p className="font-medium text-gray-900">
                          {run.name || run.run_id}
                        </p>
                        <p className="text-sm text-gray-500">{run.run_id}</p>
                      </div>
                    </td>
                    <td className="px-4 py-3">
                      <span
                        className={`inline-flex items-center px-2 py-1 rounded-full text-xs font-medium ${getStatusColor(
                          run.status
                        )}`}
                      >
                        {run.status}
                      </span>
                    </td>
                    <td className="px-4 py-3 text-sm text-gray-500">
                      {Object.entries(run.config || {})
                        .slice(0, 3)
                        .map(([k, v]) => `${k}=${v}`)
                        .join(', ')}
                    </td>
                    <td className="px-4 py-3 text-sm text-gray-500">
                      {formatRelativeTime(run.created_at)}
                    </td>
                    <td className="px-4 py-3">
                      <Link
                        href={`/runs/${run.id}`}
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
                No runs found
              </div>
            )}

            {/* Pagination */}
            {data?.pages > 1 && (
              <div className="px-4 py-3 border-t border-gray-200 flex items-center justify-between">
                <p className="text-sm text-gray-500">
                  Page {page} of {data.pages}
                </p>
                <div className="flex space-x-2">
                  <button
                    onClick={() => setPage(page - 1)}
                    disabled={page === 1}
                    className="btn btn-secondary disabled:opacity-50"
                  >
                    Previous
                  </button>
                  <button
                    onClick={() => setPage(page + 1)}
                    disabled={page >= data.pages}
                    className="btn btn-secondary disabled:opacity-50"
                  >
                    Next
                  </button>
                </div>
              </div>
            )}
          </div>
        )}
      </div>
    </Layout>
  )
}
