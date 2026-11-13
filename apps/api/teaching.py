"""Read-only material access for unlocked teaching rounds."""
from fastapi import APIRouter
from intentflow_core.service import Service
from intentflow_core import teaching


def install_teaching(app,factory,data_root,root):
    router=APIRouter(prefix='/api/projects/{pid}/teaching')

    @router.get('/materials/{number}')
    def materials(pid:str,number:int):
        with factory.begin() as session:
            svc=Service(session,data_root,root)
            if not teaching.is_teaching_case(svc.project(pid)):
                raise ValueError('此项目未使用分轮教学')
            return teaching.materials(svc,pid,number)

    app.include_router(router)
