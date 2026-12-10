import { expect, test } from '@playwright/test'

const title = /意图驱动的\s*软件工程学习范式/

test('证据闭环高亮关联阶段，四轮支持键盘预览和固定', async ({ page }) => {
  await page.goto('/#project-philosophy')
  const section = page.locator('#project-philosophy')
  await expect(section.locator('#teaching-framework')).toBeVisible()
  await expect(section.locator('.framework-evidence button')).toHaveCount(6)
  await section.getByRole('button', { name: /把判断写成约定/ }).hover()
  await expect(section.locator('.framework-stage-list .is-linked')).toHaveText([
    /需求与原型/, /工程设计/,
  ])
  const third = section.getByRole('button', { name: /第 3 轮/ })
  await third.focus()
  await expect(section.getByRole('heading', { name: '第 3 轮 · 八阶段实践' })).toBeVisible()
  await page.keyboard.press('Enter')
  await expect(third).toHaveAttribute('aria-pressed', 'true')
})

test('触屏可切换轮次、查看证据节点并保留深色资源区', async ({ browser }) => {
  const page = await browser.newPage({ viewport: { width: 390, height: 844 }, hasTouch: true, isMobile: true, reducedMotion: 'reduce' })
  try {
    await page.goto('/#teaching-framework')
    const section = page.locator('#project-philosophy')
    await section.getByRole('button', { name: /第 4 轮/ }).tap()
    await expect(section.getByRole('heading', { name: '第 4 轮 · 八阶段实践' })).toBeVisible()
    await section.getByRole('button', { name: /通过验证形成证据/ }).tap()
    await expect(section.locator('.framework-stage-list .is-linked')).toContainText('验证与复验')
    await expect(section.locator('.framework-evidence')).toHaveCSS('animation-name', 'none')
    await expect(page.locator('.if-home-resources')).toHaveCSS('color-scheme', 'dark')
    expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(390)
  } finally {
    await page.close()
  }
})

test('案例区与工作台展示两种实践，并能创建校园报名项目', async ({ page }) => {
  await page.goto('/')
  const cases = page.locator('#practice-case')
  await expect(cases.getByRole('heading', { name: '青禾社区物业管理' })).toBeVisible()
  await expect(cases.getByRole('heading', { name: '校园活动报名' })).toBeVisible()
  await expect(cases.getByText('34', { exact: true })).toBeVisible()
  await page.getByRole('button', { name: '进入工作台', exact: true }).click()
  const overview = page.locator('.workspace-overview')
  await expect(overview.getByRole('heading', { name: '一条需求怎样变成交付' })).toBeVisible()
  await expect(overview.getByRole('button', { name: '打开物业案例' })).toBeVisible()
  const response = page.waitForResponse(item =>
    item.url().endsWith('/api/projects') && item.request().method() === 'POST')
  await overview.getByRole('button', { name: '开始校园练习' }).click()
  const created = await response
  expect(created.ok()).toBe(true)
  expect((await created.json()).details.instance_id).toBe('campus-activity-001')
  await expect(page.locator('.breadcrumb')).toContainText('校园活动报名')
})

test('首页导航逐帧滚动到独立的案例区，并遵循减少动态效果', async ({ page }) => {
  await page.setViewportSize({ width: 1366, height: 768 })
  await page.goto('/')
  const nav = page.getByRole('navigation', { name: '首页导航' })
  const target = page.locator('#practice-case')
  const destination = await target.evaluate(node => {
    const top = window.scrollY
    const samples: number[] = []
    window.addEventListener('scroll', () => samples.push(window.scrollY))
    ;(window as Window & { homeScrollSamples?: number[] }).homeScrollSamples = samples
    return top + node.getBoundingClientRect().top
  })
  expect(destination).toBeGreaterThan(768)
  await nav.getByRole('link', { name: '实践案例' }).click()
  await expect(target.getByRole('heading', { name: '青禾社区物业管理' })).toBeInViewport()
  await expect.poll(() => page.evaluate(() => new Set(
    (window as Window & { homeScrollSamples?: number[] }).homeScrollSamples
  ).size)).toBeGreaterThan(2)
  await page.emulateMedia({ reducedMotion: 'reduce' })
  await expect(page.locator('html')).toHaveCSS('scroll-behavior', 'auto')
  await expect(page.locator('#project-outcomes li')).toHaveCount(3)
})

