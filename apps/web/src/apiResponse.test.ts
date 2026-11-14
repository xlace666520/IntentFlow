import {describe,expect,it} from 'vitest'
import {readApiResponse} from './apiResponse'

describe('API response handling',()=>{
 it('returns successful JSON',async()=>{
  await expect(readApiResponse(new Response('[{"id":"one"}]'))).resolves.toEqual([{id:'one'}])
 })
 it('preserves the actionable JSON error',async()=>{
  await expect(readApiResponse(new Response(JSON.stringify({detail:'智能模型服务请求失败，请改用手工模式。'}),{status:502})))
   .rejects.toThrow('智能模型服务请求失败，请改用手工模式。')
 })
 it.each(['Internal Server Error','<html>Bad Gateway</html>',''])('handles non-JSON failure %j',async body=>{
  await expect(readApiResponse(new Response(body,{status:500})))
   .rejects.toThrow('服务请求失败（HTTP 500），请稍后重试。')
 })
 it('handles structured validation details',async()=>{
  await expect(readApiResponse(new Response(JSON.stringify({detail:[{msg:'required'}]}),{status:422})))
   .rejects.toThrow('操作未完成，请核对输入后重试。')
 })
 it('reports malformed successful responses clearly',async()=>{
  await expect(readApiResponse(new Response('not JSON'))).rejects.toThrow('服务返回的数据格式异常')
 })
 it('accepts an empty successful response',async()=>{
  await expect(readApiResponse(new Response(null,{status:204}))).resolves.toBeNull()
 })
})
