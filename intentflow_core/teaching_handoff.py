"""Recover only a dedicated, unchanged teaching-test release on DB rollback."""
import hashlib
import json
from pathlib import Path
from sqlalchemy import event
from sqlalchemy.orm import Session
from adapters.git import git, commit
from intentflow_core.versioning import VersionConflict


def journal_path(root):
    return Path(git(root, 'rev-parse', '--absolute-git-dir').strip()) / 'intentflow-round-handoff.json'


def begin(session, root, target, old_head):
    path = journal_path(root)
    if path.exists():
        raise VersionConflict('存在未完成的轮次交接，请先核对交接日志与当前代码')
    record = {'root': str(root), 'path': str(target), 'parent': old_head,
              'branch': git(root, 'symbolic-ref', 'HEAD').strip(), 'released': '', 'hash': ''}
    path.write_text(json.dumps(record), encoding='utf-8')
    session.info.setdefault('teaching_handoffs', []).append(record)
    return record


def released(record):
    record['released'] = commit(record['root'], 'HEAD')
    record['hash'] = hashlib.sha256(Path(record['path']).read_bytes()).hexdigest()
    journal_path(record['root']).write_text(json.dumps(record), encoding='utf-8')


def restore(record):
    root, target = Path(record['root']), Path(record['path'])
    path = journal_path(root)
    # Never alter a later user commit, a dirty index, or an edited released file.
    expected = record['released'] or record['parent']
    if commit(root, 'HEAD') != expected:
        return False
    if record['released']:
        if git(root, 'status', '--porcelain').strip():
            return False
        if not target.is_file() or hashlib.sha256(target.read_bytes()).hexdigest() != record['hash']:
            return False
        git(root, 'update-ref', record['branch'], record['parent'], record['released'])
        git(root, 'read-tree', record['parent'])
        target.unlink()
    elif target.exists():
        # Copy/staging failure has no dedicated commit: retain for explicit recovery.
        return False
    path.unlink(missing_ok=True)
    return True


@event.listens_for(Session, 'after_commit')
def finish_committed(session):
    for record in session.info.pop('teaching_handoffs', []):
        journal_path(record['root']).unlink(missing_ok=True)


@event.listens_for(Session, 'after_rollback')
def finish_rollback(session):
    for record in session.info.pop('teaching_handoffs', []):
        restore(record)


def recover(service, pid, root):
    """Resolve a crash journal against the database before accepting another handoff."""
    from intentflow_core.models import TeachingRound
    if service.s.info.get('teaching_handoffs'):
        return
    path = journal_path(root)
    if not path.exists():
        return
    record = json.loads(path.read_text(encoding='utf-8'))
    if Path(record['root']).resolve() != Path(root).resolve():
        raise VersionConflict('交接日志与案例仓库不一致')
    current = int(service.project(pid).details.get('teaching_round', 1))
    row = service.s.get(TeachingRound, (pid, current))
    if row and row.status == 'ACTIVE' and commit(root, 'HEAD') == record['released']:
        path.unlink()
        return
    if not restore(record):
        raise VersionConflict('交接中代码发生变化，已保留日志，需先人工核对后恢复')
