"""Round-specific teaching text; samples describe an answer structure, never observed passes."""

STAGE_NAMES=dict(zip(['project-context','problem-evidence','specification','engineering-intent','software-change','verification','runtime-outcome','next-change'],['项目理解','问题与证据','需求与原型','工程设计','代码变更','验证与复验','运行评估','过程复盘']))

STAGE_STEPS = {
    'project-context': [
        ['说明主要角色及上一轮已经具备的能力。','写清本轮目标、范围与明确不处理的事项。','指出仍需材料或实际操作确认的未知内容。'],
        ['注明任务书、交接或角色约定的名称和位置。','摘出与本轮范围直接对应的可核对事实。','说明材料支持了什么，哪些仍只是设想。'],
        ['指出最影响本轮边界的未知内容。','说明准备查阅或操作核对的方法。','写明何种结果会使你修改当前理解。']],
    'problem-evidence': [
        ['写出可复现条件和实际观察到的结果。','写出期望结果及本轮业务依据。','说明实际与期望的差距，把原因保留为待验证假设。'],
        ['注明问题单、日志、访谈或测试场景的位置。','记录其中可直接核对的原文、数值或测试结果。','说明证据支持的是问题事实还是原因假设。'],
        ['指出尚未证实的关键原因假设。','说明如何对照数据、接口或页面验证。','写明哪种结果会推翻或改变当前问题判断。']],
    'specification': [
        ['将本轮问题写成角色、条件、动作和可观察结果。','列出正常、越权及无效状态下的预期。','区分继承规则、本轮新增与后续积压。'],
        ['定位业务规则、需求材料或当前草稿体验记录。','说明每条需求对应的规则和观察。','把体验中的差异对应到需要修订或保留的需求。'],
        ['指出尚不确定的需求或取舍。','说明下一次体验如何检查该条件。','写明什么观察会触发需求修订。']],
    'engineering-intent': [
        ['把本轮需求对应到允许修改的模块。','列出须保护的角色、状态、旧数据和继承行为。','说明本轮新增验收与前轮回归怎样分别验证。'],
        ['定位模块边界、验收材料和已确认需求。','说明每个修改位置与需求、测试之间的对应。','核对执行命令和运行指标是否属于本轮合同。'],
        ['指出最可能影响继承行为的设计风险。','说明用哪些断言或操作验证风险。','写明何种失败需要调整设计而非放开保护。']],
    'software-change': [
        ['说明本轮代码差异实现了哪条正式需求。','指出保持未变的接口和保护行为。','记录实际提交以及仍未实现的部分。'],
        ['引用代码文件、差异位置和实际提交。','解释关键变化怎样对应工程意图。','区分模型建议、人工修改与真正保存的实现。'],
        ['指出尚未证明的实现行为。','说明准备执行的测试或业务场景。','写明失败后如何修改、重新提交并复验。']],
    'verification': [
        ['注明测试对应的固定提交和执行环境。','逐项区分通过、失败、未运行和未知。','说明本轮新增与继承回归的覆盖及缺口。'],
        ['定位执行命令、断言和实际输出。','对照预期与实际解释至少一项检查。','说明结果支持的结论及不能证明的内容。'],
        ['指出当前失败或尚未覆盖的场景。','说明修订代码和重新验证的方法。','写明哪些新结果会改变当前验收结论。']],
    'runtime-outcome': [
        ['说明运行代码版本、输入场景和指标口径。','对照本轮目标判断实际结果。','区分受控运行结论与真实用户长期效果。'],
        ['引用实际运行记录、指标来源和保存恢复证据。','说明每条记录支持的本轮目标。','标出模拟材料、执行事实及观察限制。'],
        ['指出证据不足或目标尚未达到的部分。','说明继续观察、调整或回退的条件。','写明哪种新证据会改变下一步决策。']],
    'next-change': [
        ['概括本轮新增成果和继承能力。','核对提交、验证、运行和人工确认是否齐全。','区分阻断项、范围外积压与观察限制。'],
        ['引用本轮固定提交和实际验收记录。','把成果逐项对应到原问题和正式需求。','说明结束结论能证明什么、不能证明什么。'],
        ['列出后续问题和继续观察的事项。','说明优先级、所需新材料及验证方法。','写明为何它属于后续工作或必须阻止本轮结束。']],
}

REFLECTIONS = {
    'project-context':'哪个未知内容会改变本轮范围或项目理解？',
    'problem-evidence':'哪条新证据会让你改变当前的问题或原因判断？',
    'specification':'哪种角色体验结果会要求你修订本轮需求？',
    'engineering-intent':'哪些失败会要求你调整设计和验证方法？',
    'software-change':'哪些实现行为尚未验证，准备怎样修订与复验？',
    'verification':'当前结果还缺哪些证据，什么情况下需要重新验收？',
    'runtime-outcome':'什么新运行证据会改变继续观察、调整或结束的决定？',
    'next-change':'哪些事项进入后续计划，哪些事项必须阻止本轮结束？',
}

def notebook(number, stage, info, question, material_titles, case_sample=None):
    steps=[[text.replace('上一轮','初始脚手架') if number==1 else text for text in part] for part in STAGE_STEPS[stage]]
    focus='、'.join(info['focus'])
    from intentflow_core.learning_samples import sample_for, structured_example
    sample=case_sample or sample_for(number,stage,info.get('option_id','A'))
    return {'sections':[
        {'id':'attempt','title':'问题一：我的判断','question':question,'steps':steps[0],'placeholder':'按上面的三个小步骤组织答案。'},
        {'id':'evidence','title':'问题二：证据与判断的对应关系','question':f'第{number}轮哪些材料或操作结果支持你的判断？它们分别说明了什么？','steps':steps[1],'placeholder':'材料或操作结果 → 可核对事实 → 支持的判断。'},
        {'id':'reflection','title':'问题三：反思与下一步','question':REFLECTIONS[stage],'steps':steps[2],'placeholder':'未知内容 → 验证方法 → 可能改变判断的结果。'}],
        'sample':sample,'structured_example':None if case_sample else structured_example(number, stage, info.get('option_id','A')),
        'sample_notice':f'以下是第{number}轮 · {STAGE_NAMES[stage]}的独立教学样例，不代表验收结果，也不会填入你的答案。具体事实须来自自己的材料与执行。',
        'self_checks':[
            {'id':f'r{number}:{stage}:evidence','label':'每个关键判断能对应具体证据','help':f'对照第{number}轮材料或当前执行记录，标明来源、位置和支持关系。'},
            {'id':f'r{number}:{stage}:scope','label':f'区分继承能力与本轮新增：{focus}','help':info['task']+'；先前能力需要保留，不作为本轮重新实现的目标。'},
            {'id':f'r{number}:{stage}:limits','label':'未验证的内容已标为假设或限制','help':steps[2][0]+'不要把样例、模型判断或未执行检查写成已经通过。'}]}
