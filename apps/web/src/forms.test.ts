import {describe,it,expect} from 'vitest'
import {decodeField,encodeField} from './forms'
describe('human wizard values',()=>{
 it('preserves command argument arrays and spaces',()=>{
  const schema={type:'array',items:{type:'array'}}
  const commands=[['{python}','-m','unittest'],['tool','a b']]
  expect(decodeField(encodeField(commands,schema),schema)).toEqual(commands)
 })
 it('rejects invalid command JSON',()=>expect(()=>decodeField('python -m pytest',{type:'array',items:{type:'array'}})).toThrow())
 it('does not fill conclusions',()=>expect(encodeField(undefined,{type:'array',items:{type:'string'}})).toBe(''))
})
