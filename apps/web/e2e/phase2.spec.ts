import {test,expect} from '@playwright/test'

const project=(index:number)=>({
 id:`home-${index}`,name:`项目 ${index}`,description:`第 ${index} 个可靠项目说明`,source_type:'blank',repository:index%2?'':`C:/safe/project-${index}`,details:{}
})

test('首页按API稳定顺序展示最多三个项目并保留全部入口',async({page})=>{
 for(const count of [0,1,3,4]){
  await page.route('**/api/projects',route=>route.request().method()==='GET'?route.fulfill({status:200,contentType:'application/json',body:JSON.stringify(Array.from({length:count},(_,index)=>project(index+1)))}):route.continue())
  await page.goto('/')
  await expect(page.locator('.home-project-card')).toHaveCount(Math.min(count,3))
  await expect(page.getByRole('heading',{name:'继续项目'})).toBeVisible()
  await expect(page.getByRole('button',{name:'体验物业管理完整示例'})).toBeVisible()
  await expect(page.getByRole('button',{name:'创建自己的项目'})).toBeVisible()
  await expect(page.getByRole('button',{name:'学习与操作指南'}).first()).toBeVisible()
  await expect(page.getByText('其他小型练习',{exact:true})).toBeVisible()
  await expect(page.getByText('最近活动',{exact:true})).toHaveCount(0)
  await expect(page.getByText(/完成百分比|完成率/)).toHaveCount(0)
  if(count===4){
   const showAll=page.getByRole('button',{name:'查看全部项目（4）'})
   await expect(showAll).toBeVisible()
   await showAll.click()
   await expect(page.locator('.home-project-card')).toHaveCount(4)
   await expect(page.getByRole('button',{name:'收起项目'})).toHaveAttribute('aria-expanded','true')
   await page.getByRole('button',{name:'收起项目'}).click()
   await expect(page.locator('.home-project-card')).toHaveCount(3)
  }else await expect(page.getByRole('button',{name:/查看全部项目/})).toHaveCount(0)
  await page.unroute('**/api/projects')
 }
})

test('首页项目卡进入对应真实项目',async({page,request})=>{
 const created=await (await request.post('/api/projects',{data:{name:'首页卡片真实项目',mode:'property'}})).json()
 await page.route('**/api/projects',async route=>{
  if(route.request().method()!=='GET')return route.continue()
  const response=await route.fetch()
  const projects=await response.json()
  await route.fulfill({response,json:projects.filter((item:any)=>item.id===created.id)})
 })
 await page.goto('/')
 await page.getByRole('button',{name:'进入项目 首页卡片真实项目'}).click()
 await expect(page.getByRole('navigation',{name:'当前迭代的项目流程'})).toBeVisible()
 await expect(page.locator('.breadcrumb')).toContainText('首页卡片真实项目')
})

test('桌面侧栏折叠偏好只保存布尔值且移动端不受破坏',async({page})=>{
 await page.setViewportSize({width:1280,height:900})
 await page.goto('/')
 const sidebar=page.getByRole('complementary',{name:'项目侧栏'})
 await expect(sidebar).toHaveCSS('width','254px')
 await page.getByRole('button',{name:'折叠项目侧栏'}).click()
 await expect(sidebar).toHaveCSS('width','80px')
 expect(await page.evaluate(()=>Object.fromEntries(Array.from({length:localStorage.length},(_,index)=>{const key=localStorage.key(index)!;return [key,localStorage.getItem(key)]})))).toEqual({'intentflow:sidebar-collapsed':'true'})
 await page.reload()
 await expect(sidebar).toHaveCSS('width','80px')
 await page.setViewportSize({width:375,height:812})
 await expect(sidebar).toHaveCSS('width','375px')
 await expect(page.getByRole('combobox',{name:'当前项目'})).toBeVisible()
 expect(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth)).toBe(true)
 await page.setViewportSize({width:1280,height:900})
 await page.getByRole('button',{name:'展开项目侧栏'}).click()
 await expect(sidebar).toHaveCSS('width','254px')
 expect(await page.evaluate(()=>localStorage.getItem('intentflow:sidebar-collapsed'))).toBe('false')
})

test('960、720、375宽度、200%缩放和键盘入口保持可达',async({page})=>{
 await page.goto('/')
 for(const width of [960,720,375]){
  await page.setViewportSize({width,height:900})
  expect(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth)).toBe(true)
  await expect(page.getByRole('button',{name:'体验物业管理完整示例'})).toBeVisible()
  await expect(page.getByRole('button',{name:'创建自己的项目'})).toBeVisible()
  await expect(page.getByText('其他小型练习',{exact:true})).toBeVisible()
 }
 await page.setViewportSize({width:1280,height:900})
 const cdp=await page.context().newCDPSession(page)
 await cdp.send('Emulation.setPageScaleFactor',{pageScaleFactor:2})
 await expect(page.getByRole('button',{name:'创建自己的项目'})).toBeVisible()
 await expect(page.getByRole('button',{name:'折叠项目侧栏'})).toBeVisible()
 await cdp.send('Emulation.setPageScaleFactor',{pageScaleFactor:1})
 await page.reload()
 await page.keyboard.press('Tab')
 await expect(page.getByRole('link',{name:'跳到当前任务'})).toBeFocused()
 await page.keyboard.press('Enter')
 await expect(page.locator('#workspace-main')).toBeFocused()
})

test('工程规则、架构与验证切片保留真实状态和导航',async({page})=>{
 await page.goto('/')
 await page.getByText('其他小型练习',{exact:true}).click()
 await page.getByRole('button',{name:'打开校园活动报名案例'}).click()
 await page.getByRole('button',{name:'确认并创建'}).click()
 await expect(page.locator('.engineering.eng-tab-rules')).toBeVisible()
 await expect(page.getByRole('heading',{name:'正式规则'})).toBeVisible()
 const journey=page.getByRole('navigation',{name:'当前迭代的项目流程'})
 await journey.getByRole('button',{name:/工程设计/}).click()
 await expect(page.locator('.engineering.eng-tab-architecture')).toBeVisible()
 await expect(page.getByRole('heading',{name:'设计约束与业务理由'})).toBeVisible()
 await journey.getByRole('button',{name:/验证与复验/}).click()
 await expect(page.locator('.engineering.eng-tab-verify')).toBeVisible()
 await expect(page.getByRole('heading',{name:'3. 核对测试覆盖'})).toBeVisible()
 expect(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth)).toBe(true)
})