test('手机上可直接跳转指南章节、滚动正文并用键盘关闭', async ({ page }) => {
  await page.setViewportSize({ width: 375, height: 640 })
  await page.goto('/')
  await page.getByRole('button', { name: '学习与操作帮助' }).click()
  const guide = page.getByRole('dialog', { name: '软件工程学习与操作指南' })
  await expect(guide).toBeVisible()
  await guide.getByLabel('选择章节').selectOption('stages')
  await expect(guide.getByRole('heading', { name: '八阶段工程流程' })).toBeVisible()
  const next = guide.getByRole('button', { name: '下一节' })
  await next.scrollIntoViewIfNeeded()
  await expect(next).toBeInViewport()
  for (const chapter of ['practice', 'ai']) {
    await guide.getByLabel('选择章节').selectOption(chapter)
    const row = guide.locator('.guide-steps li').first()
    const body = row.locator('span')
    await expect(body).toBeVisible()
    const size = await row.evaluate(el => ({
      row: el.clientWidth,
      body: el.querySelector('span')!.getBoundingClientRect().width,
    }))
    expect(size.body).toBeGreaterThan(size.row / 2)
  }
  await page.keyboard.press('Escape')
  await expect(guide).toBeHidden()
  await expect(page.getByRole('button', { name: '学习与操作帮助' })).toBeFocused()
})

test('创建项目弹窗及输入区域使用深色表面', async ({ page }) => {
  await page.goto('/')
  await page.getByRole('button', { name: '创建自己的项目' }).click()
  const dialog = page.getByRole('dialog', { name: '创建 IntentFlow 项目' })
  await expect(dialog).toBeVisible()
  await expect(dialog).toHaveCSS('color-scheme', 'dark')
  await expect(dialog.locator('.el-input__wrapper').first()).toHaveCSS('background-color', 'rgb(16, 34, 56)')
  await expect(dialog.getByRole('button', { name: '配置 AI 接口' })).toBeVisible()
  await expect(dialog.locator('.el-radio-button:not(.is-active) .el-radio-button__inner').first())
    .toHaveCSS('background-color', 'rgb(16, 34, 56)')
  await expect(dialog.getByRole('heading', { name: '敏捷迭代计划' })).toBeVisible()
})

test('工作台指南可演练复验，侧栏能为已有项目配置 AI', async ({ page }) => {
  await page.goto('/')
  await page.getByRole('button', { name: '进入工作台', exact: true }).click()
  const sidebar = page.getByRole('complementary', { name: '项目侧栏' })
  const entry = sidebar.locator('.sidebar-help + .sidebar-ai')
  await expect(entry).toHaveAccessibleName('AI 接口')
  await sidebar.getByRole('button', { name: '学习与操作指南', exact: true }).click()
  const guide = page.getByRole('dialog', { name: '软件工程学习与操作指南' })
  await expect(guide.getByRole('heading', { name: '教学全过程' })).toBeVisible()
  await guide.getByRole('button', { name: /工程验证机制/ }).click()
  await guide.getByRole('button', { name: '代码已变更', exact: true }).click()
  await expect(guide.getByRole('status')).toContainText('待复验')
  await page.keyboard.press('Escape')

  await page.getByRole('button', { name: '创建自己的项目', exact: true }).click()
  const create = page.getByRole('dialog', { name: '创建 IntentFlow 项目' })
  await create.getByRole('textbox', { name: '项目名称' }).fill('AI 接口验收 ' + Date.now())
  await create.locator('textarea').first().fill('核对物业工单范围，并验证当前项目能单独启用 AI。')
  await create.getByRole('button', { name: '创建并进入第 1 轮' }).click()
  await expect(page.locator('.breadcrumb')).toContainText('项目理解')
  await entry.click()
  const ai = page.getByRole('dialog', { name: 'AI 接口', exact: true })
  await ai.getByLabel('接口密钥', { exact: true }).fill('mock-ui-test-key-only')
  const enable = ai.getByRole('switch', { name: /启用智能辅助/ })
  if (!(await enable.isChecked())) await enable.check()
  await ai.getByRole('button', { name: '测试连接' }).click()
  await expect(ai.getByRole('status')).toHaveText('连接成功')
  await ai.getByRole('button', { name: '保存项目设置' }).click()
  await expect(ai).toBeHidden()
  await expect(entry).toContainText('已启用')

  await page.reload()
  await expect(page.locator('.workspace-stage-ai')).toContainText('本阶段可用 AI 起草')
  await page.getByRole('button', { name: '改用手工填写' }).click()
  const review = page.locator('.review-dialog')
  await expect(review).toBeVisible()
  await review.getByRole('button', { name: '暂存并关闭' }).click()
  await expect(review).toBeHidden()
  await page.setViewportSize({ width: 390, height: 844 })
  await page.getByRole('button', { name: '操作帮助', exact: true }).click()
  await guide.getByRole('button', { name: /第 3 轮.*数据分析/ }).click()
  await expect(guide.locator('.guide-inspector')).toContainText('显式开启后开放')
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBe(true)
})

