// Guidance accepts field metadata only. Candidate values and student answers
// belong to their separate, deliberately opened interfaces.
export function writingGuide(key:string, schema:{type?:string;items?:{type?:string}}) {
 const evidence={structure:'【来源及位置】→【可核对事实】→【支持或限制的判断】',check:'引用的是直接可核对的事实，还是尚未验证的原因推测？'}
 if(/evidence|basis|observed|actual|expected/.test(key))return evidence
 if(key==='allowed_scope'||key==='protected_scope')return {structure:'【需求或保护行为】→【对应位置及理由】→【与边界的核对】',check:'范围是否来自本轮约定？是否存在允许与保护相冲突的条目？'}
 if(/_tests$/.test(key))return {structure:'【需要检查的行为】→【断言与命令的对应】→【执行证据待核对】',check:'命令是否来自本轮约定？是否区分新增验收、保护行为和不变量？'}
 if(key==='field_target')return {structure:'【指标含义与口径】→【目标依据】→【实际值的取得方法】',check:'是否把设计目标误写成了已经测得的实际结果？'}
 if(/unknown|question/.test(key))return {structure:'【尚未知的内容】→【验证方法】→【改变判断的条件】',check:'这个问题可以通过哪项材料或操作进一步核对？'}
 if(schema.items?.type==='array')return {structure:'【检查目的】→【参数数组的组织方式】→【执行结果待验证】',check:'每行是否为一条参数数组？尚未运行的检查是否保持待验证？'}
 if(schema.type==='array')return {structure:'【逐条事实或规则】→【各项依据】→【范围与例外】',check:'每一条是否有依据，是否区分本轮新增、继承能力和未知内容？'}
 return {structure:'【材料事实】→【你的判断及理由】→【限制与待确认事项】',check:'判断能否追溯到材料？没有依据的内容是否标为待确认？'}
}

export function contractReadingHint(key:string):string|undefined {
 return ({
  allowed_scope:'先查阅本轮工程设计与验收材料，找到允许修改的范围，再对照需求说明选择位置的理由。',
  protected_scope:'先查阅本轮工程设计与验收材料，定位须保持不变的范围，再检查它与允许修改范围是否冲突。',
  preservation_tests:'从本轮工程设计与验收材料定位保护行为测试，核对每项检查保护什么，以及执行证据应来自哪里。',
  acceptance_tests:'从本轮工程设计与验收材料定位验收测试，区分本轮新增检查与已释放的前轮回归。',
  invariant_tests:'从本轮工程设计与验收材料定位不变量测试，核对始终须成立的条件及其断言。',
  field_target:'从本轮工程设计与验收材料核对指标名称、口径及取值来源，将目标与尚待取得的实际值分开。',
 } as Record<string,string>)[key]
}
