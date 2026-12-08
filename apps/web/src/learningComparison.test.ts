import {describe, expect, it} from 'vitest'
import {claimsFromPreview, previewLegacyClaims} from './learningComparison'

describe('legacy learning conversion preview',()=>{
  it('copies only authored answers and leaves the original record and citation choices untouched',()=>{
    const answers = {attempt:' 我的判断 ',evidence:'',reflection:'核对真实情况',checked:['legacy']}
    const preview = previewLegacyClaims(answers)
    expect(preview).toEqual([{answer_field:'attempt',text:'我的判断'},{answer_field:'reflection',text:'核对真实情况'}])
    const claims = claimsFromPreview(preview,()=> 'explicit-id')
    expect(claims[0].claim_id).toBe('explicit-id')
    expect(claims[0]).not.toHaveProperty('conditions')
    expect(answers.attempt).toBe(' 我的判断 ')
  })
})
