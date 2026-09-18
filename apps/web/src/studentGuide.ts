export type Lesson = {
  question:string; minutes:string; concept:string; deliverable:string
  steps:string[]; ownSteps:string[]; materials:string[]; hints:string[]
  bad:string; good:string; checks:string[]; reflection:string
}
export type LearningGrade={score:number;level:string;dimensions:{name:string;score:number;comment:string}[];next:string;sourceHint:string;referencePoints:string[]}
type CaseGuidance={evidenceTerms:string[];reasonTerms:string[];scopeTerms:string[];testTerms:string[];sourceHint:string;referencePoints:string[]}
export const caseGuidance:Record<string,CaseGuidance>={
 'project-context':{evidenceTerms:['居民','客服','维修人员','访谈','项目背景'],reasonTerms:['因为','因此','说明','导致'],scopeTerms:['本轮','范围','不增加','不负责','不能保证'],testTerms:['查看','显示','待确认','本人'],sourceHint:'先查看“项目背景与本轮目标”“角色职责与用户旅程”和“居民访谈记录”。',referencePoints:['识别居民、客服和维修人员的职责','指出居民看不到预计联系时间的信息缺口','区分线上信息展示与线下维修履约','明确短信、自动派单等不进入本轮','保留至少一个待确认问题']},
 'problem-evidence':{evidenceTerms:['访谈','日志','问题单','工单','测试'],reasonTerms:['因为','对照','表明','尚不能证明'],scopeTerms:['实际','期望','假设','原因'],testTerms:['复现','失败','观察','验证'],sourceHint:'先查看“问题单与复现步骤”“模拟运行日志”和“居民访谈记录”。',referencePoints:['写清当前结果与期望结果','引用访谈、日志或测试中的具体事实','把展示遗漏与未填写区分开','将未经验证的原因标为假设']},
 specification:{evidenceTerms:['业务规则','验收清单','访谈','工单'],reasonTerms:['因为','所以','对应','依据'],scopeTerms:['已填写','未填写','本人','其他居民','不增加'],testTerms:['当','如果','应','显示','不得'],sourceHint:'先查看“业务规则与状态约定”“需求分歧与优先级”和“验收清单与测试映射”。',referencePoints:['写出条件、操作和可观察结果','覆盖已填写与未填写两种情况','保留本人访问限制','说明本轮方案取舍']},
 'engineering-intent':{evidenceTerms:['模块职责','验收清单','业务规则','测试'],reasonTerms:['因为','所以','对应','避免'],scopeTerms:['只修改','保持','不得','兼容','权限'],testTerms:['文件','测试','验证','断言'],sourceHint:'先查看“模块职责与修改边界”和“验收清单与测试映射”。',referencePoints:['把需求对应到居民详情读取位置','说明为什么只修改展示模块','列出权限、状态和旧数据保护行为','给出对应测试方法']},
 'software-change':{evidenceTerms:['代码差异','测试','提交','设计'],reasonTerms:['因为','对应','实现','保持'],scopeTerms:['只修改','未修改','范围','无关'],testTerms:['测试','断言','提交','版本'],sourceHint:'对照代码差异、工程设计和验收测试再作答。',referencePoints:['解释关键代码变化','确认修改没有越过设计范围','说明新增或更新的测试','固定可复验的代码版本']},
 verification:{evidenceTerms:['测试','断言','输出','提交'],reasonTerms:['因为','失败','原因','定位'],scopeTerms:['已覆盖','未覆盖','风险','环境'],testTerms:['预期','实际','通过','复验'],sourceHint:'查看逐项测试结果，并把失败位置对应到验收标准。',referencePoints:['说明测试对应的代码版本','区分未运行、失败和通过','解释至少一个失败的预期与实际','指出尚未覆盖的风险']},
 'runtime-outcome':{evidenceTerms:['指标','工单','回放','观察'],reasonTerms:['因为','相比','说明','不能证明'],scopeTerms:['口径','样本','周期','限制'],testTerms:['变更前','变更后','分母','数据来源'],sourceHint:'查看“效果评估口径与后续观察”和前后工单回放结果。',referencePoints:['定义指标口径和数据来源','用相同样本比较前后结果','区分测试通过与真实使用效果','根据证据强度选择下一步']},
 'next-change':{evidenceTerms:['访谈','需求','修改','测试','回放'],reasonTerms:['因为','改变','修正','下一轮'],scopeTerms:['新问题','未知','风险','不直接套用'],testTerms:['计划','收集','验证','验收'],sourceHint:'回看本轮追溯记录和“下一轮变更请求”。',referencePoints:['串联问题到效果的证据链','解释一次判断修正','指出仍未知的内容','为下一轮制定独立验证计划']},
}
export const studentLessons:Record<string,Lesson> = {
 'project-context':{
  question:'谁在什么场景下遇到了问题？本轮不解决什么？',minutes:'15–25 分钟',
  concept:'系统边界是本轮承担的责任范围。先理解使用者与业务，再讨论功能。',
  deliverable:'用户、现有流程、本轮范围，以及至少一个待确认问题。',
  steps:['先读项目背景，再读角色职责与居民访谈。','用自己的话记录用户、困扰和本轮边界。','打开项目理解草稿，对照材料修改并逐项核对。'],
  ownSteps:['选择一个能接触到真实使用者的小问题；第一轮只做一条业务流程。','整理一次访谈或一条实际记录，通过“添加原始证据”保存来源。','写明用户、现有流程、要改什么和暂不改什么，再填写项目理解。'],
  materials:['项目背景与本轮目标','角色职责与用户旅程','居民访谈记录'],
  hints:['先找出“谁、何时、做什么、卡在哪里”，不要急着列功能。','分别写“系统负责……”和“本轮不负责……”，检查是否混入未经确认的承诺。'],
  bad:'做一个功能齐全的物业平台，让大家满意。',good:'本轮让居民查看自己报修单的联系安排；不增加短信，也不保证维修人员一小时内上门。',
  checks:['能指出主要使用者和材料来源','能说明本轮包含与不包含的范围','能区分已知事实和待确认问题'],reflection:'为什么不能把用户提出的所有愿望都直接列入本轮范围？'
 },
 'problem-evidence':{
  question:'这是有证据的问题，还是我们对原因的猜测？',minutes:'20–30 分钟',
  concept:'事实是可核对的观察，观点是人的判断，推断需要进一步验证。',deliverable:'问题陈述、支持证据、影响，以及尚未证实的原因。',
  steps:['阅读问题单、日志和访谈，分别找出事实与推断。','预测初始测试会在哪里失败，再运行初始版本测试。','比较输出与预测，形成有来源的问题分析。'],
  ownSteps:['收集可复现步骤、日志、截图说明或访谈原话，注明时间和来源。','写出当前结果与期望结果；列一个原因假设和验证方法。','先复现或补充证据，再确认问题，不把猜测写成事实。'],
  materials:['问题单与复现步骤','模拟运行日志','居民访谈记录'],hints:['“居民说不知道何时联系”不等于“维修人员没有填写”。','对照填写记录与居民详情，判断问题发生在采集、保存还是展示环节。'],
  bad:'维修人员效率低，所以要自动承诺一小时上门。',good:'访谈反映居民看不到联系安排；需对照已填写工单与详情输出，确认是否为展示遗漏。',
  checks:['每个关键判断能对应具体证据','写清实际与期望的差距','未验证的原因已标为假设'],reflection:'哪一条新证据会让你改变当前的问题判断？'
 },
 specification:{
  question:'别人怎样判断这个需求确实实现了？',minutes:'25–40 分钟',
  concept:'验收标准必须包含条件、操作和可观察结果；原型用于澄清需求，不证明代码正确。',deliverable:'可验收需求、正常与例外场景，以及范围取舍理由。',
  steps:['先写一条验收标准，再核对并确认需求草稿。','按报修带练逐步切换居民、客服、维修人员，比较预测与结果。','补充越权和漏填场景，记录方案取舍，再进入工程设计。'],
  ownSteps:['用“在……条件下，用户……，系统应……”写一条核心需求。','为同一需求设计正常、边界、非法输入或越权场景；可以使用纸面原型或实际应用。','记录预期与实际的差异，修改含糊规则并说明本轮不做的内容。'],
  materials:['业务规则与状态约定','需求分歧与优先级','验收清单与测试映射'],hints:['把“更方便”“更快”“更安全”换成可以观察或测量的行为。','分别考虑已填写、未填写、无权查看、工单已结束这四种条件。'],
  bad:'报修详情应友好地显示联系时间。',good:'已派单且填写了联系时间时，本人查看详情可见预计时间；未填写时显示“待填写”，其他居民不可读取。',
  checks:['验收结果可以明确判定','体验了正常与至少一种例外','范围冲突有明确取舍及理由'],reflection:'原型符合需求，为什么仍然需要测试实际代码？'
 },
 'engineering-intent':{
  question:'怎样用尽量小的修改实现需求，同时保护已有行为？',minutes:'20–30 分钟',
  concept:'设计把需求连接到模块责任与实现位置。保护行为是这次修改不能破坏的约定。',deliverable:'需求到模块、修改位置和测试的对应关系，以及设计取舍。',
  steps:['对照模块职责，定位居民详情展示的实现位置。','解释为什么只修改 readmodel.py，并列出必须保留的权限和状态行为。','核对设计草稿中的文件范围、测试命令和验收依据。'],
  ownSteps:['找到承载核心业务的入口、数据处理和展示模块，画出一条调用路径。','把每条需求对应到拟修改的位置、理由和验证方法。','比较至少两个实现方案，写清允许范围、保护范围和风险。'],
  materials:['模块职责与修改边界','业务规则与状态约定','验收清单与测试映射'],hints:['先问“这个信息已经保存了吗”，再决定改数据层还是展示层。','逐项检查身份权限、状态流转、旧数据兼容，说明为什么不能改变。'],
  bad:'重写整个模块，测试以后再考虑。',good:'在居民详情读取处补充联系时间；保持本人访问限制和终态逻辑，用权限、状态与展示验收测试复验。',
  checks:['每项修改能追溯到需求','保护行为有业务理由','解释了所选方案与替代方案的取舍'],reflection:'如果把修改放到另一个模块，会增加什么耦合或风险？'
 },
 'software-change':{
  question:'这次代码差异是否只实现了约定的需求？',minutes:'25–45 分钟',
  concept:'先记录修改前可比较的版本；提交记录把实现与验证固定在同一份代码上。',deliverable:'可审阅的代码差异、对应测试，以及修改前后的代码版本。',
  steps:['先记录修改前版本，再查看参考修改。','逐行解释状态判断、字段读取和旧数据处理，不直接跳过审阅。','应用已审阅修改或自行实现；随后进入验证检查实际结果。'],
  ownSteps:['连接本地版本库，提交一个可运行的初始版本，再记录修改前的代码版本。','在开发工具中按设计实现最小修改，同时补充验收测试。','检查代码变化，提交修改与测试，然后回到平台验证该版本。'],
  materials:['模块职责与修改边界','验收清单与测试映射'],hints:['先用自己的话解释新增条件会允许和阻止哪些情况。','代码能运行不代表差异正确：检查是否误改权限、测试断言或无关文件。'],
  bad:'顺手修改多个无关模块，最后只提交了业务代码。',good:'提交展示逻辑和验收测试；对照差异确认未改权限与流转规则，记录提交编号供复验。',
  checks:['能解释关键代码差异','修改没有越过设计范围','代码与测试已一起提交'],reflection:'为什么验证未提交的工作目录，不能替代验证一个确定的提交？'
 },
 verification:{
  question:'失败是实现错误、需求含糊，还是测试假设不成立？',minutes:'20–35 分钟',
  concept:'测试通过只支持已测试的行为。失败、未运行、未知和旧版本结果必须分别处理。',deliverable:'当前提交的测试结果、失败原因分析与修复后的复验。',
  steps:['确保参考修改已应用并提交，再执行确定性验证。','逐项核对展示、权限和状态测试；对照初始失败说明修复依据。','有失败时记录预期、实际和原因假设，修复后重新验证。'],
  ownSteps:['为需求选择正常、边界、异常和回归测试，检查测试真的断言了验收标准。','提交代码后执行验证；失败时读第一处有效错误并定位关联需求。','区分环境错误与业务失败，修正代码或测试后重新提交、复验。'],
  materials:['验收清单与测试映射','问题单与复现步骤'],hints:['先看测试有没有运行，再看断言失败的位置和实际值。','不要删掉失败断言来获得绿色结果；检查它是否表达了已确认的需求。'],
  bad:'全部显示绿色，所以系统没有任何缺陷。',good:'本提交的展示、权限和状态测试通过；这支持已列场景，尚不能证明真实使用效果或未覆盖场景。',
  checks:['知道验证对应哪个提交','能解释一个失败及其定位方法','能指出尚未覆盖的风险'],reflection:'如果需求变了，为什么之前通过的测试结果可能不能继续使用？'
 },
 'runtime-outcome':{
  question:'代码正确之后，用户遇到的问题真的减少了吗？',minutes:'15–25 分钟',
  concept:'工程验证与使用效果是两种证据。指标比较需要相同口径、样本与观察条件。',deliverable:'指标定义、前后结果、证据限制和下一步决策。',
  steps:['通过验证后，回放同一批工单并保存运行证据。','比较前后联系时间可见数、越权读取数和终态承诺数。','解释模拟结果不能证明真实催办减少，再核对效果评估草稿。'],
  ownSteps:['选择一个直接对应用户问题的指标，并定义口径、观察周期和数据来源。','保存变更前后同口径结果；不足时明确选择继续观察。','同时查看副作用指标，基于证据选择结束、观察、调整或回退到上一版本。'],
  materials:['效果评估口径与后续观察','12 条模拟工单与字段样本'],hints:['指标要反映问题改善，例如重复询问率，而不只是新增页面数量。','明确分母、时间段和数据来源；模拟回放只证明模拟场景内的变化。'],
  bad:'测试通过，所以居民满意度提高了。',good:'同批模拟工单的联系时间展示改善；真实催办率仍需按相同口径观察，暂不声称满意度提高。',
  checks:['指标有口径和来源','区分测试结果与实际效果','下一步决策与证据强度一致'],reflection:'样本量不足或观察时间太短时，你为什么可能选择继续观察？'
 },
 'next-change':{
  question:'换一个问题，不看参考答案，你能独立完成吗？',minutes:'20–30 分钟',
  concept:'复盘要解释决策如何被证据改变；迁移练习检验能否把方法用到新情境。',deliverable:'一条完整证据链、一个判断修正，以及下一轮独立计划。',
  steps:['串联访谈、需求、修改、测试和回放，指出每个结论的依据。','回顾一次预测不符，解释如何修改自己的判断。','独立调查“预计时间已过仍未联系”的新问题，先写证据需求与验收标准。'],
  ownSteps:['整理本轮“问题 → 需求 → 设计 → 修改 → 测试 → 效果”证据链。','记录一个有效决策、一个错误假设和下轮改进。','选择相似但不同的问题，独立制定收集证据、实现和验证计划。'],
  materials:['下一轮变更请求'],hints:['不要只写“我学会了”，请引用一项实际成果解释你会怎样判断。','下一轮先调查，不把案例中的答案直接套到新问题上。'],
  bad:'我完成了所有按钮，已经掌握软件工程。',good:'我能用访谈与测试区分展示缺陷和履约问题；下一轮先调查超时联系，再决定提醒机制是否必要。',
  checks:['能说明完整证据链','能解释一次判断修正','已制定不同问题的独立练习计划'],reflection:'如果没有本案例草稿，你最不确定哪一步？下一次如何补足？'
 }
}

