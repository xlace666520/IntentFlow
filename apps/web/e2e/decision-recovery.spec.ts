import {test,expect} from '@playwright/test'
import {enterPropertyFixture as enter} from './support/property-fixture'

async function choose(dialog:any,reason:string){
 await dialog.getByLabel('方案B 增加改约记录',{exact:true}).check()
 await dialog.getByLabel('选择理由',{exact:true}).fill(reason)
 await dialog.getByLabel('方案依据材料',{exact:true}).selectOption({index:1})
 await dialog.getByLabel('引用起始行',{exact:true}).fill('5')
 await dialog.getByLabel('引用结束行',{exact:true}).fill('5')
 await dialog.getByRole('button',{name:'预览方案后果',exact:true}).click()
}

test('应用已成功但详情刷新失败时关闭编辑，重试只刷新不重复应用',async({page,request})=>{
 test.skip(!process.env.INTENTFLOW_DECISION_UI_FIXTURE,'requires disposable fixture server')
 const p=await (await request.post('/__test/third-round')).json(),base=`/api/projects/${p.id}/property`
 await enter(page,p)
 const dialog=page.getByRole('dialog',{name:'选择第三轮联系安排方案',exact:true})
 await choose(dialog,'选择改约留痕，检查刷新失败时仍保留已经生效的正式方案。')
 await dialog.getByLabel('已核对方案范围、投入及后续维护任务',{exact:true}).check()
 let failed=false,applied=0
 page.on('request',r=>{if(r.method()==='POST'&&r.url().endsWith('/apply'))applied++})
 await page.route(`**${base}/decisions/validity`,async route=>{
  if(!failed){failed=true;await route.fulfill({status:503,contentType:'application/json',body:JSON.stringify({detail:'disposable refresh outage'})})}
  else await route.continue()
 })
 await dialog.getByRole('button',{name:'确认并应用方案',exact:true}).click()
 await expect(dialog).not.toBeVisible()
 const before=await (await request.get(base)).json()
 await page.getByRole('button',{name:'刷新方案信息',exact:true}).click()
 await expect(page.getByRole('button',{name:'刷新方案信息',exact:true})).toHaveCount(0)
 const after=await (await request.get(base)).json()
 expect(after.decision_selection).toEqual(before.decision_selection)
 expect(applied).toBe(1)
})

test('仅修改理由时保留全部已保存材料依据',async({page,request})=>{
 test.skip(!process.env.INTENTFLOW_DECISION_UI_FIXTURE,'requires disposable fixture server')
 const p=await (await request.post('/__test/third-round')).json(),base=`/api/projects/${p.id}/property`
 const options=await (await request.get(base+'/decisions/options')).json()
 const refs=options.materials.slice(0,2).map((m:any)=>({id:m.id,version:m.version,line_from:5,line_to:5}))
 const v=await (await request.post(base+'/decisions/preview',{data:{option_id:'B',reason:'依据任务书和数据字典选择保留改约记录，需要两份材料共同限定范围。',evidence_refs:refs,expected_basis:options.basis}})).json()
 expect((await request.post(base+`/decisions/${v.preview_id}/apply`,{data:{confirmed:true,expected_basis:v.basis,request_id:'multi-reference'}})).status()).toBe(201)
 await enter(page,p)
 await page.getByRole('button',{name:'查看方案',exact:true}).click()
 await page.getByRole('button',{name:'调整方案',exact:true}).click()
 const dialog=page.getByRole('dialog',{name:'选择第三轮联系安排方案',exact:true})
 await dialog.getByLabel('选择理由',{exact:true}).fill('补充判断：两份材料分别说明范围与字段，保留两份引用并修改解释。')
 await dialog.getByRole('button',{name:'预览方案后果',exact:true}).click()
 await dialog.getByLabel('已核对方案范围、投入及后续维护任务',{exact:true}).check()
 await dialog.getByRole('button',{name:'确认并应用方案',exact:true}).click()
 await expect(dialog).not.toBeVisible()
 const saved=await (await request.get(base)).json()
 expect(saved.decision_record.evidence_refs.map((r:any)=>r.id)).toEqual(refs.map((r:any)=>r.id))
})

test('未选方案且已有学生修改时仍可到达副本恢复入口',async({page,request})=>{
 test.skip(!process.env.INTENTFLOW_DECISION_UI_FIXTURE,'requires disposable fixture server')
 const p=await (await request.post('/__test/third-round')).json()
 expect((await request.post(`/__test/student-edit/${p.id}`)).status()).toBe(200)
 await enter(page,p)
 const dialog=page.getByRole('dialog',{name:'选择第三轮联系安排方案',exact:true})
 const reason='学生已有修改时保留原项目，需要通过第二轮快照副本比较改约方案。'
 await choose(dialog,reason)
 await expect(dialog).toContainText('未提交修改')
 await expect(dialog.getByLabel('选择理由',{exact:true})).toHaveValue(reason)
 await dialog.getByRole('button',{name:'查看恢复选项',exact:true}).click()
 const detail=page.getByRole('dialog',{name:'当前方案详情',exact:true})
 await expect(detail).toBeVisible()
 await expect(detail.getByRole('button',{name:'从第二轮快照创建方案副本',exact:true})).toBeEnabled()
 await expect(detail).toContainText('保留当前项目')
})
