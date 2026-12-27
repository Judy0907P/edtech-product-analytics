"""Repeatable, single-learner examples. No database connection or real-time clock."""
from datetime import datetime, timezone
from random import Random
from uuid import NAMESPACE_URL, uuid5

SCENARIOS = {
    'complete': 'First visit and answer revision',
    'abandon': 'Leave before submission',
    'return': 'Return seven days later',
    'review': 'Review a mistake and retry',
    'media': 'Interrupt a video and try listening',
    'commerce': 'Redeem a coupon, buy and refund',
    'full': 'Complete journey across two visits',
}


def generate(scenario, seed, start_ms):
    rng = Random(seed)
    clock = start_ms
    rows = []
    visit = 1
    attempt = None
    namespace = uuid5(NAMESPACE_URL, f'pace/synthetic/v1/{scenario}/{seed}/{start_ms}')

    def key(label):
        return str(uuid5(namespace, label))

    def emit(kind, item=None, source=None, answer=None, cursor=None, **links):
        nonlocal clock
        seq = len(rows)+1
        session = key(f'visit/{visit}')
        commercial = kind in ('pay','refund','enroll_coupon')
        event = session if kind=='session_start' else key(f'event/{seq}')
        rows.append(dict(timestamp=clock, action_type=kind, item_id=item,
                         cursor_time=cursor, source=source, user_answer=answer,
                         platform=None if commercial else 'web', event_id=event,
                         user_id=str(namespace), session_id=session, attempt_id=attempt,
                         received_at_utc=datetime.fromtimestamp(clock/1000,timezone.utc).isoformat(),
                         origin='synthetic', schema_version=2, seq=seq,
                         retry_of=links.get('retry_of'), refund_of=links.get('refund_of')))
        clock += rng.randint(1000,4500)
        return event

    def bundle(listening=False, wrong=False, retry_of=None):
        nonlocal attempt,clock
        source = 'review' if retry_of else 'sprint'
        if not retry_of:
            emit('mode_selected',source=source)
        item = 'b2' if listening else 'b1'
        attempt = key(f'attempt/{len(rows)}')
        first = len(rows)
        emit('enter',item,source)
        if listening:
            emit('play_audio',item,source,cursor=0)
            clock = rows[-1]['timestamp']+21000
            emit('pause_audio',item,source,cursor=21000)
        elif not retry_of:
            emit('erase_choice','q1',source,'a')
            emit('undo_erase_choice','q1',source,'a')
            emit('respond','q1',source,'a')
        if scenario!='abandon':
            letters = 'dba' if listening else ('cba' if wrong else 'cbd')
            for i,letter in enumerate(letters,4 if listening else 1):
                emit('respond',f'q{i}',source,letter)
            emit('submit',item,source)
        if wrong:
            emit('enter','e3','review')
            emit('quit','e3','review')
        for row in rows[first:]:
            row['retry_of']=retry_of
        previous,attempt=attempt,None
        return previous

    emit('session_start')
    if scenario in ('complete','abandon','return'):
        bundle()
    if scenario in ('review','full'):
        parent=bundle(wrong=True)
        bundle(retry_of=parent)
    if scenario in ('return','full'):
        visit=2
        clock=start_ms+7*86400000
        emit('session_start')
        if scenario=='return':
            bundle()
    if scenario in ('media','full'):
        emit('enter','l1','archive')
        for start,end in [(0,6200),(6200,21000)]:
            emit('play_video','l1','archive',cursor=start)
            clock=rows[-1]['timestamp']+end-start
            emit('pause_video','l1','archive',cursor=end)
        emit('quit','l1','archive')
        bundle(listening=True)
    if scenario in ('commerce','full'):
        emit('enroll_coupon','c29')
        paid=emit('pay','p89')
        emit('refund','p89',refund_of=paid)
    return rows
