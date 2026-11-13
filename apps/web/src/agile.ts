export type AgileIteration={number:number;title:string;goal:string;length_weeks:number}

export const requiredIterations:Omit<AgileIteration,'length_weeks'>[]=[
 {number:1,title:'最小可用原型',goal:'用最小范围跑通核心业务流程，交付可演示、可验证的版本。'},
 {number:2,title:'前向部署与用户访谈',goal:'把原型交给目标用户试用，通过访谈记录真实阻力、误解与新增需求。'},
 {number:3,title:'从数据中获取需求',goal:'分析运行指标、用户行为与异常数据，用证据确定下一批需求。'},
 {number:4,title:'运行与维护',goal:'处理业务变更、故障、性能与持续维护，并形成后续迭代计划。'},
]

export const propertyIterationGoals=[
 '在脚手架上完成报修核心闭环，实际实现、验证并运行。',
 '继承首轮版本开展试用与访谈，依据反馈改进负责人和结果呈现。',
 '分析本轮独立工单与催办样本，实现联系安排；区分模拟和真实效果。',
 '处理取消、返修和旧工单兼容，执行维护回归及恢复检查。',
]

// Reading guides for planned rounds; selecting a round does not mark it complete.
export const iterationReading:Record<number,{focus:string[];propertyFiles:string[]}>= {
 1:{focus:['初始业务需求、核心实现与实际验收。'],propertyFiles:[]},
 2:{focus:['试用反馈、需求协商与小步改进。'],propertyFiles:[]},
 3:{focus:['本轮数据质量、需求分析与联系安排。'],propertyFiles:[]},
 4:{focus:['维护变更、回归与数据保护。'],propertyFiles:[]},
}

export function iterationGoals(count:number,current:string[]=[]){
 return Array.from({length:Math.max(4,Math.min(count||4,8))},(_,index)=>
  current[index]||requiredIterations[index]?.goal||'根据上一轮反馈与运行证据，交付下一项可验证改进。')
}

export function iterationTitle(index:number){
 return requiredIterations[index]?.title||`持续改进 ${index+1}`
}
