"""Journalled path-limited case releases. Never mutate application Git."""
import hashlib, json, os, re, subprocess
from contextlib import contextmanager
from pathlib import Path
from sqlalchemy import event
from sqlalchemy.orm import Session
from adapters.git import git, commit
from intentflow_core.models import EngineeringDraft
from intentflow_core.versioning import VersionConflict

NAMES={'tests/test_option_B.py','tests/test_option_C.py','tests/test_option_M.py','tests/test_option_Q.py','tests/test_round04_events.py'}

def path(root):
    return Path(git(root,'rev-parse','--absolute-git-dir').strip())/'intentflow-decision.json'

def checksum(text):
    return hashlib.sha256(text.encode('utf-8')).hexdigest()

def file_hash(p):
    return hashlib.sha256(p.read_bytes()).hexdigest() if p.exists() else ''

def acquire(root):
    handle=path(root).with_suffix('.lock').open('a+b')
    if handle.tell()==0:handle.write(b'0');handle.flush()
    handle.seek(0)
    try:
        if os.name=='nt':
            import msvcrt
            msvcrt.locking(handle.fileno(),msvcrt.LK_NBLCK,1)
        else:
            import fcntl
            fcntl.flock(handle.fileno(),fcntl.LOCK_EX|fcntl.LOCK_NB)
    except OSError:
        handle.close()
        raise VersionConflict('方案正在发布，请稍后刷新') from None
    return handle

def unlock(handle):
    handle.seek(0)
    if os.name=='nt':
        import msvcrt
        msvcrt.locking(handle.fileno(),msvcrt.LK_UNLCK,1)
    else:
        import fcntl
        fcntl.flock(handle.fileno(),fcntl.LOCK_UN)
    handle.close()

def write(record):
    target=path(record['root']);temp=target.with_suffix('.tmp')
    temp.write_text(json.dumps(record,ensure_ascii=False),encoding='utf-8');temp.replace(target)

@contextmanager
def index_guard(root,revision,adopt=False):
    if not re.fullmatch(r'[a-f0-9-]{36}',revision):raise VersionConflict('方案日志编号无效')
    lock=path(root).parent/'index.lock';marker=('IntentFlow decision '+revision).encode()
    if not (adopt and lock.exists() and lock.read_bytes()==marker):
        try:
            with lock.open('xb') as stream:stream.write(marker)
        except FileExistsError:raise VersionConflict('Git正在处理其他操作，请稍后应用方案') from None
    try:yield
    finally:
        if lock.exists() and lock.read_bytes()==marker:lock.unlink()

def run_index(root,index,*args,input_text=None):
    result=subprocess.run(['git','--no-optional-locks',*args],cwd=root,
        env={**os.environ,'GIT_INDEX_FILE':str(index)},input=input_text,
        capture_output=True,text=True,encoding='utf-8',timeout=30)
    if result.returncode:raise VersionConflict(result.stderr.strip() or '方案专属Git操作失败')
    return result.stdout.strip()

def build_index(root,record,changes):
    index=path(root).parent/f"intentflow-decision-{record['revision_id']}.index"
    index.unlink(missing_ok=True)
    Path(str(index)+'.lock').unlink(missing_ok=True)
    run_index(root,index,'read-tree',record['parent'])
    for name,value in changes.items():
        if value['after'] is None:run_index(root,index,'update-index','--force-remove','--',name)
        else:
            blob=run_index(root,index,'hash-object','-w','--stdin',input_text=value['after'])
            run_index(root,index,'update-index','--add','--cacheinfo',f'100644,{blob},{name}')
    return index

