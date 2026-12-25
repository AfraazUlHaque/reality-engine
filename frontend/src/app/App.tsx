import { lazy, Suspense } from 'react'
import { createBrowserRouter, Navigate, RouterProvider } from 'react-router-dom'
import { Spinner } from '../components/ui'
import UniversePage from '../features/universe/UniversePage'
import { RouteError } from './RouteError'
import { Shell } from './Shell'

const ScientistPage = lazy(() => import('../features/scientist/ScientistPage'))
const ExperimentsPage = lazy(() => import('../features/experiments/ExperimentsPage'))
const ObservatoryPage = lazy(() => import('../features/observatory/ObservatoryPage'))
const MultiversePage = lazy(() => import('../features/multiverse/MultiversePage'))
const LaboratoryPage = lazy(() => import('../features/artificial-life/LaboratoryPage'))
const LandingPage = lazy(() => import('../features/landing/LandingPage'))

const router = createBrowserRouter([
  {
    path: '/',
    errorElement: <RouteError />,
    element: (
      <Suspense fallback={<Spinner label="Loading" />}>
        <LandingPage />
      </Suspense>
    ),
  },
  {
    element: <Shell />,
    children: [
      {
        // Errors are shown inside the shell, so the navigation stays usable.
        errorElement: <RouteError />,
        children: [
          { path: 'universe', element: <UniversePage /> },
          { path: 'laboratory', element: <LaboratoryPage /> },
          { path: 'scientist', element: <ScientistPage /> },
          { path: 'multiverse', element: <MultiversePage /> },
          { path: 'experiments', element: <ExperimentsPage /> },
          { path: 'observatory', element: <ObservatoryPage /> },
          { path: '*', element: <Navigate to="/universe" replace /> },
        ],
      },
    ],
  },
])

export function App() {
  return <RouterProvider router={router} />
}