export function reflectionFeedback(attempt:string,evidence:string,reflection:string):string[]{
 const feedback:string[]=[]
 if(!attempt.trim())feedback.push('先写自己的判断或操作预测，再查看提示。')
 if(/提升体验|更加友好|功能齐全|提高效率/.test(attempt)&&!/[0-9]|条件|当|如果|显示|不得|应/.test(attempt))feedback.push('目标仍较笼统，请补充条件、操作和可观察结果。')
 if(!evidence.trim())feedback.push('补充材料名称、原文或测试的预期与实际结果，让判断有依据。')
 if(!reflection.trim())feedback.push('解释结果为何符合或不符合预测，并写一个尚未确定的问题。')
 return feedback.length?feedback:['已记录判断、依据和反思。请按自查标准核对内容；系统不自动判定答案正确或已经掌握。']
}

export function gradeLearningRecord(stage:string,attempt:string,evidence:string,reflection:string,checked:number,totalChecks:number):LearningGrade{
 const guide=caseGuidance[stage]||caseGuidance['project-context']
 const combined=`${attempt} ${evidence} ${reflection}`
 const matches=(terms:string[])=>terms.filter(term=>combined.includes(term)).length
 const dimensions:LearningGrade['dimensions']=[]
 const evidenceHits=matches(guide.evidenceTerms)
 const evidenceScore=!evidence.trim()?0:Math.min(25,8+(evidence.length>=20?5:0)+Math.min(12,evidenceHits*4))
 dimensions.push({name:'证据一致性',score:evidenceScore,comment:evidenceScore>=20?'回答使用了本阶段可核对的材料证据。':`目前只匹配到 ${evidenceHits} 个案例证据点，请注明材料及其支持的判断。`})
 const reasonHits=matches(guide.reasonTerms)
 const reasonScore=!attempt.trim()||!reflection.trim()?0:Math.min(25,8+(attempt.length+reflection.length>=45?5:0)+Math.min(12,reasonHits*4))
 dimensions.push({name:'推理完整性',score:reasonScore,comment:reasonScore>=20?'说明了证据、判断和下一步之间的关系。':'不要只写结论，请说明证据为什么支持判断以及仍有哪些未知。'})
 const scopeHits=matches(guide.scopeTerms)
 const scopeScore=!attempt.trim()?0:Math.min(25,8+Math.min(17,scopeHits*5))
 dimensions.push({name:'范围控制',score:scopeScore,comment:scopeScore>=20?'回答覆盖了本阶段边界和限制。':'补充本轮包含、不包含或尚未确认的范围。'})
 const testHits=matches(guide.testTerms)
 const testScore=!attempt.trim()?0:Math.min(25,8+Math.min(17,testHits*5))
 dimensions.push({name:'可验证性',score:testScore,comment:testScore>=20?'判断包含可观察或可复验的内容。':'把抽象判断改成包含条件、操作和可观察结果的表述。'})
 const score=dimensions.reduce((sum,item)=>sum+item.score,0)
 const level=score>=85?'优秀':score>=70?'达到要求':score>=55?'基本完成':'需要修改'
 const weakest=[...dimensions].sort((a,b)=>a.score-b.score)[0]
 const unchecked=Math.max(0,totalChecks-checked)
 const next=unchecked?`${weakest.comment} 完成后再核对剩余 ${unchecked} 项自查。`:weakest.score===25?'记录完整。可进入下一阶段，并保留一个待验证问题。':weakest.comment
 return{score,level,dimensions,next,sourceHint:guide.sourceHint,referencePoints:guide.referencePoints}
}
