import {test,expect} from 'vitest'
import {prototypeProgress} from './prototypeGuide'

test('逾期复核不能用两次631查询跳过630端点体验',()=>{
 const guide=[630,631].map(at=>({actor:'dispatcher',event:'overdue',accepted:true,ticket_id:'BX-001',at}))
 const events=[631,631].map(at=>({actor:'dispatcher',event:'overdue',accepted:true,ticket_id:'BX-001',at}))
 expect(prototypeProgress(events,'BX-001',guide)).toBe(0)
 expect(prototypeProgress([guide[0],guide[1]],'BX-001',guide)).toBe(2)
})
