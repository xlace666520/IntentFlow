import {expect,test,type Locator} from '@playwright/test'
import fs from 'node:fs'
import path from 'node:path'
import {createRequire} from 'node:module'
const require=createRequire(import.meta.url)
const {PNG}=require(path.join(path.dirname(require.resolve('playwright-core/package.json')),'lib/utilsBundle.js'))

const reference=process.env.INTENTFLOW_REFERENCE_URL||'http://127.0.0.1:18940'
const candidate=process.env.INTENTFLOW_CANDIDATE_URL||'http://127.0.0.1:18941'
const viewports=[{width:1440,height:1000},{width:1280,height:800},{width:768,height:1024},{width:390,height:844}]

for(const viewport of viewports)test(`V3.4 公共区域 ${viewport.width}x${viewport.height}`,async({browser,request},info)=>{
 expect((await (await request.get(reference+'/api/health')).json()).version).toBe('3.4.0')
 expect((await (await request.get(candidate+'/api/health')).json()).version).toBe('4.0.0')
 const contexts=await Promise.all([reference,candidate].map(()=>browser.newContext({viewport,locale:'zh-CN',timezoneId:'Asia/Shanghai',deviceScaleFactor:1,reducedMotion:'reduce'})))
 const pages=await Promise.all(contexts.map(ctx=>ctx.newPage()))
 // Identical deterministic common fixtures; real persistence is separately tested.
 const projects=[0,1].map(n=>({id:`parity-project-${n}`,name:'共有同名项目',description:'相同项目说明',source_type:'blank',repository:'',created_at:'2026-12-01T10:00:00',details:{agile:{current_iteration:1,iterations:[]},ai:{enabled:false}}}))
 const settings={enabled:false,provider:'bigmodel',model:'glm-4-flash-250414',has_key:false}
 let holdCatalog=false,holdSave=false
 const catalogGates:Array<()=>void>=[],testGates:Array<()=>void>=[],saveGates:Array<()=>void>=[]
 for(const page of pages){
  await page.route('**/api/projects',route=>route.fulfill({json:projects}))
  await page.route('**/api/ai/providers',async route=>{
   if(holdCatalog)await new Promise<void>(resolve=>catalogGates.push(resolve))
   await route.fulfill({json:[{id:'bigmodel',name:'智谱 BigModel',models:['glm-4-flash-250414'],default_model:'glm-4-flash-250414'},{id:'siliconflow',name:'SiliconFlow',models:['THUDM/GLM-4-9B-0414'],default_model:'THUDM/GLM-4-9B-0414'}]})
  })
  await page.route('**/api/ai/test',async route=>{
   await new Promise<void>(resolve=>testGates.push(resolve))
   await route.fulfill({status:400,json:{detail:'对照构造：连接失败，请检查接口配置。'}})
  })
 }
 await Promise.all(pages.map((page,i)=>page.goto(i?candidate:reference)))
 await Promise.all(pages.map(page=>page.getByRole('button',{name:'进入工作台',exact:true}).click()))
 const results:any[]=[]
 async function compare(name:string,selectors:string,sourceDefect=false){
  const locators=pages.map(page=>page.locator(selectors).filter({visible:true}).first())
  await Promise.all(locators.map(item=>expect(item).toBeVisible()))
  await Promise.all(pages.map(page=>page.evaluate(()=>document.fonts.ready)))
  await Promise.all(pages.map(page=>expect(page.locator('.if-view-enter-active,.if-view-leave-active')).toHaveCount(0)))
  const expected=info.snapshotPath(`${name}.png`)
  fs.mkdirSync(path.dirname(expected),{recursive:true})
  const referenceBytes=await locators[0].screenshot({animations:'disabled'})
  fs.writeFileSync(expected,referenceBytes)
  fs.writeFileSync(info.outputPath(`${name}-reference.png`),referenceBytes)
  const candidateBytes=await locators[1].screenshot({path:info.outputPath(`${name}-candidate.png`),animations:'disabled'})
  const a=PNG.sync.read(referenceBytes),b=PNG.sync.read(candidateBytes)
  const diff=new PNG({width:Math.max(a.width,b.width),height:Math.max(a.height,b.height)})
  for(let y=0;y<diff.height;y++)for(let x=0;x<diff.width;x++){
   const i=(y*diff.width+x)*4,j=(y*a.width+x)*4,k=(y*b.width+x)*4
   const changed=x>=a.width||x>=b.width||y>=a.height||y>=b.height||[0,1,2,3].some(n=>a.data[j+n]!==b.data[k+n])
   diff.data.set(changed?[255,0,0,255]:[255,255,255,255],i)
  }
  fs.writeFileSync(info.outputPath(`${name}-diff.png`),PNG.sync.write(diff))
  const geometry=await Promise.all(locators.map(async item=>({rect:await item.boundingBox(),style:await item.evaluate(el=>{const s=getComputedStyle(el);return {font:s.font,color:s.color,background:s.backgroundColor,border:s.border,borderRadius:s.borderRadius,overflow:s.overflow,display:s.display}})})))
  results.push({name,viewport,geometry,source:'babc70cc13f3266c20b2df09a406609c85f57e35',visual:sourceDefect?'source-defect-not-ported':'compared'})
  if(name==='R08-stage-ai')results.push({name:'stage-children',data:await Promise.all(locators.map(item=>item.locator('b,p,.el-button').evaluateAll(els=>els.map(el=>{const s=getComputedStyle(el),r=el.getBoundingClientRect();return {text:el.textContent,font:s.font,shadow:s.textShadow,color:s.color,x:r.x,y:r.y,transform:s.transform}}))))})
  fs.writeFileSync(info.outputPath('measurements.json'),JSON.stringify(results,null,2))
  if(sourceDefect){
   expect(geometry[0].style.background).toBe('rgb(255, 255, 255)')
   expect(geometry[1].style.background).toBe('rgb(13, 27, 45)')
   await expect(locators[1]).toContainText('本阶段已完成成果')
   return
  }
  for(const key of ['x','y','width','height'] as const)expect.soft(Math.abs((geometry[1].rect?.[key]||0)-(geometry[0].rect?.[key]||0)),`${name} ${key}`).toBeLessThanOrEqual(1)
  expect.soft(geometry[1].style,`${name} computed style`).toEqual(geometry[0].style)
  await expect.soft(locators[1]).toHaveScreenshot(`${name}.png`)
 }
 await compare('R01-welcome','.workspace-hero')
 await compare('R01-recent','.workspace-overview-bottom')
 await compare('R03-brand','.brand')
 if(viewport.width>=768){
  await Promise.all(pages.map(page=>page.getByRole('button',{name:'收起项目侧栏',exact:true}).click()))
  await compare('R03-collapsed','.collapsed-sidebar-actions')
  await Promise.all(pages.map(page=>page.getByRole('button',{name:'展开侧栏并选择项目',exact:true}).click()))
 }else for(const page of pages)await expect(page.getByRole('button',{name:'收起项目侧栏',exact:true})).toHaveCount(0)
 await Promise.all(pages.map(page=>page.getByRole('combobox',{name:'当前项目',exact:true}).click()))
 await compare('R02-options','.workspace-project-options')
 await Promise.all(pages.map(page=>page.getByRole('combobox',{name:'当前项目',exact:true}).fill('不存在')))
 await compare('R02-empty','.workspace-project-options')
 await Promise.all(pages.map(page=>page.keyboard.press('Escape')))
 await Promise.all(pages.map(page=>page.keyboard.press('Escape')))
 await Promise.all(pages.map(page=>expect(page.locator('.workspace-project-options:visible')).toHaveCount(0)))
 holdCatalog=true
 await Promise.all(pages.map(page=>page.getByRole('button',{name:'AI 接口',exact:true}).click()))
 await expect.poll(()=>catalogGates.length).toBe(2)
 await compare('R04-reading-settings','.ai-settings-dialog')
 holdCatalog=false
 catalogGates.splice(0).forEach(resolve=>resolve())
 await Promise.all(pages.map(page=>expect(page.getByLabel('模型 ID',{exact:true})).toBeEnabled()))
 await compare('R04-ai-new','.ai-settings-dialog')
 await Promise.all(pages.map(page=>page.getByLabel('接口密钥',{exact:true}).fill('fixture-key-123')))
 await compare('R05-ai-key','.ai-settings-dialog')
 await Promise.all(pages.map(page=>page.getByRole('dialog',{name:'AI 接口',exact:true}).getByRole('button',{name:'测试连接',exact:true}).click()))
 await expect.poll(()=>testGates.length).toBe(2)
 await compare('R05-test-pending','.ai-settings-dialog')
 testGates.splice(0).forEach(resolve=>resolve())
 await Promise.all(pages.map(page=>expect(page.locator('.ai-settings-error')).toBeVisible()))
 await compare('R05-ai-error','.ai-settings-dialog')
 await Promise.all(pages.map(page=>page.locator('.ai-settings-dialog .el-select__wrapper').click()))
 await Promise.all(pages.map(page=>page.getByRole('option',{name:'SiliconFlow',exact:true}).click()))
 await compare('R05-provider-switch','.ai-settings-dialog')
 for(const page of pages)await expect(page.getByLabel('接口密钥',{exact:true})).toHaveValue('')
 await Promise.all(pages.map(page=>page.locator('.ai-settings-dialog .el-dialog__headerbtn').click()))
 await Promise.all(pages.map(page=>page.getByRole('button',{name:'操作帮助',exact:true}).click()))
 await compare('R09-guide','.learning-guide-drawer')
 await Promise.all(pages.map(page=>page.getByRole('button',{name:'关闭学习指南',exact:true}).click()))
 // Source fixtures for both sides: real property project APIs, fixed only timestamps/IDs for pixels.
 const created=await request.post(reference+'/api/projects',{data:{name:'共有物业阅读',mode:'property'}})
 expect(created.ok()).toBe(true)
 const project=await created.json()
 for(const page of pages){
  await page.unroute('**/api/projects')
  await page.route('**/api/**',async route=>{
   const url=new URL(route.request().url());
   if(url.pathname==='/api/projects')return route.fulfill({json:[project]})
   if(url.pathname.endsWith('/ai')){
    if(route.request().method()==='PUT'&&holdSave)await new Promise<void>(resolve=>saveGates.push(resolve))
    return route.fulfill({json:settings})
   }
   if(url.pathname.endsWith('/ai/test'))return route.fulfill({json:{status:'ok'}})
   const response=await request.fetch(reference+url.pathname+url.search,{method:route.request().method(),data:route.request().postData()||undefined,headers:{'content-type':'application/json'}})
   if(url.pathname.endsWith('/artifacts')){
    const items=await response.json();const materials=items.filter((item:any)=>item.kind==='Evidence')
    if(materials[0])materials[0].data={...materials[0].data,content:`# ${materials[0].title}\n\n## 对照表格\n|角色|字段|长值|\n|---|:---:|---:|\n|居民|\`a|b\`|${'长字段'.repeat(30)}|\n\n\`\`\`json\n{"long":"${'code'.repeat(60)}"}\n\`\`\`\n<script>纯文本</script>`}
    if(materials[1])materials[1].data={...materials[1].data,origin:'fixture.json',content:JSON.stringify({角色:'居民',long:'JSON'.repeat(60)},null,2)}
    return route.fulfill({json:items})
   }
   await route.fulfill({response})
  })
  await page.reload()
  await page.getByRole('button',{name:'进入项目 共有物业阅读',exact:true}).click()
 }
 await compare('R08-stage-ai','.workspace-stage-ai')
 const originalAI=project.details.ai
 project.details.ai={...originalAI,enabled:true}
 await Promise.all(pages.map(page=>page.reload()))
 await compare('R08-stage-ai-enabled','.workspace-stage-ai')
 project.details.ai=originalAI
 await Promise.all(pages.map(page=>page.reload()))
 await Promise.all(pages.map(page=>page.getByRole('button',{name:'AI 接口',exact:true}).click()))
 await compare('R04-existing-no-key','.ai-settings-dialog')
 holdSave=true
 await Promise.all(pages.map(page=>page.getByRole('button',{name:'保存项目设置',exact:true}).click()))
 await expect.poll(()=>saveGates.length).toBe(2)
 await compare('R04-saving-settings','.ai-settings-dialog')
 holdSave=false
 saveGates.splice(0).forEach(resolve=>resolve())
 await Promise.all(pages.map(page=>expect(page.locator('.ai-settings-dialog:visible')).toHaveCount(0)))
 settings.has_key=true
 settings.enabled=true
 await Promise.all(pages.map(page=>page.getByRole('button',{name:'AI 接口',exact:true}).click()))
 await compare('R04-existing-saved-key','.ai-settings-dialog')
 await Promise.all(pages.map(page=>page.getByRole('dialog',{name:'AI 接口',exact:true}).getByRole('button',{name:'测试连接',exact:true}).click()))
 await Promise.all(pages.map(page=>expect(page.getByRole('status').filter({hasText:'连接成功'})).toBeVisible()))
 await compare('R05-test-success','.ai-settings-dialog')
 await Promise.all(pages.map(page=>page.getByRole('switch',{name:'启用智能辅助'}).uncheck()))
 await compare('R04-paused','.ai-settings-dialog')
 await Promise.all(pages.map(page=>page.locator('.ai-settings-dialog .el-dialog__headerbtn').click()))
 await Promise.all(pages.map(page=>page.locator('.material-grid button').first().click()))
 await compare('R06-material','.material-reader-drawer')
 for(const page of pages){
  await expect(page.locator('.material-reader-drawer table')).toHaveCount(1)
  const region=page.locator('.material-reader-drawer .markdown-table')
  await region.focus();await expect(region).toBeFocused()
 }
 await Promise.all(pages.map(page=>page.keyboard.press('Escape')))
 await Promise.all(pages.map(page=>page.locator('.material-grid button').nth(1).click()))
 await compare('R06-json','.material-reader-drawer')
 await Promise.all(pages.map(page=>page.keyboard.press('Escape')))
 await Promise.all(pages.map(page=>page.getByRole('button',{name:'开始项目理解',exact:true}).click()))
 await compare('R07-review-heading','.review-source-panel h3')
 await compare('R07-review-open-material','.review-source-panel .source-item[open]')
 await compare('R07-review-closed-material','.review-source-panel .source-item:not([open])')
 await Promise.all(pages.map(page=>page.keyboard.press('Escape')))
 for(const page of pages)await expect(page.locator('.workspace-stage-ai')).toHaveCount(0)
 await compare('R08-draft-primary','.coach-progress > .el-button')
 const originalMaterials=await (await request.get(reference+`/api/projects/${project.id}/artifacts`)).json()
 const evidence=originalMaterials.find((item:any)=>item.kind==='Evidence')
 const workflow=await (await request.get(reference+`/api/projects/${project.id}/workflow`)).json()
 workflow.steps[0].status='completed'
 const formal={...evidence,id:'parity-formal-context',kind:'Context',title:'确认后的项目上下文',workflow_step:'project-context',current_iteration:true,current_result:true,data:{stakeholders:['居民','客服'],system_boundary:'报修闭环',unknown_questions:['联系安排尚待验证']}}
 for(const page of pages){
  await page.route(`**/api/projects/${project.id}/runs`,route=>route.fulfill({json:[]}))
  await page.route(`**/api/projects/${project.id}/workflow`,route=>route.fulfill({json:workflow}))
  await page.route(`**/api/projects/${project.id}/artifacts`,route=>route.fulfill({json:[...originalMaterials,formal]}))
  await page.reload()
  await page.getByRole('button',{name:'查看已完成成果',exact:true}).click()
 }
 // Task 0 explicitly forbids porting a broken source state. Source uses white
 // background with pale text here; preserve readable 4.0 styling and keep diff.
 await compare('R08-completed-result','.completed-stage-result',true)
 project.details={...project.details,teaching_round:2,agile:{...project.details.agile,current_iteration:2}}
 for(const page of pages){
  await page.route(`**/api/projects/${project.id}/property/rounds/1/materials`,route=>route.fulfill({json:[evidence]}))
  await page.route(`**/api/projects/${project.id}/teaching/rounds/1`,route=>route.fulfill({json:{round:{summary:'冻结只读对照',snapshot:{code_commit:'frozen-fixed-commit'}},artifacts:[evidence]}}))
  await page.reload()
  if(viewport.width<700){
   await page.getByRole('button',{name:'操作帮助',exact:true}).click()
   await page.locator('.guide-round-track button').first().click()
   await page.getByRole('button',{name:'查看冻结成果 →',exact:true}).click()
  }else await page.locator('.iteration-roadmap ol button').first().click()
  await page.locator('.iteration-materials summary').click()
 }
 await compare('R07-history-material','.iteration-materials details')
 await Promise.all(pages.map(page=>page.locator('.frozen-round-preview summary').click()))
 await compare('R07-frozen-evidence','.frozen-round-preview details')
 for(const page of pages)expect.soft(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth)).toBe(true)
 await Promise.all(contexts.map(ctx=>ctx.close()))
})