def publish(session,root,revision_id,previous,files,expected_head,*,message=None):
    handle=acquire(root);session.info.setdefault('decision_locks',[]).append(handle)
    if path(root).exists():raise VersionConflict('存在未完成的方案发布，请先恢复')
    record={'root':str(root),'revision_id':revision_id,'parent':expected_head,
        'branch':git(root,'symbolic-ref','HEAD').strip(),'released':'','files':{},
        'message':message or f'增加联系安排方案资源 {revision_id}','phase':'CHECKING',
        'old_index_hash':'','new_index_hash':''}
    write(record);session.info.setdefault('decision_releases',[]).append(record)
    with index_guard(root,revision_id):
        if commit(root,'HEAD')!=expected_head or git(root,'status','--porcelain').strip():
            raise VersionConflict('发布前代码或暂存区已变化，请重新预览')
        names=set(previous)|set(files)
        if not names<=NAMES:raise ValueError('方案资源未登记')
        changes={}
        for name in names:
            p=root/name
            if p.is_symlink() or p.resolve()!=p.absolute():raise VersionConflict('专属资源路径不能经过链接')
            old=p.read_text(encoding='utf-8') if p.exists() else None
            if name in previous:
                if old is None or checksum(old)!=previous[name]:raise VersionConflict('已发布资源已变化')
            elif old is not None:raise VersionConflict('资源路径已被占用')
            if old!=files.get(name):changes[name]={'before':old,'after':files.get(name)}
        record.update(files=changes,phase='PREPARED',old_index_hash=file_hash(path(root).parent/'index'))
        write(record)
        if not changes:
            record.update(released=expected_head,phase='PUBLISHED');write(record);return expected_head
        private=build_index(root,record,changes)
        try:
            tree=run_index(root,private,'write-tree')
            released=run_index(root,private,'-c','user.name=IntentFlow Teaching','-c','user.email=teaching@intentflow.invalid',
                'commit-tree',tree,'-p',expected_head,'-m',record['message'])
            record.update(released=released,new_index_hash=file_hash(private),phase='REF_PENDING');write(record)
            for name,value in changes.items():
                p=root/name
                if value['after'] is None:p.unlink()
                else:p.parent.mkdir(parents=True,exist_ok=True);p.write_text(value['after'],encoding='utf-8')
            for name,value in changes.items():
                p=root/name;actual=p.read_text(encoding='utf-8') if p.exists() else None
                if actual!=value['after']:raise VersionConflict('资源写入期间发生外部修改，已保留日志')
            git(root,'update-ref',record['branch'],released,expected_head)
            os.replace(private,path(root).parent/'index')
            record['phase']='PUBLISHED';write(record)
            return released
        finally:private.unlink(missing_ok=True)

def restore(record):
    root=Path(record['root']);names=set(record['files']);released=record['released']
    if record.get('phase')=='CHECKING':
        lock=path(root).parent/'index.lock';marker=('IntentFlow decision '+record['revision_id']).encode()
        if lock.exists() and lock.read_bytes()==marker:lock.unlink()
        path(root).unlink(missing_ok=True)
        return True
    if not names<=NAMES or git(root,'symbolic-ref','HEAD').strip()!=record['branch']:return False
    with index_guard(root,record['revision_id'],adopt=True):
        head=commit(root,'HEAD');phase=record.get('phase','PUBLISHED')
        if head not in {record['parent'],released or record['parent']}:return False
        if head==record['parent'] and released and released!=head and phase=='PUBLISHED':return False
        dirty=git(root,'status','--porcelain','--untracked-files=all').splitlines()
        if any(line[3:] not in names for line in dirty):return False
        actual_index=file_hash(path(root).parent/'index')
        if actual_index not in {record['old_index_hash'],record.get('new_index_hash',''),record.get('restore_index_hash','')}:return False
        for name,value in record['files'].items():
            p=root/name
            if p.is_symlink() or p.resolve()!=p.absolute():return False
            actual=p.read_text(encoding='utf-8') if p.exists() else None
            if actual not in (value['before'],value['after']):return False
        record['phase']='RESTORING';write(record)
        private=build_index(root,record,{})
        record['restore_index_hash']=file_hash(private);write(record)
        try:
            if head!=record['parent']:git(root,'update-ref',record['branch'],record['parent'],head)
            os.replace(private,path(root).parent/'index')
            for name,value in record['files'].items():
                p=root/name
                if value['before'] is None:p.unlink(missing_ok=True)
                else:p.write_text(value['before'],encoding='utf-8')
            path(root).unlink(missing_ok=True)
            return True
        finally:private.unlink(missing_ok=True)

@event.listens_for(Session,'after_commit')
def finish(session):
    try:
        for record in session.info.pop('decision_releases',[]):path(record['root']).unlink(missing_ok=True)
    finally:
        for handle in session.info.pop('decision_locks',[]):unlock(handle)

@event.listens_for(Session,'after_rollback')
def rollback(session):
    try:
        for record in session.info.pop('decision_releases',[]):restore(record)
    finally:
        for handle in session.info.pop('decision_locks',[]):unlock(handle)

def recover(session,root,pid):
    if session.info.get('decision_releases'):return
    target=path(root)
    if not target.exists():return
    handle=acquire(root)
    try:
        if not target.exists():return
        record=json.loads(target.read_text(encoding='utf-8'))
        if Path(record['root']).resolve()!=root.resolve():raise VersionConflict('方案日志与项目仓库不一致')
        row=session.get(EngineeringDraft,record['revision_id'])
        if row and row.project_id==pid and row.kind in {'DECISION_APPLIED','MAINTENANCE_CONTRACT_APPLIED'} and row.status=='READY':
            target.unlink();session.expire_all();return
        if not restore(record):raise VersionConflict('方案发布中断后代码发生变化，已保留全部内容和日志，请人工核对恢复')
    finally:unlock(handle)
