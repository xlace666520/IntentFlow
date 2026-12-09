import {expect, test} from '@playwright/test'
import {enterPropertyFixture} from './support/property-fixture'

test('结构化引用校验、模型失败重试及修订对照',async({page,request})=>{
  const name = '证据反馈修订验证'
  const project = await request.post('/api/projects',{data:{name,mode:'blank',ai_enabled:true,
    ai_model:'browser-feedback-retry',api_key:'local-browser-fixture'}})
  expect(project.ok()).toBe(true)
  const pid = (await project.json()).id
  const base = `/api/projects/${pid}`
  expect((await request.post(base+'/evidence',{data:{title:'现场记录',type:'Interview',
    content:'预约访谈\n学生能够核对本人的预约记录\n没有观察其他用户操作'}})).ok()).toBe(true)
  await enterPropertyFixture(page,{name})
  const coach = page.getByRole('region',{name:'学生学习导航'})
  await coach.getByLabel('我的判断',{exact:true}).fill('学生能够查看本人的预约记录。')
  await coach.getByLabel('我的反思与下一步',{exact:true}).fill('需要进一步核对权限。')
  await coach.getByText('结构化判断与证据关联（V2）',{exact:true}).click()
  const editor = coach.locator('.structured-evidence')
  await editor.getByRole('button',{name:'添加判断',exact:true}).click()
  await editor.getByLabel('判断 1',{exact:true}).fill('系统在所有情况下都遵守权限。')
  await editor.getByRole('button',{name:'添加关联引用',exact:true}).click()
  await editor.getByLabel('证据来源').selectOption({label:'现场记录'})
  await editor.getByLabel('起始行').fill('2')
  await editor.getByLabel('结束行').fill('50')
  await editor.getByLabel('引用理由').fill('现场访谈中的观察涉及本人的预约记录。')
  await editor.getByRole('button',{name:'提交结构化作答',exact:true}).click()
  await expect(editor.getByRole('alert')).toContainText('核对引用行号')
  await editor.getByLabel('结束行').fill('2')
  await editor.getByRole('button',{name:'提交结构化作答',exact:true}).click()
  const advice = editor.getByRole('region',{name:'模型补充建议'})
  await expect(advice).toContainText('模型建议暂不可用')
  await expect(editor.getByRole('region',{name:'证据反馈'})).toContainText('需要人工检视')
  await advice.getByRole('button',{name:'重新请求模型建议'}).click()
  await expect(advice).toContainText('实际观察到的结果')
  await editor.getByRole('button',{name:'以此提交建立修订草稿'}).click()
  await editor.getByLabel('判断 1',{exact:true}).fill('在这份观察中，学生可以核对本人的预约记录。')
  await editor.getByLabel('结束行').fill('3')
  await editor.getByLabel('引用理由').fill('原文记录了本人查询，并说明没有观察其他用户操作。')
  await editor.getByRole('button',{name:'提交结构化作答',exact:true}).click()
  const compare = editor.getByRole('region',{name:'两次结构化提交对照'})
  await compare.getByRole('button',{name:'对照两次提交'}).click()
  await expect(compare).toContainText('口径一致')
  await expect(compare).toContainText('判断改动 · 1 项')
  const records = await (await request.get(base+'/learning/v2/submissions/project-context')).json()
  expect(records.items).toHaveLength(2)
  expect(records.items[0].content.parent_submission_id).toBe(records.items[1].id)
  await page.setViewportSize({width:390,height:844})
  await expect.poll(()=>page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth)).toBe(true)
})
