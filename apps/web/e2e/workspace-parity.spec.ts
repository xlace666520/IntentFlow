import {expect,test} from '@playwright/test'

test('工作台来源立方体、同名项目身份和校园完整案例入口',async({page,request})=>{
 const errors:string[]=[]
 page.on('pageerror',error=>errors.push(error.message))
 const name=`同名工作台 ${Date.now()}`
 const projects=[]
 for(let n=0;n<2;n++)projects.push(await (await request.post('/api/projects',{data:{name}})).json())
 await page.goto('/')
 await page.getByRole('button',{name:'进入工作台',exact:true}).click()
 await expect(page.locator('.workspace-core-visual')).toBeVisible()
 await expect(page.locator('.workspace-hero h1')).toHaveText('从真实需求到可信交付')
 const selector=page.getByRole('combobox',{name:'当前项目',exact:true})
 await selector.click()
 await selector.fill(name)
 await expect(page.getByRole('option')).toHaveCount(2)
 for(const p of projects)await expect(page.getByRole('option').filter({hasText:p.id.slice(0,6)})).toBeVisible()
 await page.getByRole('option').filter({hasText:projects[1].id.slice(0,6)}).click()
 await expect(page.locator('.project-select')).toContainText(`${name} · ${projects[1].id.slice(0,6)}`)
 await page.getByRole('button',{name:'返回首页',exact:true}).click()
 await page.getByRole('button',{name:'打开校园案例',exact:true}).click()
 await expect(page.getByRole('region',{name:'校园活动分轮实践'})).toBeVisible()
 expect(errors).toEqual([])
})
