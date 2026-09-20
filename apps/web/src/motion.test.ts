import {describe,expect,it} from 'vitest'
// @ts-expect-error Vitest runs in Node; the web project intentionally has no Node type dependency.
import {readFileSync} from 'node:fs'

const tokens=readFileSync(new URL('./tokens.css',import.meta.url),'utf8')
const motion=readFileSync(new URL('./phase3.css',import.meta.url),'utf8')
const phase2=readFileSync(new URL('./phase2.css',import.meta.url),'utf8')
const styles=[tokens,motion,phase2].join('\n')

describe('phase three restrained motion',()=>{
 it('defines bounded shared motion tokens',()=>{
  for(const value of ['--if-motion-fast: 160ms','--if-motion-standard: 220ms','--if-motion-slow: 480ms','--if-motion-enter: 560ms','--if-motion-distance: 10px','--if-ease-standard:'])expect(tokens).toContain(value)
  expect(tokens).not.toMatch(/--if-motion-(?:fast|standard|slow|enter):\s*(?:[7-9]\d\d|\d{4,})ms/)
 })

 it('never introduces an unbounded transition and keeps ordinary feedback below 300ms',()=>{
  expect(styles).not.toMatch(/transition\s*:\s*all\b/i)
  expect(motion).toContain('var(--if-motion-standard)')
  expect(tokens).toContain('--if-motion-standard: 220ms')
 })

 it('disables choreography and transforms for reduced motion',()=>{
  expect(motion).toContain('@media (prefers-reduced-motion:reduce)')
  expect(motion).toContain('.if-home-first .home-view,.engineering .eng-section {animation:none}')
  expect(motion).toContain('transition-duration:1ms!important')
  expect(motion).toContain('transform:none')
 })

 it('keeps desktop sidebar targets and removes its motion on mobile',()=>{
  expect(phase2).toContain('.shell.sidebar-collapsed > aside {width:80px')
  expect(phase2).toContain('.shell.sidebar-collapsed > main {width:calc(100% - 80px);margin-left:80px}')
  expect(motion).toContain('@media (max-width:700px)')
 })
})
