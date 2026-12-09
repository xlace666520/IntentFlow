"""Read-only material access for unlocked teaching rounds."""
from fastapi import APIRouter, HTTPException, Query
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

    @app.get('/api/projects/{pid}/timeline/materials/{material_id}')
    def timeline_material(pid: str, material_id: str):
        from intentflow_core.evidence_protocol import normalized_lines
        with factory() as session:
            project = Service(session,data_root,root).project(pid)
            item = session.get(Artifact,material_id)
            if not item or item.project_id!=pid or item.kind!='Evidence':
                raise HTTPException(404,'本项目没有这份原始材料')
            if teaching.is_teaching_case(project):
                number = item.data.get('teaching_round')
                released = session.get(TeachingRound,(pid,number)) if type(number) is int else None
                if not released or released.status=='LOCKED':
                    raise HTTPException(404,'原材料所在教学轮次尚未开放或未登记')
            return {'title':item.title,'lines':normalized_lines(str(item.data.get('content','')))[1]}

    @app.get('/api/projects/{pid}/timeline/sources/{node_id}')
    def timeline_source(pid: str, node_id: str):
        with factory() as session:
            detail = learning_timeline.source_detail(Service(session, data_root, root), pid, node_id)
            if detail is None:
                raise HTTPException(404, '本项目没有这条可查看的历史来源')
            return detail
