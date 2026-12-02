import { expect, test } from '@playwright/test'

const version = 'fixture-pet-catalog-v1'

test('product list reports database errors and can retry to an empty state', async ({
  page,
}) => {
  let failed = true
  await page.route('**/api/v1/products?*', (route) =>
    failed
      ? route.fulfill({
          status: 503,
          json: { error: { code: 'CATALOG_UNAVAILABLE' } },
        })
      : route.fulfill({
          json: { mode: 'api', items: [], total: 0, dataset: null },
        }),
  )
  await page.goto('/products')
  await expect(page.getByRole('alert')).toContainText('无法加载商品列表')
  failed = false
  await page.getByRole('button', { name: '重新加载' }).click()
  await expect(page.getByRole('heading', { name: '暂无商品' })).toBeVisible()
})

for (const width of [375, 1280, 1440]) {
  test(`MySQL-backed Dashboard, catalog and detail share provenance at ${width}px`, async ({
    page,
  }) => {
    test.skip(
      process.env.CATALOG_DB_E2E !== '1',
      'Requires MySQL and the imported synthetic catalog',
    )
    const errors = []
    page.on('pageerror', (error) => errors.push(error.message))
    await page.setViewportSize({ width, height: 930 })
    await page.goto('/dashboard')
    const provenance = page.getByRole('region', { name: '数据来源' })
    await expect(provenance.getByText(version, { exact: true })).toBeVisible()
    await expect(
      provenance.getByText('构造样例', { exact: true }),
    ).toBeVisible()
    await expect(provenance.locator('code')).toHaveText(/^[0-9a-f]{64}$/)
    await expect(provenance.locator('time')).toHaveAttribute(
      'datetime',
      '2025-05-03T04:34:56.123456Z',
    )
    await expect(page.locator('.metric-value')).toHaveText(['3', '4', '2', '—'])
    await expect(page.locator('.coverage-figure svg')).toBeVisible()
    expect(
      await page.evaluate(() => document.documentElement.scrollWidth),
    ).toBe(width)

    await page.getByRole('link', { name: '查看收录商品' }).click()
    await expect(page).toHaveURL(
      /\/products\?dataset_version=fixture-pet-catalog-v1$/,
    )
    await expect(page.getByText('共 3 件商品')).toBeVisible()
    await expect(provenance.getByText(version, { exact: true })).toBeVisible()
    expect(
      await page.evaluate(() => document.documentElement.scrollWidth),
    ).toBe(width)

    await page.goto(`/products?dataset_version=${version}&page_size=2`)
    await expect(page.getByRole('button', { name: '上一页' })).toBeDisabled()
    await page.getByRole('link', { name: '下一页' }).click()
    await expect(
      page.getByRole('navigation', { name: '商品分页' }),
    ).toContainText('第 2 / 2 页')
    await page.getByRole('link', { name: '宠物梳 · 样例', exact: true }).click()
    await expect(
      page.getByRole('heading', { name: '宠物梳 · 样例', exact: true }),
    ).toBeVisible()
    await expect(
      provenance.getByText('构造样例', { exact: true }),
    ).toBeVisible()
    await expect(provenance.getByText(version, { exact: true })).toBeVisible()
    await expect(
      page.locator('.product-facts div').filter({ hasText: /^价格/ }),
    ).toContainText('未知')
    await expect(
      page.locator('.product-facts div').filter({ hasText: /^已收录评论/ }),
    ).toContainText('1')
    expect(
      await page.evaluate(() => document.documentElement.scrollWidth),
    ).toBe(width)
    await page.getByRole('link', { name: '返回商品列表' }).click()
    await expect(
      page.getByRole('navigation', { name: '商品分页' }),
    ).toContainText('第 2 / 2 页')
    expect(errors).toEqual([])
  })
}
