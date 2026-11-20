export const prototypeSteps = [
 {actor:'resident-a',event:'submit',accepted:true,title:'居民提交报修',question:'提交后应保存什么、进入哪个状态？'},
 {actor:'dispatcher',event:'accept',accepted:true,title:'客服受理',question:'受理与派单为什么要区分？'},
 {actor:'dispatcher',event:'assign',accepted:true,title:'客服指派王师傅',question:'负责人身份如何影响处理权限？'},
 {actor:'worker-b',event:'start',accepted:false,title:'未指派的赵师傅尝试处理',question:'同为维修人员，应该允许吗？'},
 {actor:'worker-a',event:'start',accepted:true,title:'王师傅开始处理',question:'角色和前置状态是否同时满足？'},
 {actor:'worker-a',event:'complete',accepted:false,title:'尝试不写结果就完成',question:'为什么需要明确拒绝？'},
 {actor:'worker-a',event:'complete',accepted:true,title:'填写结果并提交',question:'维修完成是否等于居民确认？'},
 {actor:'resident-a',event:'close',accepted:true,title:'居民确认',question:'怎样判断同一张工单已形成闭环？'},
]
export function prototypeProgress(events:any[],ticketId:string,guide:any[]=prototypeSteps):number{
 let index=0
 for(const event of events){const step=guide[index];if(!step)break;if((step.ticket_id||index>0)&&event.ticket_id!==(step.ticket_id||ticketId))continue;if(['result','contact_at','at'].some(k=>k in step&&event[k]!==step[k]))continue;if(event.actor===step.actor&&event.event===step.event&&event.accepted===step.accepted)index++}
 return index
}
