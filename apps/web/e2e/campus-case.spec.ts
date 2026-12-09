import { expect, test, type Locator, type Page } from '@playwright/test'

async function openReview(page: Page) {
  await page.locator('.coach-progress').getByRole('button').first().click()
  const dialog = page.getByRole('dialog').filter({hasText: '确认质量'})
  await expect(dialog).toBeVisible()
  await dialog.getByRole('button', {name: '补充空白字段', exact: true}).click()
  return dialog
}

async function confirmReview(dialog: Locator) {
  for (const item of await dialog.locator('.review-check-panel .el-checkbox').all()) {
    if (!await item.getByRole('checkbox').isChecked()) await item.click()
  }
  const response = dialog.page().waitForResponse(item => item.request().method() === 'POST' && item.url().endsWith('/review'))
  await dialog.getByRole('button', {name: '确认并进入下一步', exact: true}).click()
  const reviewed = await response
  expect(reviewed.ok(), await reviewed.text()).toBe(true)
  await expect(dialog).toBeHidden()
}

test('新建校园案例，完成首轮八阶段并解锁第二轮', async ({page}) => {
  await page.goto('/')
  await page.getByRole('button', {name: '创建自己的项目', exact: true}).click()
  const create = page.getByRole('dialog', {name: '创建 IntentFlow 项目'})
  await create.getByText('校园活动报名', {exact: true}).click()
  await create.getByRole('textbox', {name: '项目名称', exact: true}).fill('校园四轮浏览器验收')
  const creation = page.waitForResponse(response => response.request().method() === 'POST' && response.url().endsWith('/api/projects'))
  await create.getByRole('button', {name: '创建并进入第 1 轮', exact: true}).click()
  const created = await creation
  expect(created.status()).toBe(201)
  const project = await created.json()
  expect(project.details).toMatchObject({case_id: 'campus-enrollment', teaching_round: 1})
  expect(project.details.case_version).toBeTruthy()

  const campus = page.getByRole('region', {name: '校园活动分轮实践'})
  await expect(campus.getByRole('heading', {name: '建立活动报名与取消核心闭环'})).toBeVisible()
  await expect(page.getByRole('region', {name: '本轮学习引导与评分'})).toContainText('报名')
  const roadmap = page.getByRole('region', {name: '敏捷迭代计划'})
  await roadmap.getByRole('button', {name: /第 2 轮/}).click()
  await expect(page.locator('#iteration-preview')).toContainText('该轮材料尚未开放')
  await roadmap.getByRole('button', {name: /第 1 轮/}).click()
  await expect(campus.locator('.material-grid button').first()).toBeVisible()
  await campus.locator('.material-grid button').first().click()
  await expect(page.locator('.el-drawer:visible')).toContainText('第 1 轮')
  await page.locator('.el-drawer:visible .el-drawer__close-btn').click()

  const journey = page.getByRole('navigation', {name: '当前迭代的项目流程'})
  await expect(journey.getByRole('button')).toHaveCount(8)
  await confirmReview(await openReview(page))
  await expect(page.locator('.breadcrumb')).toContainText('问题与证据')
  await campus.getByRole('button', {name: '执行起始提交测试', exact: true}).click()
  await expect(campus).toContainText('存在失败或执行异常')
  await confirmReview(await openReview(page))

  let review = await openReview(page)
  await review.getByRole('button', {name: '保存草稿并去体验', exact: true}).click()
  await expect(review).toBeHidden()
  await campus.getByRole('button', {name: '按当前草稿开始角色体验', exact: true}).click()
  const guide = campus.locator('.prototype-tutor')
  const expectations = ['操作成功', '操作成功', '操作拒绝', '操作成功']
  for (const [index, result] of expectations.entries()) {
    await expect(guide).toContainText(`第 1 轮体验 ${index + 1} / ${expectations.length}`)
    await guide.getByLabel('预测结果与理由').fill('通过当前身份和活动余量判断是否允许。')
    await guide.getByRole('button', {name: '按预测执行本步', exact: true}).click()
    await expect(campus.getByRole('status').filter({hasText: result})).toBeVisible()
  }
  await expect(guide).toHaveCount(0)
  await campus.getByLabel('体验发现及需求修订或保留理由').fill('角色体验观察到满额拒绝和本人取消释放名额，需按固定提交验收。')
  await campus.getByRole('button', {name: '保存本版体验发现', exact: true}).click()
  await expect(page.getByText('发现已关联当前草稿，请返回表单审阅')).toBeVisible()
  await confirmReview(await openReview(page))

  await expect(page.locator('.breadcrumb')).toContainText('工程设计')
  await expect(campus).toContainText('round1_enrollment.py')
  await confirmReview(await openReview(page))
  await expect(page.locator('.breadcrumb')).toContainText('代码变更')
  await page.locator('.coach-progress').getByRole('button').first().click()
  await campus.getByRole('button', {name: '查看本轮参考修改', exact: true}).click()
  await expect(campus.locator('.code-preview pre')).toContainText('round1_enrollment.py')
  await campus.getByRole('button', {name: '应用并创建本地提交', exact: true}).click()
  await expect(campus).toContainText('已创建本地提交')
  await campus.getByRole('button', {name: '登记最终提交', exact: true}).click()
  await expect(campus).toContainText('已登记')
  await campus.getByRole('button', {name: '进入验证与复验', exact: true}).click()
  await page.locator('.coach-progress').getByRole('button', {name: '执行确定性验证'}).click()
  const verification = page.waitForResponse(item => item.request().method() === 'POST' && item.url().endsWith('/verify'), {timeout: 45000})
  await page.getByRole('dialog', {name: '确定性验证'}).getByRole('button', {name: '执行验证', exact: true}).click()
  const verified = await verification
  expect(verified.ok(), await verified.text()).toBe(true)
  expect((await verified.json()).data.status).toBe('PASS')
  await expect(page.locator('.breadcrumb')).toContainText('运行评估', {timeout: 45000})
  await campus.getByRole('button', {name: '执行并保存业务运行记录', exact: true}).click()
  await expect(campus.getByRole('row', {name: /周同学.*本人报名.*已正式报名/})).toBeVisible()
  await expect(campus.getByText('查看实际操作轨迹及限制', {exact: true})).toBeVisible()
  await confirmReview(await openReview(page))

  await expect(page.locator('.breadcrumb')).toContainText('过程复盘')
  await campus.getByLabel('成果、证据、限制和遗留问题').fill('首轮已验证报名名额上限和本人取消，保留代码提交和业务运行记录。实际校园流量尚待观察。')
  await campus.getByRole('button', {name: '确认总结并结束本轮', exact: true}).click()
  await expect(campus).toContainText('本轮已完成并冻结')
  await campus.getByRole('button', {name: '开启第 2 轮并释放材料', exact: true}).click()
  await expect(campus.getByRole('heading', {name: /本人报名状态/})).toBeVisible()
  await roadmap.getByRole('button', {name: /第 1 轮/}).click()
  await expect(page.locator('.frozen-round-preview')).toContainText('第 1 轮已冻结成果')
  await page.setViewportSize({width: 390, height: 844})
  await expect.poll(() => page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true)
})
