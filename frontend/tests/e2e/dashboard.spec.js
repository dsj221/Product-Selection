import { expect, test } from '@playwright/test'

const empty = {
  mode: 'api',
  dataset_version: null,
  source: null,
  counts: {
    products: null,
    reviews: null,
    categories: null,
    research_tasks: null,
  },
  category_coverage: [],
}
const checks = { mysql: 'up', redis: 'up', milvus: 'down' }

async function stubHealth(page) {
  await page.route('**/health/ready', (route) =>
    route.fulfill({
      status: 503,
      json: { error: { code: 'DEPENDENCY_UNAVAILABLE', details: { checks } } },
    }),
  )
}

for (const width of [375, 1280, 1440]) {
  test(`dashboard fits ${width}px and the navigation works`, async ({
    page,
  }) => {
    const pageErrors = []
    page.on('pageerror', (error) => pageErrors.push(error.message))
    await page.setViewportSize({ width, height: 900 })
    await stubHealth(page)
    await page.route('**/api/v1/dashboard/summary', (route) =>
      route.fulfill({ json: empty }),
    )
    await page.goto('/')

    await expect(page).toHaveURL(/\/dashboard$/)
    await expect(
      page.getByRole('heading', { name: '数据概览', exact: true }),
    ).toBeVisible()
    await expect(page.getByText('暂无商品覆盖数据')).toBeVisible()
    await expect(page.getByText('2/3 在线')).toBeVisible()
    expect(
      await page.evaluate(() => document.documentElement.scrollWidth),
    ).toBe(width)

    if (width === 375) {
      const opener = page.getByRole('button', { name: '打开导航' })
      await opener.click()
      await expect(
        page.getByRole('dialog', { name: '工作台导航' }),
      ).toBeVisible()
      await page.keyboard.press('Escape')
      await expect(
        page.getByRole('dialog', { name: '工作台导航' }),
      ).toBeHidden()
      await expect(opener).toBeFocused()
      await opener.click()
      await page
        .getByRole('navigation', { name: '主导航' })
        .getByRole('link', { name: '数据概览' })
        .click()
      await expect(
        page.getByRole('dialog', { name: '工作台导航' }),
      ).toBeHidden()
    } else {
      const sidebar = page.getByRole('complementary')
      await expect(sidebar).toHaveCSS('width', '232px')
      await page.getByRole('button', { name: '折叠侧栏' }).click()
      await expect(sidebar).toHaveCSS('width', '72px')
    }

    await page.getByRole('button', { name: '切换至深色主题' }).click()
    await page.reload()
    await expect(page.locator('html')).toHaveAttribute('data-theme', 'dark')
    await page.getByRole('link', { name: '查看服务状态' }).click()
    await expect(page).toHaveURL(/#service-status$/)
    expect(pageErrors).toEqual([])
  })
}

test('fixture is labeled and the chart follows the returned category counts', async ({
  page,
}) => {
  await stubHealth(page)
  await page.route('**/api/v1/dashboard/summary', (route) =>
    route.fulfill({
      json: {
        mode: 'fixture',
        dataset_version: 'fixture-pet-supplies-v1',
        source: '项目自建构造样例',
        counts: {
          products: 3,
          reviews: 4,
          categories: 2,
          research_tasks: null,
        },
        category_coverage: [
          { category: '喂食与饮水', count: 2 },
          { category: '出行用品', count: 1 },
        ],
      },
    }),
  )
  await page.goto('/dashboard')

  await expect(page.getByText('演示数据', { exact: true })).toHaveCount(2)
  await expect(page.getByText('fixture-pet-supplies-v1')).toBeVisible()
  await expect(page.locator('figure .chart svg')).toBeVisible()
  await expect(page.locator('figcaption')).toContainText(
    '喂食与饮水 2 件，出行用品 1 件',
  )
})

test('network errors remain visible and refresh can recover', async ({
  page,
}) => {
  let fail = true
  await page.route('**/api/v1/dashboard/summary', (route) =>
    fail ? route.fulfill({ status: 500 }) : route.fulfill({ json: empty }),
  )
  await stubHealth(page)
  await page.goto('/dashboard')
  await expect(page.getByRole('alert')).toContainText('无法加载数据概览')
  await expect(page.getByText('演示数据')).toHaveCount(0)
  fail = false
  await page.getByRole('button', { name: '刷新概览' }).click()
  await expect(page.getByText('暂无商品覆盖数据')).toBeVisible()
})
