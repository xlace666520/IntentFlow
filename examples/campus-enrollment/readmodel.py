"""Read-only views to implement in the later rounds."""


def student_status_view(state, viewer, target_student, activity_id):
    raise NotImplementedError("第 2 轮实现本人报名状态查询")


def organizer_summary_view(state, actor, activity_id):
    raise NotImplementedError("第 2 轮实现组织者活动概览")


def organizer_promotion_view(state, actor, activity_id):
    raise NotImplementedError("第 3 轮选择方案 Q 后实现递补日志查询")
