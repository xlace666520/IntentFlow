import {expect,test} from '@playwright/test'
import {enterPropertyFixture} from './support/property-fixture'

test('历史材料和冻结 Evidence 使用同一阅读组件并保留元信息',async({page,request})=>{
 const project=await (await request.post('/api/projects',{data:{mode:'property',name:`历史材料 ${Date.now()}`}})).json()
 const artifacts=await (await request.get(`/api/projects/${project.id}/artifacts`)).json()
 const material=artifacts.find((item:any)=>item.kind==='Evidence')
 await page.route('**/api/projects',async route=>{
  const items=await (await route.fetch()).json()
  const item=items.find((p:any)=>p.id===project.id)
  item.details={...item.details,teaching_round:2,agile:{...item.details.agile,current_iteration:2}}
  await route.fulfill({json:items})
 })
 await page.route(`**/api/projects/${project.id}/property/rounds/1/materials`,route=>route.fulfill({json:[material]}))
 await page.route(`**/api/projects/${project.id}/teaching/rounds/1`,route=>route.fulfill({json:{round:{summary:'冻结摘要',snapshot:{code_commit:'fixed-commit'}},artifacts:[material]}}))
 await enterPropertyFixture(page,project)
 await page.locator('.iteration-roadmap ol button').first().click()
 const history=page.locator('.iteration-materials')
 await history.locator('summary').click()
 await expect(history.locator('.material-metadata')).toBeVisible()
 await expect(history.locator('.material-document')).toBeVisible()
 const frozen=page.locator('.frozen-round-preview')
 await frozen.locator('summary').click()
 await expect(frozen.locator('.material-document')).toBeVisible()
 expect(await (await request.get(`/api/projects/${project.id}/artifacts`)).json()).toEqual(artifacts)
})

test('资料阅读保留原文版本、引文行号和持久化记录，窄屏只在内容内滚动',async({page,request})=>{
 const created=await request.post('/api/projects',{data:{mode:'property',name:'材料阅读回归'}})
 expect(created.ok()).toBe(true)
 const project=await created.json()
 const url=`/api/projects/${project.id}/artifacts`
 const before=await (await request.get(url)).json()
 const material=before.find((item:any)=>item.kind==='Evidence'&&item.data.teaching_round===1)
 expect(material).toBeTruthy()
 const original=JSON.stringify(material)
 const sourceUrl=`/api/projects/${project.id}/learning/materials/${material.id}?norm_policy=lf-v1`
 const sourceBefore=await (await request.get(sourceUrl)).json()
 await enterPropertyFixture(page,project)
 await page.setViewportSize({width:390,height:844})
 await page.locator('.material-grid button').filter({hasText:material.title}).click()
 const drawer=page.locator('.material-reader-drawer:visible')
 await expect(drawer.locator('.el-drawer__title')).toHaveText(material.title)
 await expect(drawer.locator('.material-document')).toBeVisible()
 await expect(drawer.locator('h1').filter({hasText:material.title})).toHaveCount(0)
 await expect(drawer.locator('.material-metadata dt')).toHaveText(['所属轮次','来源','材料版本'])
 expect(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth)).toBe(true)
 const after=await (await request.get(url)).json()
 expect(JSON.stringify(after.find((item:any)=>item.id===material.id))).toBe(original)
 expect(await (await request.get(sourceUrl)).json()).toEqual(sourceBefore)
 await page.keyboard.press('Escape')
 await expect(drawer).toBeHidden()
})