for (const [width, height] of [[1920, 1080], [1366, 768], [1280, 720], [960, 900], [720, 900], [375, 812]]) {
  test(`首页在 ${width}×${height} 下保持真实内容且无页面级溢出`, async ({ page }) => {
    await page.setViewportSize({ width, height })
    await page.goto('/')
    await expect(page.getByRole('heading', { name: title })).toBeVisible()
    const route = page.locator('#teaching-route')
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
  const framework = page.locator('#teaching-framework')
  await expect(framework.getByRole('heading', { name: '教学框架', exact: true })).toBeVisible()
  await expect(framework.locator('.framework-rounds > li')).toHaveCount(4)
  await expect(framework.locator('.framework-stage-list > li')).toHaveCount(8)
  await expect(page.locator('#project-philosophy').getByRole('heading', { name: '轮末怎么交接' })).toBeVisible()
  expect(await page.locator('.home-project-card').count()).toBeLessThanOrEqual(3)
  await expect(page.locator('.if-view-stage')).toHaveAttribute('data-view', 'home')
  await expect(page.getByRole('button', { name: '学习与操作帮助' })).toBeVisible()
  await expect(page.getByText('其他小型练习')).toBeVisible()
  await page.getByRole('button', { name: '进入工作台' }).click()
  await expect(page.getByRole('complementary', { name: '项目侧栏' })).toHaveCSS('width', '254px')
  await expect(page.getByRole('heading', { name: /从真实需求.*到可信交付/ })).toBeVisible()
  await expect(page.locator('.if-view-stage')).toHaveAttribute('data-view', 'workspace')
  await page.waitForTimeout(320)
  expect((await page.locator('.shell > main').boundingBox())?.x).toBeCloseTo(254, 0)
  await page.getByRole('button', { name: '返回首页' }).click()
  await expect(page.getByRole('heading', { name: title })).toBeVisible()
})

test('模型的悬停和键盘操作联动说明，点击选择与路线同步', async ({ page }) => {
  await page.goto('/')
  const details = page.locator('#home-model-description')
  const round = page.locator('button[data-model-id="round-1"]')
  const stage = page.locator('button[data-model-id="verification"]')
  await expect(details.getByRole('heading', { name: '项目理解' })).toBeVisible()
  await round.hover()
  await expect(details.getByRole('heading', { name: '原型交付' })).toBeVisible()
  await expect(details.getByText('可演示的首版和验收记录', { exact: true })).toBeVisible()
  await page.mouse.move(1, 1)
  await expect(details.getByRole('heading', { name: '项目理解' })).toBeVisible()
  await stage.focus()
  await expect(details.getByRole('heading', { name: '验证与复验' })).toBeVisible()
  await page.locator('#teaching-route').getByRole('button', { name: '原型交付' }).hover()
  await expect(details.getByRole('heading', { name: '原型交付' })).toBeVisible()
  await page.mouse.move(1, 1)
  await expect(details.getByRole('heading', { name: '验证与复验' })).toBeVisible()
  await page.keyboard.press('Enter')
  await expect(stage).toHaveAttribute('aria-pressed', 'true')
  await stage.click()
  await page.mouse.move(1, 1)
  await expect(stage).toHaveAttribute('aria-pressed', 'true')
  await expect(page.locator('#teaching-route').getByRole('button', { name: '验证与复验' })).toHaveAttribute('aria-pressed', 'true')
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
  await expect(page.locator('.teaching-learning .learning-question textarea').first())
    .toHaveCSS('background-color', 'rgb(16, 34, 56)')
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
