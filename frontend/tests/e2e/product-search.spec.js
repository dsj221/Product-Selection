import { expect, test } from '@playwright/test'

const widths = [375, 1280, 1440]
const stubVersion = 'fixture-ui-search-v1'
const liveVersion = 'fixture-w3-reranker-pets-v1'
const api = '/api/v1/products'
const modelVersion = 'fixture-cross-encoder-v1'
const sample = {
  name: '商品搜索构造样例',
  version: stubVersion,
  source_kind: 'synthetic',
  fetched_at: null,
  source_url: null,
  checksum: 'a'.repeat(64),
}
const hits = [
  {
    product: {
      id: '1',
      title: '迷宫碗 · 构造样例',
      category: 'Feeding',
      marketplace: 'US',
      price: '39.95',
      currency: 'USD',
    },
    score: 3.0203,
  },
  {
    product: {
      id: '2',
      title: '定时喂食器 · 构造样例',
      category: 'Feeding',
      marketplace: 'US',
      price: '29.95',
      currency: 'USD',
    },
    score: -6.889,
  },
]

async function expectViewport(page, width) {
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBe(
    width,
  )
}

for (const width of widths) {
  test(`fixture search can load, fail, retry, filter and paginate at ${width}px`, async ({
    page,
  }) => {
    const errors = []
    const requests = []
    let releaseFailure
    const delayedFailure = new Promise((resolve) => {
      releaseFailure = resolve
    })
    page.on('pageerror', (error) => errors.push(error.message))
    await page.setViewportSize({ width, height: 930 })
    await page.route(`**${api}?*`, (route) =>
      route.fulfill({
        json: {
          mode: 'api',
          dataset: sample,
          dataset_version: stubVersion,
          items: hits.map((hit) => hit.product),
          total: hits.length,
        },
      }),
    )
    await page.route(`**${api}/2?*`, (route) =>
      route.fulfill({
        json: { dataset: sample, product: hits[1].product, stored_reviews: 0 },
      }),
    )
    await page.route(`**${api}/search`, async (route) => {
      const request = route.request().postDataJSON()
      requests.push(request)
      if (requests.length === 1) {
        await delayedFailure
        return route.fulfill({
          status: 503,
          json: {
            error: {
              code: 'MILVUS_UNAVAILABLE',
              request_id: 'fixture-failure',
            },
          },
        })
      }
      const ranked = request.filters.marketplace === 'CA' ? [] : hits
      const offset = (request.page - 1) * request.page_size
      return route.fulfill({
        json: {
          dataset: sample,
          dataset_version: stubVersion,
          items: ranked.slice(offset, offset + request.page_size),
          total: ranked.length,
          page: request.page,
          page_size: request.page_size,
          score_type: 'cross_encoder_logit',
          reranker_version: modelVersion,
        },
      })
    })

    await page.goto(`/products?dataset_version=${stubVersion}&page_size=1`)
    const keyword = page.getByRole('searchbox', { name: '搜索商品' })
    await expect(page.getByText('共 2 件商品')).toBeVisible()
    await keyword.fill('慢食喂食器')
    await page.getByLabel('类目').fill('Feeding')
    await page.getByLabel('站点').fill('US')
    await page.getByLabel('最高价').fill('3995')
    await keyword.press('Enter')
    await expect(page.getByRole('alert')).toContainText('请先填写币种')
    expect(requests).toHaveLength(0)
    await page.getByLabel('币种').fill('usd')
    await page.getByLabel('最低价').fill('0')
    await keyword.press('Enter')
    await expect(page.getByRole('status')).toContainText('正在搜索商品')
    await expectViewport(page, width)
    releaseFailure()
    await expect(page.getByRole('alert')).toContainText(
      '商品向量检索服务暂不可用',
    )
    await expect(page.getByRole('alert')).toContainText('fixture-failure')
    await expect(
      page.getByRole('link', { name: hits[0].product.title }),
    ).toHaveCount(0)
    await page.getByRole('button', { name: '重新加载' }).click()
    const first = page.getByRole('link', { name: hits[0].product.title })
    await expect(first).toBeVisible()
    expect(requests.slice(0, 2)).toEqual(
      Array(2).fill({
        query: '慢食喂食器',
        dataset_version: stubVersion,
        filters: {
          category: 'Feeding',
          marketplace: 'US',
          currency: 'USD',
          min_price_minor: 0,
          max_price_minor: 3995,
        },
        page: 1,
        page_size: 1,
      }),
    )
    const source = page.getByRole('region', { name: '数据来源' })
    await expect(source.getByText('构造样例', { exact: true })).toBeVisible()
    await expect(source.getByText(stubVersion, { exact: true })).toBeVisible()
    await expect(source.locator('code')).toHaveText(sample.checksum)
    await expect(page.getByText('3.020', { exact: true })).toBeVisible()
    await page.getByText('精排分数说明').click()
    await expect(page.getByText(`模型版本 ${modelVersion}`)).toBeVisible()
    await expectViewport(page, width)
    await page.getByRole('link', { name: '下一页' }).click()
    const second = page.getByRole('link', { name: hits[1].product.title })
    await expect(second).toBeVisible()
    await expect(page.getByText('-6.889', { exact: true })).toBeVisible()
    expect(requests.at(-1)).toEqual({ ...requests[0], page: 2 })
    await second.click()
    await expect(
      page.getByRole('heading', { name: hits[1].product.title }),
    ).toBeVisible()
    await page.getByRole('link', { name: '返回商品列表' }).click()
    await expect(second).toBeVisible()
    await expect(
      page.getByRole('navigation', { name: '商品分页' }),
    ).toContainText('第 2 / 2 页')

    await page.getByLabel('站点').fill('CA')
    await page.getByRole('button', { name: '搜索', exact: true }).click()
    await expect(
      page.getByRole('heading', { name: '没有匹配的商品' }),
    ).toBeVisible()
    expect(requests.at(-1).page).toBe(1)
    expect(requests.at(-1).filters.marketplace).toBe('CA')
    await expectViewport(page, width)
    await page.getByRole('button', { name: '清除搜索' }).click()
    await expect(page.getByText('共 2 件商品')).toBeVisible()
    expect(errors).toEqual([])
  })

  test(`@search-live searches indexed synthetic products at ${width}px`, async ({
    page,
  }) => {
    test.skip(
      process.env.PRODUCT_SEARCH_E2E !== '1',
      'Requires real search services and fixed weights',
    )
    test.setTimeout(120_000)
    const errors = []
    page.on('pageerror', (error) => errors.push(error.message))
    await page.setViewportSize({ width, height: 930 })
    await page.goto(`/products?dataset_version=${liveVersion}&page_size=1`)
    await expect(page.getByText('共 3 件商品')).toBeVisible()
    const keyword = page.getByRole('searchbox', { name: '搜索商品' })
    await keyword.fill(
      'Which bowl has raised maze ridges that divide kibble into small pockets?',
    )
    await keyword.press('Enter')
    const first = page.getByRole('link', {
      name: 'Maze puzzle bowl · Synthetic',
    })
    await expect(first).toBeVisible({ timeout: 90_000 })
    await expect(page.locator('.product-score strong')).toHaveText(/^3\.\d{3}$/)
    const source = page.getByRole('region', { name: '数据来源' })
    await expect(source.getByText(liveVersion, { exact: true })).toBeVisible()
    await expect(source.getByText('构造样例', { exact: true })).toBeVisible()
    await expect(source.locator('code')).toHaveText(/^[0-9a-f]{64}$/)
    await expectViewport(page, width)
    await page.getByRole('link', { name: '下一页' }).click()
    await expect(
      page.getByRole('link', {
        name: 'Automatic dog feeder for dry kibble · Synthetic',
      }),
    ).toBeVisible()
    await page.getByLabel('类目').fill('Feeding')
    await page.getByLabel('站点').fill('US')
    await page.getByLabel('币种').fill('USD')
    await page.getByLabel('最高价').fill('3995')
    await page.getByLabel('最低价').fill('3995')
    await page.getByRole('button', { name: '搜索', exact: true }).click()
    await expect(first).toBeVisible()
    await expect(page.getByText('共 1 件匹配商品，按相关性排序')).toBeVisible()
    await expect(page.getByText('价格 · USD 39.95')).toBeVisible()
    await page.getByLabel('最低价').fill('0')
    await page.getByLabel('最高价').fill('2994')
    await page.getByRole('button', { name: '搜索', exact: true }).click()
    await expect(
      page.getByRole('heading', { name: '没有匹配的商品' }),
    ).toBeVisible()
    await expectViewport(page, width)
    expect(errors).toEqual([])
  })
}
