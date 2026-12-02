import { expect, test } from '@playwright/test'

const title = /意图驱动的\s*软件工程学习范式/

for (const [width, height] of [[1920, 1080], [1366, 768], [1280, 720], [960, 900], [720, 900], [375, 812]]) {
  test(`首页在 ${width}×${height} 下保持真实内容且无页面级溢出`, async ({ page }) => {
    await page.setViewportSize({ width, height })
    await page.goto('/')
    await expect(page.getByRole('heading', { name: title })).toBeVisible()
    const route = page.locator('#teaching-framework')
    await expect(route.getByText('每一轮都经历八个工程阶段')).toBeVisible()
    await expect(route.getByText('教学框架 · 不表示实际项目进度')).toBeVisible()
    await expect(page.getByRole('button', { name: '体验物业管理完整示例' })).toBeVisible()
    await expect(page.getByRole('button', { name: '创建自己的项目' })).toBeVisible()
    await expect(page.locator('button[data-model-kind="round"]')).toHaveCount(4)
    await expect(page.locator('button[data-model-kind="stage"]')).toHaveCount(8)
    expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth + 1)).toBe(true)
    if (width >= 1280) {
      const bounds = (await route.boundingBox())!
      expect(bounds.y + bounds.height).toBeLessThanOrEqual(height)
    }
  })
}

test('首页导航指向真实内容，工作台入口打开项目侧栏', async ({ page }) => {
  await page.setViewportSize({ width: 1280, height: 900 })
  await page.goto('/')
  const nav = page.getByRole('navigation', { name: '首页导航' })
  const destinations = [
    ['项目理念', '#project-philosophy'],
    ['教学框架', '#teaching-framework'],
    ['实践案例', '#practice-case'],
    ['产品体验', '#home-projects'],
    ['项目成果', '#project-outcomes'],
  ]
  for (const [name, href] of destinations) {
    const link = nav.getByRole('link', { name })
    await expect(link).toHaveAttribute('href', href)
    await link.click()
    await expect(page).toHaveURL(new RegExp(`${href}$`))
    await expect(page.locator(href)).toBeVisible()
  }
  expect(await page.locator('.home-project-card').count()).toBeLessThanOrEqual(3)
  await expect(page.getByRole('button', { name: '学习与操作帮助' })).toBeVisible()
  await expect(page.getByText('其他小型练习')).toBeVisible()
  await page.getByRole('button', { name: '进入工作台' }).click()
  await expect(page.getByRole('complementary', { name: '项目侧栏' })).toHaveCSS('width', '254px')
  await expect(page.getByRole('heading', { name: '软件工程教学工作台' })).toBeVisible()
  expect((await page.locator('.shell > main').boundingBox())?.x).toBe(254)
  await page.getByRole('button', { name: '返回首页' }).click()
  await expect(page.getByRole('heading', { name: title })).toBeVisible()
})

test('模型的悬停和键盘操作联动说明，点击选择与路线同步', async ({ page }) => {
  await page.goto('/')
  const details = page.locator('#home-model-description')
  const round = page.locator('button[data-model-id="round-1"]')
  const stage = page.locator('button[data-model-id="verification"]')
  await expect(details.getByRole('heading', { name: '八阶段工程流程' })).toBeVisible()
  await round.hover()
  await expect(details.getByRole('heading', { name: '原型交付' })).toBeVisible()
  await expect(details.getByText('产出', { exact: true })).toBeVisible()
  await page.mouse.move(1, 1)
  await expect(details.getByRole('heading', { name: '八阶段工程流程' })).toBeVisible()
  await stage.focus()
  await expect(details.getByRole('heading', { name: '验证与复验' })).toBeVisible()
  await page.locator('#teaching-framework').getByRole('button', { name: '原型交付' }).hover()
  await expect(details.getByRole('heading', { name: '原型交付' })).toBeVisible()
  await page.mouse.move(1, 1)
  await expect(details.getByRole('heading', { name: '验证与复验' })).toBeVisible()
  await page.keyboard.press('Enter')
  await expect(stage).toHaveAttribute('aria-pressed', 'true')
  await expect(page.locator('#teaching-framework').getByRole('button', { name: '验证与复验' })).toHaveAttribute('aria-pressed', 'true')
})

test('首次加载真实案例时避免提前渲染，并且返回首页后刷新不恢复旧项目', async ({ page }) => {
  const errors: string[] = []
  page.on('pageerror', error => errors.push(error.message))
  let created = false
  await page.route('**/api/projects', async route => {
    if (route.request().method() === 'POST') {
      const response = await route.fetch()
      created = response.ok()
      await route.fulfill({ response })
    } else if (!created) {
      await route.fulfill({ json: [] })
    } else {
      await route.continue()
    }
  })
  await page.goto('/')
  await page.getByRole('button', { name: '体验物业管理完整示例' }).click()
  await expect(page.getByRole('navigation', { name: '当前迭代的项目流程' })).toBeVisible()
  expect(errors).toEqual([])
  await page.getByRole('button', { name: '返回首页' }).click()
  await expect(page.getByRole('heading', { name: title })).toBeVisible()
  await page.reload()
  await expect(page.getByRole('heading', { name: title })).toBeVisible()
})

test('键盘跳转、创建弹窗和减少动态效果可用', async ({ page }) => {
  await page.emulateMedia({ reducedMotion: 'reduce' })
  await page.goto('/')
  await expect(page.locator('.if-home-hero')).toHaveCSS('animation-name', 'none')
  await page.keyboard.press('Tab')
  await expect(page.getByRole('link', { name: '跳到当前任务' })).toBeFocused()
  await page.keyboard.press('Enter')
  await expect(page.locator('#workspace-main')).toBeFocused()
  await page.getByRole('button', { name: '创建自己的项目' }).click()
  const dialog = page.getByRole('dialog', { name: '创建 IntentFlow 项目' })
  await expect(dialog).toBeVisible()
  expect(await dialog.evaluate(element => element.scrollWidth <= element.clientWidth + 1)).toBe(true)
  await page.keyboard.press('Escape')
  await expect(dialog).toHaveCount(0)
})

test('200% 等效窄视口下关键操作仍然可达', async ({ page }) => {
  await page.setViewportSize({ width: 640, height: 450 })
  await page.goto('/')
  await expect(page.getByRole('button', { name: '体验物业管理完整示例' })).toBeVisible()
  await expect(page.getByRole('button', { name: '创建自己的项目' })).toBeVisible()
  await expect(page.getByRole('button', { name: '学习与操作指南' })).toBeVisible()
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth + 1)).toBe(true)
})
