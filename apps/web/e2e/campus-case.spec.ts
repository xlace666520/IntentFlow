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

test('校园 Q 方案完成四轮八阶段、维护事件与历史回看', async ({page,request}) => {
  test.setTimeout(420000)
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
  await roadmap.getByRole('button', {name: /第 2 轮/}).click()

  const endpoint = `/api/projects/${project.id}/case`
  const events = page.getByRole('region', {name: '第四轮维护事件'})
  const business = events.locator('article').filter({has:page.getByRole('heading', {name: '递补记录区分触发来源'})})
  const anomaly = events.locator('article').filter({has:page.getByRole('heading', {name: '退选后重新排队沿用旧时间'})})
  for (const round of [2,3,4]) {
    await test.step(`完成并冻结校园第 ${round} 轮`, async () => {
      if (round === 3) {
        await campus.getByRole('button',{name:'选择本轮方案',exact:true}).click()
        const decision = page.getByRole('dialog',{name:'选择第三轮候补递补方案'})
        await decision.getByLabel(/^方案 Q /).check()
        await decision.getByLabel('选择理由',{exact:true}).fill('按登记顺序递补，避免在名额变动时跳过排在前面的同学。')
        await decision.getByRole('combobox').selectOption({index:1})
        await decision.getByLabel('引用起始行',{exact:true}).fill('1')
        await decision.getByLabel('引用结束行',{exact:true}).fill('1')
        await decision.getByRole('button',{name:'预览方案后果',exact:true}).click()
        await decision.getByLabel('已核对方案范围与后续维护任务',{exact:true}).check()
        await decision.getByRole('button',{name:'确认并应用方案',exact:true}).click()
        await expect(decision).toBeHidden()
        await expect(page.locator('.decision-summary')).toContainText('当前方案：Q')
      }
      if (round === 4) {
        await business.getByRole('button',{name:'触发维护事件'}).click()
        await business.getByRole('button',{name:'预览维护合同'}).click()
        const maintenance = page.getByRole('dialog',{name:'第四轮维护合同预览'})
        await maintenance.getByText('已核对合同和测试影响').click()
        await maintenance.getByRole('button',{name:'确认并发布维护合同'}).click()
        await expect(maintenance).toBeHidden()
        await anomaly.getByRole('button',{name:'触发维护事件'}).click()
      }
      await expect(page.locator('.breadcrumb')).toContainText('项目理解')
      await confirmReview(await openReview(page))
      await expect(page.locator('.breadcrumb')).toContainText('问题与证据')
      await confirmReview(await openReview(page))
      await expect(page.locator('.breadcrumb')).toContainText('需求与原型')
      const draft = await openReview(page)
      await draft.getByRole('button',{name:'保存草稿并去体验',exact:true}).click()
      const prototype = page.waitForResponse(item =>
        item.request().method()==='POST' && item.url().endsWith(endpoint+'/prototypes'))
      await campus.getByRole('button',{name:'按当前草稿开始角色体验',exact:true}).click()
      const started = await prototype
      expect(started.ok(),await started.text()).toBe(true)
      const steps = (await started.json()).content.steps
      expect(steps.length).toBeGreaterThan(0)
      for (const [index, step] of steps.entries()) {
        await expect(guide).toContainText(`第 ${round} 轮体验 ${index + 1} / ${steps.length}`)
        await guide.getByLabel('预测结果与理由').fill('按本轮当前角色、活动容量、待确认状态及名额变化判断操作边界。')
        const action = page.waitForResponse(item => item.request().method()==='POST' && /\/prototypes\/[^/]+\/actions$/.test(item.url()))
        await guide.getByRole('button',{name:'按预测执行本步',exact:true}).click()
        expect((await (await action).json()).accepted).toBe(step.accepted)
      }
      await expect(guide).toHaveCount(0)
      await campus.getByLabel('体验发现及需求修订或保留理由').fill('已对照角色体验及拒绝分支，记录调整范围和需按固定提交回归的状态。')
      await campus.getByRole('button',{name:'保存本版体验发现',exact:true}).click()
      await expect(page.getByText('发现已关联当前草稿，请返回表单审阅')).toBeVisible()
      await confirmReview(await openReview(page))
      await expect(page.locator('.breadcrumb')).toContainText('工程设计')
      await confirmReview(await openReview(page))

      await expect(page.locator('.breadcrumb')).toContainText('代码变更')
      await page.locator('.coach-progress').getByRole('button').first().click()
      await campus.getByRole('button',{name:'查看本轮参考修改',exact:true}).click()
      await campus.getByRole('button',{name:'应用并创建本地提交',exact:true}).click()
      await expect(campus).toContainText('已创建本地提交')
      await campus.getByRole('button',{name:'登记最终提交',exact:true}).click()
      await expect(campus).toContainText('已登记')
      await campus.getByRole('button',{name:'进入验证与复验',exact:true}).click()
      await page.locator('.coach-progress').getByRole('button',{name:'执行确定性验证'}).click()
      const proof = page.waitForResponse(item => item.request().method()==='POST' && item.url().endsWith('/verify'),{timeout:45000})
      await page.getByRole('dialog',{name:'确定性验证'}).getByRole('button',{name:'执行验证',exact:true}).click()
      const proofResult = await proof
      expect(proofResult.ok(),await proofResult.text()).toBe(true)
      expect((await proofResult.json()).data.status).toBe('PASS')
      await expect(page.locator('.breadcrumb')).toContainText('运行评估',{timeout:45000})
      const replay = page.waitForResponse(item => item.request().method()==='POST' && item.url().endsWith(endpoint+'/replay'))
      await campus.getByRole('button',{name:'执行并保存业务运行记录',exact:true}).click()
      const runtime = await replay
      expect(runtime.ok(),await runtime.text()).toBe(true)
      expect((await runtime.json()).data.metrics.persistence_ok).toBe(1)
      await confirmReview(await openReview(page))
      await expect(page.locator('.breadcrumb')).toContainText('过程复盘')
      if (round === 4) {
        for (const card of [business,anomaly]) {
          await card.getByRole('button',{name:'重放当前固定提交'}).click()
          await card.getByRole('button',{name:'确认事件处置'}).click()
          const resolve = page.getByRole('dialog',{name:'确认事件处置'})
          await resolve.getByRole('textbox').fill('按当前固定提交重放，分支规则、历史记录与运行恢复均得到验证。')
          await resolve.getByRole('button',{name:'确认解决'}).click()
          await expect(card).toContainText('已处置')
        }
      }
      await campus.getByLabel('成果、证据、限制和遗留问题').fill('已核对本轮固定提交、业务运行及保存恢复，真实使用效果尚待观察。')
      await campus.getByRole('button',{name:'确认总结并结束本轮',exact:true}).click()
      await expect(campus).toContainText('本轮已完成并冻结')
      const rounds = await (await request.get(endpoint+'/rounds')).json()
      expect(rounds.rounds[round-1].snapshot.code_commit).toMatch(/^[a-f0-9]{40}$/)
      if (round < 4) {
        await campus.getByRole('button',{name:`开启第 ${round+1} 轮并释放材料`,exact:true}).click()
        await expect(campus).toContainText(`第 ${round+1} 轮`)
      }
    })
  }
  await page.reload()
  await expect(campus).toContainText('四轮教学任务已完成')
  await roadmap.getByRole('button',{name:/第 3 轮/}).click()
  await expect(page.locator('.frozen-round-preview')).toContainText('第 3 轮已冻结成果')
  await page.setViewportSize({width: 390, height: 844})
  await expect.poll(() => page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true)
})
