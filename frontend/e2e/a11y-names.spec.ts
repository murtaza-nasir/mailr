// Names, headings and landmarks that screen readers and speech input rely on, in every theme.
// - each inbox tab's and the bell's accessible name starts with the words on screen ("Inbox 22 new:
//     22 unread conversations"), so "click Inbox 22 new" finds it (WCAG 2.5.3, label in name);
// - the mail list has a level-one heading (Workspace shows one; the others have it for screen readers);
// - the toolbars, key hints, ribbon and compose windows sit inside a landmark;
// - the Custom accent is a radio button without aria-expanded.
// Covers: web.focus.
import type { Page } from '@playwright/test'
import { expect, test } from './fixtures'
import { THEMES } from './matrix'

/** The words of a string, lower case, without punctuation or brackets. */
const words = (s: string) => s.replace(/\([^)]*\)/g, ' ').toLowerCase().split(/[^\p{L}\p{N}]+/u).filter(Boolean)

async function nameStartsWithText(page: Page, selector: string) {
  return page.locator(selector).evaluateAll((els) =>
    els.map((el) => {
      const parts: string[] = []
      const walk = (n: Node) => {
        if (n.nodeType === Node.TEXT_NODE) parts.push(n.textContent ?? '')
        else if (n instanceof HTMLElement && n.getAttribute('aria-hidden') !== 'true' && getComputedStyle(n).display !== 'none') {
          parts.push(' ')
          n.childNodes.forEach(walk)
          parts.push(' ')
        }
      }
      el.childNodes.forEach(walk)
      return { text: parts.join(''), name: el.getAttribute('aria-label') ?? '' }
    }))
}

for (const theme of THEMES) {
  test(`${theme}: names start with the visible words; a heading; landmarks`, async ({ page }) => {
    await page.addInitScript((t) => localStorage.setItem('mailr.uiTheme', t), theme)
    await page.setViewportSize({ width: 1400, height: 900 })
    await page.goto('/mail/inbox')
    await expect(page.locator('[data-mail-list] [role="row"][data-id]').first()).toBeVisible()

    for (const { text, name } of await nameStartsWithText(page, '[data-mail-list] .cat-tab[aria-label], [data-testid="waiting-bell"]')) {
      const shown = words(text)
      expect(words(name).slice(0, shown.length), `${name} / ${text}`).toEqual(shown)
    }
    await expect(page.locator('h1')).not.toHaveCount(0)

    const loose = await page.evaluate(() =>
      [...document.querySelectorAll<HTMLElement>('.compose-dock, .d-toolbar, .f-hints, .ribbon')]
        .filter((el) => el.children.length > 0 && !el.closest('header, nav, main, aside, footer, section[aria-label], [role="region"][aria-label]'))
        .map((el) => el.className))
    expect(loose).toEqual([])
    // With a compose window open, the windows are a labelled section.
    await page.keyboard.press('c')
    await expect(page.getByRole('textbox', { name: 'To recipients' })).toBeVisible()
    expect(await page.evaluate(() => [...document.querySelectorAll('.compose-dock')]
      .every((el) => !el.children.length || !!el.closest('section[aria-label], main, aside')))).toBe(true)
  })
}

test('the Custom accent is a radio button without aria-expanded', async ({ page }) => {
  await page.goto('/settings/look')
  const custom = page.getByRole('radio', { name: 'Custom' })
  await expect(custom).toBeVisible()
  await expect(custom).not.toHaveAttribute('aria-expanded')
})
