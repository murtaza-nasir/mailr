// A search with an operator the server cannot read says which part it did not understand, under
// the search chips, instead of only "No messages matched your search".
// Covers: web.search.
import { expect, test } from './fixtures'

test('a bad date and an unknown is: are named under the chips', async ({ page }) => {
  await page.goto('/mail/search?q=' + encodeURIComponent('before:2026/13/45 is:bogus'))
  await expect(page.getByTestId('search-not-understood')).toHaveText('Not understood: before:2026/13/45, is:bogus')
})

test('a search the server reads says nothing more', async ({ page }) => {
  await page.goto('/mail/search?q=' + encodeURIComponent('is:unread has:attachment'))
  await expect(page.getByRole('group', { name: 'Refine search' })).toBeVisible()
  await expect(page.getByTestId('search-not-understood')).toHaveCount(0)
})
