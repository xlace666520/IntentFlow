import {describe,expect,it} from 'vitest'
// @ts-expect-error Vitest runs in Node; the web project intentionally has no Node type dependency.
import {readFileSync} from 'node:fs'

const theme=readFileSync(new URL('./tokens.css',import.meta.url),'utf8')

describe('IntentFlow light theme tokens',()=>{
 it('defines semantic surfaces, interaction and status colors',()=>{
  for(const token of ['--if-bg-page','--if-surface-primary','--if-text-primary','--if-text-secondary','--if-primary','--if-primary-hover','--if-primary-active','--if-focus','--if-info','--if-success','--if-warning','--if-danger'])expect(theme).toContain(`${token}:`)
 })
 it('maps Element Plus to semantic tokens',()=>{
  expect(theme).toContain('--el-color-primary: var(--if-primary)')
  expect(theme).toContain('--el-text-color-primary: var(--if-text-primary)')
  expect(theme).toContain('--el-border-color: var(--if-border-default)')
  expect(theme).toContain('--el-mask-color: var(--if-mask)')
 })
 it('covers focus, disabled, validation and responsive states',()=>{
  for(const rule of [
   ':focus-visible','.el-button--primary:not(.is-disabled):hover','.el-button--primary:not(.is-disabled):active',
   '.el-button.is-disabled','.el-button.is-loading','.el-input__wrapper.is-focus','.el-input.is-disabled',
   '.el-input__inner[readonly]','.el-form-item.is-error','.el-tag--success','--el-table-row-hover-bg-color',
   '.el-dialog','.el-overlay','@media (max-width:700px)','@media (prefers-reduced-motion:reduce)'
  ])expect(theme).toContain(rule)
 })
})
