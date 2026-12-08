"""Candidate and promotion entry points for rounds 3 and 4."""


def after_cancellation(activity, at):
    """Round 1 cancellation leaves the seat open until the promotion policy is implemented."""


def join_waitlist(state, actor, activity_id, at):
    raise NotImplementedError("第 3 轮实现候补登记")


def confirm_offer(state, actor, activity_id, at):
    raise NotImplementedError("第 3 轮选择方案 M 后实现本人确认")


def decline_offer(state, actor, activity_id, reason, at):
    raise NotImplementedError("第 3 轮选择方案 M 后实现本人放弃")


def expire_offers(state, actor, activity_id, at):
    raise NotImplementedError("第 3 轮选择方案 M 后实现超时处理")


def auto_promote(state, actor, activity_id, at):
    raise NotImplementedError("第 3 轮选择方案 Q 后实现自动递补")


def adjust_capacity(state, actor, activity_id, new_capacity, reason, at):
    raise NotImplementedError("第 4 轮实现活动容量维护")
