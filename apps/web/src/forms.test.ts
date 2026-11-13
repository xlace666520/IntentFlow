import {describe,it,expect} from 'vitest'
import {decodeField,encodeField,editableFields,restoreFields,supplementFields,undoSupplement,commandErrors} from './forms'
describe('human wizard values',()=>{
 it('shows the acceptance alias once without dropping a standalone criterion',()=>{
  expect(editableFields({properties:{acceptance:{},acceptance_criteria:{},goal:{}}}).map(([key])=>key)).toEqual(['acceptance','goal'])
  expect(editableFields({properties:{acceptance_criteria:{}}}).map(([key])=>key)).toEqual(['acceptance_criteria'])
 })
 it('preserves command argument arrays and spaces',()=>{
  const schema={type:'array',items:{type:'array'}}
  const commands=[['{python}','-m','unittest'],['tool','a b']]
  expect(decodeField(encodeField(commands,schema),schema)).toEqual(commands)
 })
 it('rejects invalid command JSON',()=>expect(()=>decodeField('python -m pytest',{type:'array',items:{type:'array'}})).toThrow())
 it('does not fill conclusions',()=>expect(encodeField(undefined,{type:'array',items:{type:'string'}})).toBe(''))
})

describe('explicit candidate supplementation',()=>{
 const entries:[string,any][]=[['title',{type:'string'}],['decision',{type:'string',enum:['GO','OBSERVE']}],['tests',{type:'array',items:{type:'array'}}]]
 it('starts blank including enum fields, and preserves saved blank or partial drafts',()=>{
  expect(restoreFields(entries)).toEqual({title:'',decision:'',tests:''})
  expect(restoreFields(entries,{title:'student',decision:''})).toEqual({title:'student',decision:'',tests:''})
 })
 it('preserves independent student work and remembers the exact candidate used',()=>{
  const filled=supplementFields(entries,{title:'student',decision:'',tests:''},{title:'model',decision:'GO',tests:[['python','a b']]},{})
  expect(filled.fields.title).toBe('student')
  expect(filled.references).toEqual({decision:'GO',tests:'["python","a b"]'})
  // A newer candidate must not affect undo of a persisted older supplement.
  const restored=JSON.parse(JSON.stringify(filled))
  restored.fields.tests='["python","student-test"]'
  const undone=undoSupplement(restored.fields,restored.references)
  expect(undone.fields).toEqual({title:'student',decision:'',tests:'["python","student-test"]'})
  expect(undone.cleared).toBe(1);expect(undone.kept).toBe(1)
 })
 it('reports original line numbers without losing malformed input',()=>{
  const input='["{python}","-m","unittest"]\n\npython test.py\n{"command":"test"}\n[1]'
  expect(commandErrors(input)).toEqual([3,4,5].map(n=>`第 ${n} 行：请填写非空 JSON 字符串参数数组。`))
  expect(commandErrors('')).toEqual([])
 })
})
