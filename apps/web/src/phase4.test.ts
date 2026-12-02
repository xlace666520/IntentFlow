import {describe,expect,it} from 'vitest'
// @ts-expect-error Vitest runs in Node; the web project intentionally has no Node type dependency.
import {readFileSync} from 'node:fs'

const app=readFileSync(new URL('./App.vue',import.meta.url),'utf8')
const home=readFileSync(new URL('./home/HomeLanding.vue',import.meta.url),'utf8')
const route=readFileSync(new URL('./home/HomeTeachingRoute.vue',import.meta.url),'utf8')
const tokens=readFileSync(new URL('./tokens.css',import.meta.url),'utf8')
const phase4=readFileSync(new URL('./phase4.css',import.meta.url),'utf8')
const main=readFileSync(new URL('./main.ts',import.meta.url),'utf8')

describe('phase four visual system',()=>{
 it('shows the four-round route as teaching guidance rather than project progress',()=>{
  expect(route).toContain('每一轮都经历八个工程阶段')
  expect(route).toContain('不表示实际项目进度')
  expect(app).not.toMatch(/最近项目|最近访问|完成百分比/)
 })

 it('keeps the real homepage actions and at most three project cards',()=>{
  for(const label of ['体验物业管理完整示例','创建自己的项目','学习与操作指南','全过程追溯','其他小型练习'])expect(home+app).toContain(label)
  expect(app).toContain('visibleHomeProjects')
  expect(app).toContain('@experience="chooseExample"')
  expect(app).toContain('@demo="startNewPropertyDemo"')
 })

 it('loads semantic phase four styles after earlier phases',()=>{
  expect(main.indexOf("import './phase4.css'")).toBeGreaterThan(main.indexOf("import './phase3.css'"))
  for(const token of ['--if-surface-brand','--if-primary-border','--if-primary-emphasis','--if-shadow-card'])expect(tokens).toContain(token)
 })

 it('supports required breakpoints, local table scrolling, and visible focus',()=>{
  for(const width of ['1100px','960px','720px','400px'])expect(phase4).toContain(`max-width:${width}`)
  expect(phase4).toContain('overflow-x:auto')
  expect(phase4).not.toMatch(/(?:^|\n)\s*(?:html|body)\s*\{[^}]*overflow-x\s*:\s*hidden/i)
  expect(phase4).toContain(':focus-visible')
 })

 it('keeps restrained motion and avoids blanket overrides',()=>{
  expect(phase4).not.toMatch(/transition\s*:\s*all\b/i)
  expect(phase4).not.toContain('!important')
  expect(phase4).toContain('@media (prefers-reduced-motion:reduce)')
 })
})
