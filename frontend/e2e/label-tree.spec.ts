// ACT-SURFACES: web.nav
// The label tree in the sidebar: a nested label folds with a real button (keyboard, aria-expanded)
// that sits beside the label's link, not inside it; a folded label stays folded after a rename;
// Enter in the rename dialog saves; deleting the label that is open goes back to the Inbox.
import type { Page } from '@playwright/test'
import { expect, test } from './fixtures'

async function label(page: Page, name: string): Promise<number> {
  const r = await page.request.post('/api/v1/labels', { data: { name } })
  expect(r.ok(), await r.text()).toBeTruthy()
  return ((await r.json()) as { id: number }).id
}

const link = (page: Page, id: number) => page.locator(`.sidebar a.nav-item[data-drop-view="label:${id}"]`)

test('a nested label folds by keyboard, stays folded after Enter renames it, and deleting the open label opens the Inbox', async ({ page }) => {
  const parent = await label(page, 'E2E Trips')
  const child = await label(page, 'E2E Trips/Rome')
  await page.goto('/mail/inbox')
  await expect(link(page, child)).toBeVisible()

  // The caret is a button beside the link, with its state.
  const caret = page.getByRole('button', { name: 'Collapse E2E Trips' })
  await expect(caret).toHaveAttribute('aria-expanded', 'true')
  expect(await link(page, parent).locator('button').count()).toBe(0)
  await caret.focus()
  await page.keyboard.press('Enter')
  await expect(link(page, child)).toHaveCount(0)
  await expect(page.getByRole('button', { name: 'Expand E2E Trips' })).toHaveAttribute('aria-expanded', 'false')

  // Rename with Enter: the label is still folded.
  await link(page, parent).hover()
  await page.getByRole('button', { name: 'Options for E2E Trips' }).click()
  await page.getByRole('menuitem', { name: 'Rename' }).click()
  const dlg = page.getByRole('dialog', { name: 'Rename label' })
  await dlg.getByRole('textbox').fill('E2E Travel')
  await page.keyboard.press('Enter')
  await expect(dlg).toHaveCount(0)
  await expect(link(page, parent)).toHaveAttribute('data-tip', 'E2E Travel')
  await expect(page.getByRole('button', { name: 'Expand E2E Travel' })).toBeVisible()
  await expect(link(page, child)).toHaveCount(0)

  // Delete the label that is open: the Inbox opens.
  await link(page, parent).click()
  await expect(page).toHaveURL(new RegExp(`/mail/label(:|%3A)${parent}`))
  await link(page, parent).hover()
  await page.getByRole('button', { name: 'Options for E2E Travel' }).click()
  await page.getByRole('menuitem', { name: 'Delete label' }).click()
  const confirm = page.getByRole('dialog', { name: 'Delete label' })
  await expect(confirm).toContainText('Its conversations stay.')
  await confirm.getByRole('button', { name: 'Delete' }).click()
  await expect(page).toHaveURL(/\/mail\/inbox/)
})
