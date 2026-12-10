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
 it('keeps material rules on separate lines and reads an action table',()=>{
  const blocks=parseMarkdown('角色：居民。\n状态：submitted→accepted。\n\n## 动作表\n|动作|角色|结果|\n|---|:---:|---:|\n|**submit**|居民|`submitted`|\n|view|客服\\|维修|不变|\n\n后续说明')
  expect(blocks.map(block=>block.kind)).toEqual(['paragraph','heading','table','paragraph'])
  expect(blocks[0].lines?.map(line=>line[0].text)).toEqual(['角色：居民。','状态：submitted→accepted。'])
  expect(blocks[2].table?.align).toEqual([undefined,'center','right'])
  expect(blocks[2].table?.rows[0][0][0]).toEqual({kind:'strong',text:'submit'})
  expect(blocks[2].table?.rows[1][1][0].text).toBe('客服|维修')
 })
 it('reads pipe-separated headers with optional outer pipes and keeps ordinary pipes as text',()=>{
  const blocks=parseMarkdown('动作 | 示例\n--- | ---\n查看 | `a|b`\n继续读 | 原文\n\n这是 | 普通文本')
  expect(blocks.map(block=>block.kind)).toEqual(['table','paragraph'])
  expect(blocks[0].table?.rows[0][1][0]).toEqual({kind:'code',text:'a|b'})
  expect(blocks[1].lines?.[0][0].text).toBe('这是 | 普通文本')
 })
})
