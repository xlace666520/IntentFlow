import {test,expect} from '@playwright/test'

for(const width of [1280,960,720,375]){
 test(`首页在 ${width}px 下保持真实内容且无页面级溢出`,async({page})=>{
  await page.setViewportSize({width,height:900})
  await page.goto('/')
  await expect(page.getByRole('heading',{name:'从真实项目开始学习、实践与复盘'})).toBeVisible()
  await expect(page.getByRole('heading',{name:'在实践中逐轮深化'})).toBeVisible()
  await expect(page.getByText('以下是课程路线说明，不表示任何项目的实际进度或完成状态。')).toBeVisible()
  await expect(page.getByRole('button',{name:'体验物业管理完整示例'})).toBeVisible()
  await expect(page.getByRole('button',{name:'创建自己的项目'})).toBeVisible()
  expect(await page.evaluate(()=>document.documentElement.scrollWidth<=window.innerWidth+1)).toBe(true)
 })
}

test('首页区域关系、项目上限与辅助入口符合最终框架',async({page})=>{
 await page.setViewportSize({width:1280,height:900})
 await page.goto('/')
 await expect(page.locator('.home-hero-copy')).toBeVisible()
 await expect(page.locator('.home-learning-route')).toBeVisible()
 expect(await page.locator('.home-project-card').count()).toBeLessThanOrEqual(3)
 await expect(page.getByRole('button',{name:'学习与操作帮助'})).toBeVisible()
 await expect(page.getByText('其他小型练习')).toBeVisible()
 expect(await page.getByText(/最近访问|完成百分比/).count()).toBe(0)
})

test('1280桌面侧栏保持正常宽度且不覆盖主内容',async({page})=>{
 await page.setViewportSize({width:1280,height:900})
 const cdp=await page.context().newCDPSession(page)
 await cdp.send('Emulation.setPageScaleFactor',{pageScaleFactor:1})
 await page.goto('/')
 const geometry=await page.evaluate(()=>{
  const sidebar=document.querySelector('.shell > aside')!.getBoundingClientRect()
  const main=document.querySelector('.shell > main')!.getBoundingClientRect()
  return {innerWidth,devicePixelRatio,scale:visualViewport?.scale,sidebarWidth:sidebar.width,sidebarRight:sidebar.right,mainLeft:main.left,mainWidth:main.width}
 })
 expect(geometry).toMatchObject({innerWidth:1280,devicePixelRatio:1,scale:1,sidebarWidth:254,sidebarRight:254,mainLeft:254,mainWidth:1026})
 await expect(page.getByRole('heading',{name:'从真实项目开始学习、实践与复盘'})).toBeVisible()
 await expect(page.getByRole('button',{name:'体验物业管理完整示例'})).toBeVisible()
 await expect(page.getByRole('heading',{name:'在实践中逐轮深化'})).toBeVisible()
})

test('键盘焦点、弹窗和减少动态效果可用',async({page})=>{
 await page.emulateMedia({reducedMotion:'reduce'})
 await page.goto('/')
 await page.keyboard.press('Tab')
 await expect(page.getByRole('link',{name:'跳到当前任务'})).toBeFocused()
 await page.keyboard.press('Enter')
 await expect(page.locator('#workspace-main')).toBeFocused()
 await page.getByRole('button',{name:'创建自己的项目'}).click()
 const dialog=page.getByRole('dialog',{name:'创建 IntentFlow 项目'})
 await expect(dialog).toBeVisible()
 expect(await dialog.evaluate(element=>element.scrollWidth<=element.clientWidth+1)).toBe(true)
 await page.keyboard.press('Escape')
 await expect(dialog).toHaveCount(0)
})

test('200%等效窄视口下关键操作仍然可达',async({page})=>{
 await page.setViewportSize({width:640,height:450})
 await page.goto('/')
 await expect(page.getByRole('button',{name:'体验物业管理完整示例'})).toBeVisible()
 await expect(page.getByRole('button',{name:'创建自己的项目'})).toBeVisible()
 await expect(page.getByRole('button',{name:'学习与操作指南'}).first()).toBeVisible()
 expect(await page.evaluate(()=>document.documentElement.scrollWidth<=window.innerWidth+1)).toBe(true)
})
