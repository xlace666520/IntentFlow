"""Read-only material access for unlocked teaching rounds."""
from fastapi import APIRouter, Query
from intentflow_core.service import Service
from intentflow_core import learning_timeline, teaching
from sqlalchemy import select
from intentflow_core.models import TeachingRound,Artifact,serialize
from intentflow_core.versioning import VersionConflict


def install_teaching(app,factory,data_root,root):
    router=APIRouter(prefix='/api/projects/{pid}/teaching')

    @router.get('/materials/{number}')
    def materials(pid:str,number:int):
        with factory.begin() as session:
            svc=Service(session,data_root,root)
            if not teaching.is_teaching_case(svc.project(pid)):
                raise ValueError('此项目未使用分轮教学')
            return teaching.materials(svc,pid,number)

    @router.get('/rounds/{number}')
    def frozen_round(pid:str,number:int):
        with factory.begin() as session:
            svc=Service(session,data_root,root)
            if not teaching.is_teaching_case(svc.project(pid)):
                raise ValueError('此项目未使用分轮教学')
            item=session.get(TeachingRound,(pid,number))
            if not item or item.status!='COMPLETED':
                raise VersionConflict('只能读取已结束轮次的冻结成果')
            ids=item.snapshot.get('artifact_ids',[])
            artifacts=session.scalars(select(Artifact).where(Artifact.project_id==pid,Artifact.id.in_(ids)).order_by(Artifact.created_at)).all()
            return {'round':serialize(item),'artifacts':[serialize(a) for a in artifacts if a.kind!='Evidence'],
                    'readonly':True}

    app.include_router(router)


    @app.get('/api/projects/{pid}/timeline')
    def timeline(pid: str, round_no: int | None = Query(None, ge=1, le=4),
                 node_kind: learning_timeline.NodeKind | None = None,
                 validity_state: learning_timeline.ValidityState | None = None,
                 cursor: str | None = Query(None, max_length=512),
                 limit: int = Query(50, ge=1, le=200)):
        with factory() as session:
            return learning_timeline.page(Service(session, data_root, root), pid, round_no=round_no,
                                          node_kind=node_kind, validity_state=validity_state, cursor=cursor, limit=limit)
