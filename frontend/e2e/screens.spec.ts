/**
 * Every screen, driven the way a visitor would, against real computation.
 * With RE_SCREENSHOTS=1 it also saves the pictures used by the README.
 */
import { expect, test, type Page } from '@playwright/test'

const SHOTS = process.env.RE_SCREENSHOTS === '1'

let errors: string[] = []

test.beforeEach(({ page }) => {
  errors = []
  page.on('pageerror', (error) => errors.push(error.message))
  page.on('console', (message) => {
    if (message.type() === 'error') errors.push(message.text())
  })
})

test.afterEach(() => {
  expect(errors, 'the page reported errors').toEqual([])
})

async function capture(page: Page, name: string) {
  if (SHOTS) await page.screenshot({ path: `../docs/screenshots/${name}.png` })
}

const tick = async (page: Page) => Number(/tick ([\d,]+)/.exec(await page.locator('body').innerText())?.[1]?.replaceAll(',', '') ?? 0)

test('the landing page shows living specimens and links to every screen', async ({ page }) => {
  await page.goto('/')
  await expect(page.getByRole('heading', { level: 1 })).toBeVisible()
  await expect(page.getByText('The research question')).toBeVisible()
  await expect(page.getByRole('navigation', { name: 'Screens' }).getByRole('link')).toHaveCount(6)
  await page.waitForTimeout(6_000) // the bodies grow from single cells
  await capture(page, 'landing')
})

test('a universe runs, and an organism from the event feed can be inspected', async ({ page }) => {
  await page.goto('/universe')
  await page.getByRole('dialog', { name: 'Introduction' }).getByRole('button', { name: 'Skip' }).click()
  // The first universe is created already running.
  await expect(page.getByRole('button', { name: 'Pause', exact: true })).toBeVisible()
  await page.getByLabel('Ticks per second').selectOption('80')
  await expect.poll(() => tick(page), { timeout: 120_000 }).toBeGreaterThan(400)
  await page.getByRole('tab', { name: 'Events' }).click()
  await page.getByRole('button', { name: /· tick/ }).first().click()
  await page.getByRole('button', { name: 'Pause', exact: true }).click()
  await expect(page.getByRole('button', { name: 'Play', exact: true })).toBeVisible()
  await page.getByRole('tab', { name: 'Inspector' }).click()
  await expect(page.getByText('Family line')).toBeVisible()
  await capture(page, 'universe')
})

test('the specimen dish grows a body and heals a cut', async ({ page }) => {
  await page.goto('/laboratory')
  // Halo regrows reliably; the star-shaped plan sometimes stalls short (scripts/measure_regrowth.py).
  await page.getByLabel('Body plan genes').selectOption({ label: 'Halo' })
  await page.getByRole('button', { name: 'Start from one cell' }).click()
  await page.waitForTimeout(8_000)
  await page.getByRole('button', { name: 'Cut off the right side' }).click()
  await expect(page.getByText(/healed in \d+ steps/)).toBeVisible({ timeout: 90_000 })
  await capture(page, 'laboratory')
})

test('the scientist investigates a law and reports how well it did', async ({ page }) => {
  await page.goto('/scientist')
  await page.getByLabel('Discovery method').selectOption('sindy')
  await page.getByLabel('Experiments', { exact: true }).fill('5')
  await page.getByRole('button', { name: 'Start investigation' }).click()
  await expect(page.getByText('Leading hypothesis')).toBeVisible({ timeout: 150_000 })
  await capture(page, 'scientist')
})

test('two universes advance side by side', async ({ page }) => {
  await page.goto('/multiverse')
  await page.getByRole('button', { name: 'Create multiverse' }).click()
  // The new universes start running together.
  await expect(page.getByRole('button', { name: 'Pause all' })).toBeEnabled()
  await expect(page.getByRole('application', { name: /Universe Rich resources/ })).toBeVisible()
  await page.waitForTimeout(8_000)
  await page.getByRole('button', { name: 'Pause all' }).click()
  await expect(page.getByRole('button', { name: 'Play all' })).toBeVisible()
  await capture(page, 'multiverse')
})

test('the experiment builder and the observatory show real results', async ({ page }) => {
  await page.goto('/experiments')
  await expect(page.getByRole('heading', { level: 1, name: 'Experiments' })).toBeVisible()
  await page.goto('/observatory')
  await expect(page.getByRole('tab', { name: 'Population' })).toBeVisible()
  await page.waitForTimeout(3_000)
  await capture(page, 'observatory')
  await page.getByRole('tab', { name: 'Discovery results' }).click()
  await expect(page.getByText('Your investigations')).toBeVisible()
  await page.waitForTimeout(2_000)
  await capture(page, 'discovery')
})

test('the same universe can be viewed at an angle in 3D', async ({ page }) => {
  await page.goto('/universe')
  await page.getByRole('dialog', { name: 'Introduction' }).getByRole('button', { name: 'Skip' }).click()
  await page.getByRole('button', { name: '3D view' }).click()
  const view = page.getByRole('application', { name: /Universe view with/ })
  await expect(view.locator('canvas')).toBeVisible({ timeout: 60_000 })
  await page.waitForTimeout(4_000)
  await capture(page, 'universe-3d')
  await page.getByRole('button', { name: 'Flat map' }).click()
  await expect(view).toHaveJSProperty('tagName', 'CANVAS')
})

test('a screen whose files were replaced by a new build reloads itself', async ({ page }) => {
  let missing = true
  await page.route(/\/assets\/LaboratoryPage-.*\.js$/, (route) => {
    if (!missing) return route.continue()
    missing = false
    return route.fulfill({ status: 404 })
  })
  await page.goto('/scientist')
  await page.getByRole('link', { name: 'Laboratory' }).click()
  await expect(page.getByRole('heading', { level: 1, name: 'Laboratory' })).toBeVisible()
  expect(missing).toBe(false)
  errors = [] // the browser reports the missing file, as intended
})

test('a screen that cannot load says so and offers a reload', async ({ page }) => {
  await page.route(/\/assets\/LaboratoryPage-.*\.js$/, (route) => route.fulfill({ status: 404 }))
  await page.goto('/scientist')
  await page.getByRole('link', { name: 'Laboratory' }).click()
  await expect(page.getByRole('heading', { name: 'This screen did not load' })).toBeVisible()
  await expect(page.getByRole('link', { name: 'Universe' })).toBeVisible()
  errors = []
})
