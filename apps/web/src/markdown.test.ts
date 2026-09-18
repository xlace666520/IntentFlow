import {describe,expect,it} from 'vitest'
import {parseMarkdown} from './markdown'

describe('safe markdown presentation',()=>{
 it('turns markdown markers into headings, lists, emphasis and code blocks',()=>{
  const blocks=parseMarkdown('## 标题\n\n- **重点**\n- `字段`\n\n```py\nprint(1)\n```')
  expect(blocks.map(block=>block.kind)).toEqual(['heading','unordered','code'])
  expect(blocks[0].lines?.[0][0].text).toBe('标题')
  expect(blocks[1].lines?.[0][0]).toEqual({kind:'strong',text:'重点'})
 expect(blocks[2].text).toBe('print(1)')
 })
 it('accepts compact, indented and escaped-line headings from imported materials',()=>{
  const blocks=parseMarkdown('\uFEFF  ##没有空格\\n\\n正文')
  expect(blocks.map(block=>block.kind)).toEqual(['heading','paragraph'])
  expect(blocks[0].level).toBe(2)
  expect(blocks[0].lines?.[0][0].text).toBe('没有空格')
 })
 it('keeps html as inert text',()=>expect(parseMarkdown('<script>alert(1)</script>')[0].lines?.[0][0].text).toContain('<script>'))
})
