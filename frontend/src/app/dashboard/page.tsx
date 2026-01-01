'use client'

import { useQuery } from '@tanstack/react-query'
import { useEffect } from 'react'
import { useRouter } from 'next/navigation'
import Layout from '@/components/Layout'
import { api } from '@/lib/api'
import { useAuthStore, useWorkspaceStore } from '@/lib/store'
import { formatRelativeTime, getStatusColor } from '@/lib/utils'
import { Play, Package, Box, TrendingUp, AlertCircle } from 'lucide-react'

export default function DashboardPage() {
  const router = useRouter()
  const { isAuthenticated, setUser } = useAuthStore()
  const { currentOrg, currentProject, setCurrentOrg } = useWorkspaceStore()

  // Fetch current user
  const { data: user } = useQuery({
    queryKey: ['me'],
    queryFn: async () => {
      const response = await api.get('/auth/me')
      return response.data
    },
    enabled: isAuthenticated,
  })

  // Fetch organizations
  const { data: orgs } = useQuery({
    queryKey: ['organizations'],
    queryFn: async () => {
      const response = await api.get('/orgs')
      return response.data
    },
    enabled: isAuthenticated,
  })

  // Set first org as current if none selected
  useEffect(() => {
    if (orgs && orgs.length > 0 && !currentOrg) {
      setCurrentOrg(orgs[0])
    }
  }, [orgs, currentOrg, setCurrentOrg])

  // Fetch projects
  const { data: projects } = useQuery({
    queryKey: ['projects', currentOrg?.id],
    queryFn: async () => {
      const response = await api.get('/projects', {
        params: { org_id: currentOrg?.id },
      })
      return response.data.items
    },
    enabled: !!currentOrg,
  })

  // Redirect if not authenticated
  useEffect(() => {
    if (!isAuthenticated) {
      router.push('/login')
    }
  }, [isAuthenticated, router])

  useEffect(() => {
    if (user) {
      setUser(user)
    }
  }, [user, setUser])

  if (!isAuthenticated) {
    return null
  }

  return (
    <Layout>
      <div className="space-y-6">
        <div>
          <h1 className="text-2xl font-bold text-gray-900">Dashboard</h1>
          <p className="text-gray-600">
            Welcome back, {user?.full_name || user?.email}
          </p>
        </div>

        {/* Stats */}
        <div className="grid grid-cols-1 md:grid-cols-4 gap-4">
          <StatCard
            title="Total Runs"
            value="--"
            icon={Play}
            trend="+12% this week"
          />
          <StatCard
            title="Artifacts"
            value="--"
            icon={Package}
          />
          <StatCard
            title="Models"
            value="--"
            icon={Box}
          />
          <StatCard
            title="Success Rate"
            value="--%"
            icon={TrendingUp}
          />
        </div>

        {/* Projects */}
        <div className="card">
          <div className="p-4 border-b border-gray-200">
            <h2 className="text-lg font-semibold">Projects</h2>
          </div>
          <div className="divide-y divide-gray-200">
            {projects && projects.length > 0 ? (
              projects.map((project: any) => (
                <div
                  key={project.id}
                  className="p-4 hover:bg-gray-50 cursor-pointer"
                  onClick={() => router.push(`/projects/${project.id}`)}
                >
                  <div className="flex items-center justify-between">
                    <div>
                      <h3 className="font-medium text-gray-900">{project.name}</h3>
                      <p className="text-sm text-gray-500">{project.description || 'No description'}</p>
                    </div>
                    <div className="text-sm text-gray-500">
                      {project.run_count} runs • {project.artifact_count} artifacts
                    </div>
                  </div>
                </div>
              ))
            ) : (
              <div className="p-8 text-center text-gray-500">
                <AlertCircle className="h-8 w-8 mx-auto mb-2" />
                <p>No projects yet</p>
                <button className="mt-2 btn btn-primary">Create Project</button>
              </div>
            )}
          </div>
        </div>
      </div>
    </Layout>
  )
}

function StatCard({
  title,
  value,
  icon: Icon,
  trend,
}: {
  title: string
  value: string
  icon: any
  trend?: string
}) {
  return (
    <div className="card p-4">
      <div className="flex items-center justify-between">
        <div>
          <p className="text-sm text-gray-500">{title}</p>
          <p className="text-2xl font-bold mt-1">{value}</p>
          {trend && <p className="text-xs text-green-600 mt-1">{trend}</p>}
        </div>
        <div className="p-3 bg-primary-50 rounded-lg">
          <Icon className="h-6 w-6 text-primary-600" />
        </div>
      </div>
    </div>
  )
}
