// ACT-SURFACES: web.notes
// 1 Dec 2026: a note pasted into "Take a note" showed three lines in a scroll box, and an open
// note's window sat in the middle of the browser window, over the labels and the header. The box
// grows with its text, and the window opens across the middle of the notes, its top in place.
import { expect, test } from './fixtures'

const TEXT = ['Burger tour', 'Spot one, 1 Main St', 'Spot two, 2 Main St', 'Spot three, 3 Main St',
  'Spot four, 4 Main St', 'Spot five, 5 Main St', 'Spot six, 6 Main St'].join('\n')

test('the "Take a note" box grows with a pasted note', async ({ page }) => {
  await page.addInitScript(() => localStorage.setItem('mailr.uiTheme', 'classic'))
  await page.goto('/notes')
  await page.getByRole('button', { name: 'Take a note' }).click()
  const body = page.getByRole('textbox', { name: 'Note' })
  await body.fill(TEXT)
  // Every line shows: no scroll box.
  await expect.poll(() => body.evaluate((el) => el.scrollHeight - el.clientHeight)).toBeLessThanOrEqual(1)
  expect((await body.boundingBox())!.height).toBeGreaterThan(7 * 16)
})

for (const theme of ['classic', 'focus']) {
  test(`${theme}: an open note sits in the middle of the notes`, async ({ page }) => {
    await page.setViewportSize({ width: 1400, height: 900 })
    await page.addInitScript((t) => localStorage.setItem('mailr.uiTheme', t), theme)
    await page.request.post('/api/v1/notes', { data: { kind: 'text', title: 'Placement note', body: TEXT } })
    await page.goto('/notes')
    await page.locator('.nt-card').filter({ hasText: 'Placement note' }).click()
    const pane = page.getByTestId('note-pane')
    await expect(pane).toBeVisible()
    const notes = (await page.locator('.nt-scroll').boundingBox())!
    await expect.poll(async () => {
      const b = (await pane.boundingBox())!
      return Math.abs(b.x + b.width / 2 - (notes.x + notes.width / 2)) <= 2
    }).toBe(true)
    // The top stays where it is while the note grows.
    const top = (await pane.boundingBox())!.y
    await page.getByTestId('note-pane').getByRole('textbox', { name: 'Note' }).press('End')
    await page.keyboard.press('Enter')
    await page.keyboard.type('Spot seven')
    await expect.poll(async () => (await pane.boundingBox())!.y).toBe(top)
  })
}
