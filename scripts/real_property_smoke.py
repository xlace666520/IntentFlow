"""Run the first property iteration against a real model in temporary local data.

The API key is entered with no echo, never logged or saved in this repository.
Formal reviews use the bundled case reference as a repeatable test oracle; a
recorded demonstration must instead show the presenter's own review.
"""

import getpass
import tempfile
from contextlib import ExitStack
from pathlib import Path

from fastapi.testclient import TestClient

from apps.api.main import create_app
from intentflow_core.property_case import reference_draft
from skill_runtime import load


MODEL = "glm-4-flash-250414"
REQUEST = (
    "居民反馈：维修人员已填写预计联系时间，但报修详情没有显示。"
    "请分析原因，提出可验证的修复方案，并保留权限和工单状态规则。"
)


def checked(response, label):
    if not 200 <= response.status_code < 300:
        try:
            detail = response.json().get("detail", "请求失败")
        except ValueError:
            detail = "请求失败"
        raise RuntimeError(f"{label}: HTTP {response.status_code}: {detail}")
    return response.json()


def main():
    key = getpass.getpass("智谱通用 API Key（输入不回显）: ").strip()
    if not key:
        raise RuntimeError("未输入密钥")
    with tempfile.TemporaryDirectory(prefix="intentflow-real-property-") as temp:
        root = Path(temp)
        app = create_app("sqlite:///" + (root / "db.sqlite").as_posix(), root / "data")
        with ExitStack() as stack:
            stack.callback(app.state.engine.dispose)
            client = stack.enter_context(TestClient(app))
            connection = checked(client.post("/api/ai/test", json={
                "provider": "bigmodel", "model": MODEL, "api_key": key,
            }), "连接测试")
            print(f"连接成功：{connection['provider']} / {connection['model']}", flush=True)
            project = checked(client.post("/api/projects", json={
                "name": "物业真实模型隔离联调", "description": REQUEST, "mode": "property",
                "ai_enabled": True, "ai_provider": "bigmodel", "ai_model": MODEL, "api_key": key,
            }), "创建项目")
            pid = project["id"]
            base = f"/api/projects/{pid}"
            del key

            def model_review(step):
                run = checked(client.post(f"{base}/workflow/{step}/runs", json={"mode": "llm"}), step)
                assert run["mode"] == "llm" and run["status"] == "DRAFT"
                skill_id = run["skill_id"]
                confirmed = reference_draft(skill_id, None, None)
                checked(client.post(f"{base}/runs/{run['id']}/review", json={
                    "decision": "accept", "output": confirmed,
                    "checklist": [True] * len(load(skill_id)["checklist"]),
                }), f"确认 {step}")
                print(f"{step}：真实模型候选通过结构校验，案例参考已作为测试确认", flush=True)

            model_review("project-context")
            baseline = checked(client.post(f"{base}/property/baseline-check", json={"confirmed": True}), "初始版本测试")
            assert baseline["content"]["exit_code"] != 0
            model_review("problem-evidence")
            model_review("specification")

            artifacts = checked(client.get(f"{base}/artifacts"), "读取正式产物")
            spec = next(item for item in reversed(artifacts) if item["kind"] == "Specification")
            session = checked(client.post(f"{base}/property/prototypes", json={"specification_id": spec["id"]}), "开始角色原型")
            actions = [
                {"actor": "resident-a", "event": "submit", "title": "厨房漏水", "location": "青禾 1 栋 301"},
                {"actor": "dispatcher", "event": "accept", "ticket_id": "BX-001"},
                {"actor": "dispatcher", "event": "assign", "ticket_id": "BX-001", "assignee": "worker-a"},
                {"actor": "worker-a", "event": "set_contact", "ticket_id": "BX-001", "at": 540, "contact_at": 630},
                {"actor": "resident-a", "event": "view", "ticket_id": "BX-001"},
            ]
            for action in actions:
                event = checked(client.post(f"{base}/property/prototypes/{session['id']}/actions", json=action), "角色原型操作")
                assert event["accepted"] is True
            checked(client.post(f"{base}/property/decisions", json={
                "specification_id": spec["id"], "option": "display",
                "reason": "复用已填写时间，保留权限与原有状态规则。",
            }), "保存方案讨论")
            print("角色原型与方案讨论：通过", flush=True)

            model_review("engineering-intent")
            artifacts = checked(client.get(f"{base}/artifacts"), "读取工程意图")
            intent = next(item for item in reversed(artifacts) if item["kind"] == "EngineeringIntent")
            change = checked(client.post(f"{base}/changes", json={"intent_id": intent["id"]}), "记录修改前版本")
            applied = checked(client.post(f"{base}/property/apply-fix", json={"confirmed": True}), "应用已审阅参考修改")
            verification = checked(client.post(f"{base}/changes/{change['id']}/verify", json={
                "final_commit": applied["commit"], "execute_tests": True,
            }), "确定性验证")
            assert verification["data"]["status"] == "PASS"
            replay = checked(client.post(f"{base}/property/replay", json={"confirmed": True}), "同批工单回放")
            assert replay["data"]["metrics"]["contact_visible"] == 6
            print("工程验证：通过；模拟工单正确显示联系时间 0 → 6", flush=True)

            model_review("runtime-outcome")
            suggestions = checked(client.get(f"{base}/suggestions"), "读取建议记录")
            artifacts = checked(client.get(f"{base}/artifacts"), "读取评估结果")
            assert len(suggestions) == 5
            assert all(item["status"] in {"ACCEPTED", "EDITED"} for item in suggestions)
            assert any(item["kind"] == "EngineeringEvaluation" for item in artifacts)
            print("第一轮完成：5 次真实模型调用、5 次确认、验证、回放与效果评估均通过", flush=True)
    print("隔离测试数据已清理；演示请在 IntentFlow 页面新建项目。", flush=True)


if __name__ == "__main__":
    main()
