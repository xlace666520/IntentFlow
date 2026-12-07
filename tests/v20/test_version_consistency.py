"""Application version agreement across release entry points."""
import json
from pathlib import Path

from fastapi.testclient import TestClient

from apps.api.main import create_app
from intentflow_core.release import VERSION


ROOT = Path(__file__).resolve().parents[2]
WEB = ROOT / "apps/web"
PACKAGE_VERSION = json.loads((WEB / "package.json").read_text(encoding="utf-8"))["version"]


def test_backend_and_frontend_package_versions_match():
    assert VERSION == PACKAGE_VERSION
    lockfile = json.loads((WEB / "package-lock.json").read_text(encoding="utf-8"))
    assert lockfile["version"] == lockfile["packages"][""]["version"] == VERSION


def test_health_endpoint_reports_unified_version(tmp_path):
    with TestClient(create_app(data_root=tmp_path)) as client:
        response = client.get("/api/health")
    assert response.status_code == 200
    assert response.json()["version"] == PACKAGE_VERSION


def test_sidebar_and_readme_reference_current_version():
    readme_title = (ROOT / "README.md").read_text(encoding="utf-8").splitlines()[0]
    assert readme_title == f"# IntentFlow {PACKAGE_VERSION}"
    app = (WEB / "src/App.vue").read_text(encoding="utf-8")
    assert "import {version as appVersion} from '../package.json'" in app
    assert "IntentFlow · {{ appVersion }}" in app
