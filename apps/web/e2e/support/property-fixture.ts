import {expect,type Page} from '@playwright/test'

export async function enterPropertyFixture(page:Page,project:{name:string}){
 await page.goto('/')
 await expect(page.locator('.home-project-card').first()).toBeVisible()
 const allProjects=page.getByRole('button',{name:/^查看全部项目/})
 if(await allProjects.count())await allProjects.click()
 await page.getByRole('button',{name:new RegExp(project.name)}).first().click()
}
