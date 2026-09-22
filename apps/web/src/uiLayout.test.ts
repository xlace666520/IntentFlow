import {describe,expect,it} from 'vitest'
import {homeProjects,readSidebarCollapsed,SIDEBAR_COLLAPSED_KEY,writeSidebarCollapsed} from './uiLayout'

describe('phase two layout helpers',()=>{
 it('shows at most three projects and preserves API order',()=>{
  const projects=[{id:'first'},{id:'second'},{id:'third'},{id:'fourth'}]
  expect(homeProjects(projects).map(project=>project.id)).toEqual(['first','second','third'])
  expect(homeProjects(projects.slice(0,1))).toEqual([{id:'first'}])
  expect(homeProjects(projects,true)).toEqual(projects)
 })

 it('stores only the sidebar boolean preference',()=>{
  const values=new Map<string,string>()
  const storage={getItem:(key:string)=>values.get(key)??null,setItem:(key:string,value:string)=>values.set(key,value)}
  expect(readSidebarCollapsed(storage)).toBe(false)
  expect(writeSidebarCollapsed(storage,true)).toBe(true)
  expect([...values.entries()]).toEqual([[SIDEBAR_COLLAPSED_KEY,'true']])
  expect(readSidebarCollapsed(storage)).toBe(true)
 })

 it('falls back to expanded when storage is damaged or unavailable',()=>{
  const damaged={getItem:()=>'{broken',setItem:()=>{throw new Error('blocked')}}
  const blocked={getItem:()=>{throw new Error('blocked')},setItem:()=>{throw new Error('blocked')}}
  expect(readSidebarCollapsed(damaged)).toBe(false)
  expect(readSidebarCollapsed(blocked)).toBe(false)
  expect(readSidebarCollapsed(null)).toBe(false)
  expect(writeSidebarCollapsed(blocked,true)).toBe(false)
  expect(writeSidebarCollapsed(null,true)).toBe(false)
 })
})