test('R10 两端正常动效持续运行，低动态模式与指针离开保持静止',async({browser})=>{
 for(const viewport of viewports)for(const base of [reference,candidate]){
  const context=await browser.newContext({viewport,locale:'zh-CN',timezoneId:'Asia/Shanghai'})
  const page=await context.newPage()
  await page.goto(base)
  await page.getByRole('button',{name:'进入工作台',exact:true}).click()
  const canvas=page.locator('.workspace-core-visual canvas')
  await expect(canvas).toBeVisible()
  const frame=()=>canvas.evaluate(el=>(el as HTMLCanvasElement).toDataURL())
  const frames=()=>page.evaluate(()=>new Promise<void>(resolve=>{let n=0;function tick(){if(++n>8)resolve();else requestAnimationFrame(tick)}requestAnimationFrame(tick)}))
  const move=async(offset:number)=>{await canvas.scrollIntoViewIfNeeded();const rect=await canvas.boundingBox();await page.mouse.move(rect!.x+offset,rect!.y+offset)}
  const initial=await frame()
  await move(30)
  await frames()
  expect(await frame()).not.toBe(initial)
  await page.mouse.move(0,0)
  await page.emulateMedia({reducedMotion:'reduce'})
  await frames()
  const still=await frame()
  await move(100)
  await frames()
  expect(await frame()).toBe(still)
  await context.close()
 }
})
