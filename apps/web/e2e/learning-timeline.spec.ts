import { expect, test } from '@playwright/test'
import { enterPropertyFixture } from './support/property-fixture'

test('追溯按教学轮次筛选并打开原始工程材料', async ({page,request}) => {
  const created = await request.post('/api/projects', {data:{mode:'property',name:'时间线浏览器验证'}})
  expect(created.ok()).toBe(true)
  const project = await created.json()
  const base = `/api/projects/${project.id}/learning`
  const guide = await (await request.get(`${base}/guide/problem-evidence`)).json()
  const cited = guide.materials[0]
  const saved = await request.post(`${base}/v2/submissions/problem-evidence`, {data:{
    request_id:'timeline-source-browser', expected_basis:guide.submission_basis,
    answers:{attempt:'先核对首轮服务范围并明确证据限制。',reflection:'下一步核对后续轮次的材料。'},
    claims:[{claim_id:'claim',answer_field:'attempt',text:'首轮只覆盖已登记的报修基础流程。'}],
    citations:[{citation_id:'citation',claim_id:'claim',source_type:'material',source_id:cited.id,
      source_version:cited.version,line_from:1,line_to:1,relation:'SUPPORTS',reason:'首行界定了本轮原始工程材料的范围。'}]
  }})
  expect(saved.status(),await saved.text()).toBe(201)
  await enterPropertyFixture(page,project)
  await page.getByRole('button',{name:'查看全过程追溯'}).click()
  await page.getByRole('tab',{name:'跨轮来源时间线'}).click()
  const timeline = page.getByRole('region',{name:'跨轮来源时间线'})
  await timeline.getByLabel('教学轮次').selectOption('1')
  await timeline.getByLabel('记录类型').selectOption('MATERIAL')
  const material = timeline.getByRole('listitem').filter({hasText:'首轮任务书与范围'})
  await expect(material).toBeVisible()
  await expect(material).toContainText('教学第 1 轮')
  await material.getByRole('button',{name:'查看来源'}).click()
  const source = page.getByRole('dialog',{name:'首轮任务书与范围'})
  await expect(source).toBeVisible()
  await expect(source.locator('pre')).toContainText('1  ')
  await expect(source.locator('pre')).toContainText('首轮')
  await source.locator('.el-dialog__headerbtn').click()
  await expect(source).toBeHidden()
  await timeline.getByLabel('记录类型').selectOption('CLAIM_SUBMISSION')
  await timeline.getByRole('listitem').filter({hasText:'结构化提交'}).getByRole('button',{name:'查看来源'}).click()
  await expect(page.getByRole('dialog',{name:'来源记录'})).toContainText('先核对首轮服务范围并明确证据限制')
})
