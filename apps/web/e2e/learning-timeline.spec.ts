import { expect, test } from '@playwright/test'
import { enterPropertyFixture } from './support/property-fixture'

test('追溯按教学轮次筛选并打开原始工程材料', async ({page,request}) => {
  const created = await request.post('/api/projects', {data:{mode:'property',name:'时间线浏览器验证'}})
  expect(created.ok()).toBe(true)
  const project = await created.json()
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
})
