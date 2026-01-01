'use client'

import { useQuery } from '@tanstack/react-query'
import { useParams, useRouter } from 'next/navigation'
import Layout from '@/components/Layout'
import { api } from '@/lib/api'
import { formatDate, getStatusColor, formatNumber } from '@/lib/utils'
import {
  LineChart,
  Line,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ResponsiveContainer,
} from 'recharts'
import { ArrowLeft, GitBranch, Clock, Server } from 'lucide-react'

export default function RunDetailPage() {
  const params = useParams()
  const router = useRouter()
  const runId = params.id as string

  const { data: run, isLoading } = useQuery({
    queryKey: ['run', runId],
    queryFn: async () => {
      const response = await api.get(`/runs/${runId}`)
      return response.data
    },
  })

  const { data: metricsSummary } = useQuery({
    queryKey: ['metrics-summary', runId],
    queryFn: async () => {
      const response = await api.get(`/metrics/${runId}/summary`)
      return response.data
    },
    enabled: !!runId,
  })

  // Fetch first metric for chart
  const firstMetricKey = run?.metrics_keys?.[0]
  const { data: metricSeries } = useQuery({
    queryKey: ['metric-series', runId, firstMetricKey],
    queryFn: async () => {
      const response = await api.get(`/metrics/${runId}/${firstMetricKey}`)
      return response.data
    },
    enabled: !!firstMetricKey,
  })

  if (isLoading) {
    return (
      <Layout>
        <div className="flex items-center justify-center h-64">
          <div className="animate-spin rounded-full h-8 w-8 border-b-2 border-primary-600"></div>
        </div>
      </Layout>
    )
  }

  if (!run) {
    return (
      <Layout>
        <div className="text-center py-12">
          <p className="text-gray-500">Run not found</p>
        </div>
      </Layout>
    )
  }

  // Prepare chart data
  const chartData = metricSeries?.steps?.map((step: number, i: number) => ({
    step,
    value: metricSeries.values[i],
  })) || []

  return (
    <Layout>
      <div className="space-y-6">
        {/* Header */}
        <div className="flex items-center space-x-4">
          <button
            onClick={() => router.back()}
            className="p-2 hover:bg-gray-100 rounded-lg"
          >
            <ArrowLeft className="h-5 w-5" />
          </button>
          <div>
            <h1 className="text-2xl font-bold text-gray-900">
              {run.name || run.run_id}
            </h1>
            <p className="text-gray-500">{run.run_id}</p>
          </div>
          <span
            className={`inline-flex items-center px-3 py-1 rounded-full text-sm font-medium ${getStatusColor(
              run.status
            )}`}
          >
            {run.status}
          </span>
        </div>

        {/* Info cards */}
        <div className="grid grid-cols-1 md:grid-cols-4 gap-4">
          <div className="card p-4">
            <div className="flex items-center space-x-2 text-gray-500 mb-1">
              <Clock className="h-4 w-4" />
              <span className="text-sm">Duration</span>
            </div>
            <p className="font-medium">
              {run.finished_at
                ? `${Math.round(
                    (new Date(run.finished_at).getTime() -
                      new Date(run.started_at).getTime()) /
                      1000
                  )}s`
                : 'Running...'}
            </p>
          </div>

          <div className="card p-4">
            <div className="flex items-center space-x-2 text-gray-500 mb-1">
              <GitBranch className="h-4 w-4" />
              <span className="text-sm">Git</span>
            </div>
            <p className="font-medium font-mono text-sm">
              {run.git_branch || 'N/A'}
            </p>
          </div>

          <div className="card p-4">
            <div className="flex items-center space-x-2 text-gray-500 mb-1">
              <Server className="h-4 w-4" />
              <span className="text-sm">Host</span>
            </div>
            <p className="font-medium">{run.host || 'N/A'}</p>
          </div>

          <div className="card p-4">
            <div className="text-gray-500 text-sm mb-1">Created</div>
            <p className="font-medium">{formatDate(run.created_at)}</p>
          </div>
        </div>

        <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
          {/* Metrics Chart */}
          <div className="card p-4">
            <h2 className="text-lg font-semibold mb-4">
              {firstMetricKey || 'Metrics'}
            </h2>
            {chartData.length > 0 ? (
              <div className="h-64">
                <ResponsiveContainer width="100%" height="100%">
                  <LineChart data={chartData}>
                    <CartesianGrid strokeDasharray="3 3" />
                    <XAxis dataKey="step" />
                    <YAxis />
                    <Tooltip />
                    <Line
                      type="monotone"
                      dataKey="value"
                      stroke="#2563eb"
                      strokeWidth={2}
                      dot={false}
                    />
                  </LineChart>
                </ResponsiveContainer>
              </div>
            ) : (
              <div className="h-64 flex items-center justify-center text-gray-500">
                No metrics logged
              </div>
            )}
          </div>

          {/* Summary Metrics */}
          <div className="card p-4">
            <h2 className="text-lg font-semibold mb-4">Summary</h2>
            <div className="space-y-3">
              {metricsSummary &&
                Object.entries(metricsSummary).map(([key, stats]: [string, any]) => (
                  <div
                    key={key}
                    className="flex items-center justify-between py-2 border-b border-gray-100"
                  >
                    <span className="font-medium">{key}</span>
                    <div className="text-sm text-gray-600">
                      <span className="mr-4">
                        last: <span className="font-mono">{formatNumber(stats.last)}</span>
                      </span>
                      <span className="mr-4">
                        min: <span className="font-mono">{formatNumber(stats.min)}</span>
                      </span>
                      <span>
                        max: <span className="font-mono">{formatNumber(stats.max)}</span>
                      </span>
                    </div>
                  </div>
                ))}
              {!metricsSummary ||
                (Object.keys(metricsSummary).length === 0 && (
                  <p className="text-gray-500">No metrics logged</p>
                ))}
            </div>
          </div>
        </div>

        {/* Config */}
        <div className="card p-4">
          <h2 className="text-lg font-semibold mb-4">Configuration</h2>
          <pre className="bg-gray-50 p-4 rounded-lg overflow-auto text-sm">
            {JSON.stringify(run.config, null, 2)}
          </pre>
        </div>

        {/* Notes */}
        {run.notes && (
          <div className="card p-4">
            <h2 className="text-lg font-semibold mb-4">Notes</h2>
            <p className="text-gray-600">{run.notes}</p>
          </div>
        )}
      </div>
    </Layout>
  )
}
