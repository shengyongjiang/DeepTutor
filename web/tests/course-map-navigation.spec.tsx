import { render, screen, within } from '@testing-library/react'
import { beforeEach, expect, it, vi } from 'vitest'
import { CategoryBody, CATEGORIES } from '@/components/sidebar/CategoryNavigation'
import { LearningNavigation } from '@/components/sidebar/LearningNavigation'
import { CommandPalette } from '@/components/sidebar/CommandPalette'
import { navVisibleUnderPolicy } from '@/components/sidebar/nav-entries'
import type { NavigationCategory } from '@/lib/navigation'

const state = vi.hoisted(() => ({ courseMap: false }))

vi.mock('@/extensions/course-map/availability', () => ({
  useCourseMapAvailable: () => state.courseMap,
}))
vi.mock('next/navigation', () => ({
  usePathname: () => '/ext/course-map',
  useSearchParams: () => new URLSearchParams(),
  useRouter: () => ({ push: vi.fn(), replace: vi.fn() }),
}))
vi.mock('react-i18next', () => ({
  useTranslation: () => ({ t: (key: string) => key, i18n: { language: 'en' } }),
}))
vi.mock('@/components/layout/AppShell', () => ({ useSidebarDrawer: () => null }))
vi.mock('@/features/capabilities/useCapabilityCatalog', () => ({ useCapabilityFilter: () => null }))
vi.mock('@/hooks/useLearningIndex', () => ({
  useLearningIndex: () => ({
    loading: false,
    failed: [],
    retry: vi.fn(),
    sources: { books: [], mastery: [], reading: [], watching: [], practice: [] },
  }),
}))
vi.mock('@/hooks/usePartnerNavigation', () => ({
  usePartnerNavigation: () => ({ data: { partners: [], groups: [] } }),
}))

beforeEach(() => {
  state.courseMap = false
  Element.prototype.scrollIntoView = vi.fn()
})

function navigation(category: NavigationCategory, allowedSurfaces: string[] | null = null) {
  return {
    category,
    categories: CATEGORIES.filter(item => navVisibleUnderPolicy(item.href, allowedSurfaces)),
    visited: [] as NavigationCategory[],
    select: () => {},
    allowedSurfaces,
  }
}

const shelf = (category: NavigationCategory, allowedSurfaces: string[] | null = null) => (
  <CategoryBody nav={navigation(category, allowedSurfaces)} collapsed={false} sessions={null} />
)

const courseMapRow = () => screen.queryByRole('link', { name: 'Course Map' })

it('offers the Course Map under Chat in the Home shelf only when the Space has one', () => {
  const off = render(shelf('home'))
  expect(courseMapRow()).toBeNull()
  off.unmount()

  state.courseMap = true
  render(shelf('home'))
  const row = courseMapRow()
  expect(row).toHaveAttribute('href', '/ext/course-map')
  // Directly under Chat, before the workspace tools, so a course Space opens
  // onto the course rather than onto a shelf the learner has to switch.
  const hrefs = screen.getAllByRole('link').map(link => link.getAttribute('href'))
  expect(hrefs.slice(0, 2)).toEqual(['/chat', '/ext/course-map'])
  expect(row).toHaveAttribute('aria-current', 'page')
})

it('keeps the Course Map out of a shelf whose learning policy does not allow it', () => {
  state.courseMap = true
  render(shelf('home', ['chat']))
  expect(courseMapRow()).toBeNull()
})

it('offers the Course Map beside All Learning when the Space has one', () => {
  const off = render(<LearningNavigation />)
  expect(courseMapRow()).toBeNull()
  off.unmount()

  state.courseMap = true
  render(<LearningNavigation />)
  const row = courseMapRow()
  expect(row).toHaveAttribute('href', '/ext/course-map')
  const region = within(screen.getByRole('region', { name: 'navigation.learningRecords' }))
  expect(region.queryByRole('link', { name: 'Course Map' })).toBeNull()
  expect(screen.getByRole('link', { name: 'navigation.allLearning' })).toBeInTheDocument()
})

it('finds the Course Map from the command palette in a course Space', () => {
  const palette = (open: boolean) => (
    <CommandPalette
      open={open}
      onClose={() => {}}
      categories={[]}
      allowedSurfaces={null}
      sessions={[]}
      onNewChat={() => {}}
    />
  )
  const off = render(palette(true))
  expect(screen.queryByRole('option', { name: /Course Map/ })).toBeNull()
  off.unmount()

  state.courseMap = true
  render(palette(true))
  const option = screen.getByRole('option', { name: /Course Map/ })
  expect(option).toBeInTheDocument()
  // The concept graph is the same feature's second view, so the palette offers
  // both in a Space that has a course.
  expect(screen.getByRole('option', { name: /Concept Graph/ })).toBeInTheDocument()
})
