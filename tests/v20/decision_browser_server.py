"""Disposable UI fixture, never installed in the application's normal routes."""
from pathlib import Path
import os
from sqlalchemy.orm import sessionmaker
from apps.api.main import create_app,ROOT
from intentflow_core.models import TeachingRound,Project
from intentflow_core.service import Service
from intentflow_core import teaching
from tests.v20.test_property_case import implement
from adapters.git import commit

DATA=Path(os.environ['INTENTFLOW_DECISION_QA_DATA']).resolve()
app=create_app(data_root=DATA)
factory=sessionmaker(app.state.engine,expire_on_commit=False)

@app.post('/__test/third-round')
def seed():
    from intentflow_core.property_teaching import create_property
    with factory.begin() as s:
        svc=Service(s,DATA,ROOT);p=create_property(svc,'第三轮界面夹具')
        # Isolated setup at the same public third-round contract; complete lifecycle
        # is independently verified through normal API and browser paths.
        repo=Path(p.repository)
        for n in (1,2):implement(repo,n)
        p.details={**p.details,'teaching_round':3,'base_commit':commit(repo,'HEAD'),
            'agile':{**p.details['agile'],'current_iteration':3}}
        for n in (1,2):s.get(TeachingRound,(p.id,n)).status='COMPLETED'
        s.get(TeachingRound,(p.id,3)).status='ACTIVE'
        teaching.load_materials(svc,p.id,3)
        return {'id':p.id}

# The normal application has a final static UI mount; register this test route
# before that fallback so it is reachable only in this disposable fixture.
app.router.routes.insert(0,app.router.routes.pop())
