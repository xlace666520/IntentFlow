/** Read API errors without exposing server text or HTML as a JSON parser error. */
export async function readApiResponse(response:Response):Promise<any>{
 const text=await response.text()
 let value:any=null
 if(text.trim()){
  try{value=JSON.parse(text)}catch{
   if(response.ok)throw new Error('服务返回的数据格式异常，请刷新后重试。')
  }
 }
 if(!response.ok){
  const fallback=response.status>=500
   ?`服务请求失败（HTTP ${response.status}），请稍后重试。`
   :'操作未完成，请核对输入后重试。'
  throw new Error(typeof value?.detail==='string'&&value.detail.trim()?value.detail:fallback)
 }
 return value
}
