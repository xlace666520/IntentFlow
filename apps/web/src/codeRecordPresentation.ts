import {formatDateTime} from './presentation'

export function codeRecordView(record:any) {
 const content=record.content||{}
 const mode=content.mode||(record.kind==='CODE_GENERATION'?'model':'')
 const source=({reference:'参考方案',manual:'手动修改',model:'模型生成'} as Record<string,string>)[mode]||'来源未记录'
 const attempts=Array.isArray(content.generation_attempts)?content.generation_attempts:[]
 const status=({ERROR:'生成未通过',APPLIED:'已应用',DRAFT:'已生成预览'} as Record<string,string>)[record.status]||'状态未记录'
 const empty=mode==='reference'?'本次为参考方案，无模型生成记录。':mode==='manual'?'本次为手动修改，无模型生成记录。':mode==='model'?'本次未记录模型生成过程。':'本次无模型生成记录，来源未记录。'
 const date=new Date(record.created_at)
 const time=formatDateTime(record.created_at)+(record.created_at&&!Number.isNaN(date.getTime())?`:${String(date.getSeconds()).padStart(2,'0')}`:'')
 return {source,attempts,status,empty,time,files:content.files&&typeof content.files==='object'?Object.keys(content.files):[],application:record.status==='APPLIED'?'已应用并创建本地提交':['DRAFT','ERROR'].includes(record.status)?'未应用':'应用状态未记录'}
}
