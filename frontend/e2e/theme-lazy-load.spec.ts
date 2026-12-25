// Each theme but Classic loads its code and styles on first use (themes/registry.ts). The list must
// never show before its theme's styles are in: on a start with the theme's file slow to arrive, the
// first frame with a mail list already has the theme's frame and stylesheet. A switch keeps the
// old theme on screen until the new one is ready, and a theme whose file cannot load gives way to
// Classic instead of a blank page.
import type { Page } from '@playwright/test'
import { expect, test } from './fixtures'
import { THEMES } from './matrix'

const LAZY = THEMES.filter((t) => t !== 'classic')

/** The theme's code file, as the development server and a build name it. */
const themeFile = (theme: string) => new RegExp(`/(src/themes/${theme}/index\\.tsx|assets/${theme}-[\\w-]+\\.js)(\\?|$)`)

/** Hold the theme's file back for `ms` (or fail it). */
async function slowTheme(page: Page, theme: string, ms: number, fail = false) {
  await page.route(themeFile(theme), async (route) => {
    await new Promise((r) => setTimeout(r, ms))
    if (fail) await route.abort()
    else await route.continue().catch(() => undefined)
  })
}

/** Records, from the first script on, what the page looked like when a mail list first appeared:
 *  the theme on <html>, the theme's frame, and whether a stylesheet with the theme's rules was in. */
async function watchFirstList(page: Page) {
  await page.addInitScript(() => {
    const w = window as unknown as { __firstList: unknown }
    // The rules sit in cascade layers (src/styles/layers.ts), and some in @media inside them.
    const has = (rules: CSSRuleList, cls: string): boolean =>
      [...rules].some((r) => (r as CSSStyleRule).selectorText?.includes(cls) || ('cssRules' in r && has((r as CSSGroupingRule).cssRules, cls)))
    const sheetHas = (cls: string) => [...document.styleSheets].some((s) => {
      try {
        return has(s.cssRules, cls)
      } catch {
        return false
      }
    })
    const check = () => {
      if (w.__firstList || !document.querySelector('[data-mail-list]')) return
      const ui = document.documentElement.dataset.uiTheme ?? ''
      w.__firstList = { ui, frame: !!document.querySelector(`.${ui}-app`), styles: sheetHas(`.${ui}-app`) }
    }
    new MutationObserver(check).observe(document, { childList: true, subtree: true })
  })
}

for (const theme of LAZY) {
  test(`${theme}: on a slow start the list first shows with its theme's frame and styles`, async ({ page }) => {
    await page.addInitScript((t) => localStorage.setItem('mailr.uiTheme', t), theme)
    await slowTheme(page, theme, 1500)
    await watchFirstList(page)
    await page.goto('/mail/inbox')
    await expect(page.locator('[data-mail-list] [role="row"][data-id]').first()).toBeVisible({ timeout: 15_000 })
    const first = await page.evaluate(() => (window as unknown as { __firstList: unknown }).__firstList)
    expect(first).toEqual({ ui: theme, frame: true, styles: true })
  })
}

test('a switch keeps the old theme on screen until the new one has loaded', async ({ page }) => {
  await slowTheme(page, 'desk', 1500)
  await page.goto('/mail/inbox')
  await expect(page.locator('[data-mail-list] [role="row"][data-id]').first()).toBeVisible()
  await page.getByRole('button', { name: 'Settings', exact: true }).first().click()
  const quick = page.getByRole('dialog', { name: 'Quick settings' })
  await quick.getByRole('radio', { name: /Desk/ }).click()
  // Still Classic while Desk's file is held back; then Desk, frame and list together.
  await page.waitForTimeout(500)
  await expect(page.locator('html')).toHaveAttribute('data-ui-theme', 'classic')
  await expect(page.locator('.app').first()).toBeVisible()
  await expect(page.locator('html')).toHaveAttribute('data-ui-theme', 'desk', { timeout: 10_000 })
  await expect(page.locator('.desk-app [data-mail-list] [role="row"][data-id]').first()).toBeVisible()
})

test('a theme whose file cannot load gives way to Classic', async ({ page }) => {
  await page.addInitScript(() => localStorage.setItem('mailr.uiTheme', 'cards'))
  await slowTheme(page, 'cards', 0, true)
  await page.goto('/mail/inbox')
  await expect(page.locator('[data-mail-list] [role="row"][data-id]').first()).toBeVisible({ timeout: 15_000 })
  await expect(page.locator('html')).toHaveAttribute('data-ui-theme', 'classic')
})
