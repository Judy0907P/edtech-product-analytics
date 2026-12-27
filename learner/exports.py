"""Project one learner's ordered event snapshot into traceable local CSVs."""
import csv
from io import StringIO

KT4 = 'timestamp action_type item_id cursor_time source user_answer platform'.split()
KT1 = 'timestamp solving_id question_id user_answer elapsed_time'.split()
NATIVE = KT4 + 'event_id user_id session_id attempt_id received_at_utc origin schema_version seq retry_of refund_of'.split()
KT_ACTIONS = set('enter quit respond submit erase_choice undo_erase_choice play_video pause_video play_audio pause_audio pay refund enroll_coupon'.split())


def csv_text(columns, rows):
    out = StringIO(newline='')
    writer = csv.DictWriter(out,fieldnames=columns,extrasaction='ignore')
    writer.writeheader()
    writer.writerows(rows)
    return out.getvalue()


def snapshot(events, bundles, media):
    """Use insertion order to resolve ties. Keep invalid rows visible in native."""
    seen, sessions, finished = set(),set(),set()
    drafts, kt4, kt1, issues, trace = {},[],[],[],{}
    last_time = None
    solving = 0

    def issue(row, message):
        issues.append(dict(seq=row['seq'],message=message))

    if len({(row['origin'],row['user_id']) for row in events})>1:
        raise ValueError('Expected one learner and one origin per snapshot')
    for row in events:
        seq,stamp,kind,item = (row[k] for k in ('seq','timestamp','action_type','item_id'))
        session,attempt = row['session_id'],row['attempt_id']
        trace[seq] = {'native':len(trace)+1}
        if row['event_id'] in seen:
            issue(row,'Duplicate event ID. Excluded from KT exports.')
            continue
        seen.add(row['event_id'])
        if last_time is not None and stamp<last_time:
            issue(row,'Timestamp moved backward in sequence order.')
        last_time=stamp
        if kind=='session_start':
            sessions.add(session)
            continue
        if session not in sessions:
            issue(row,'Missing session start.')
        if kind=='mode_selected':
            continue
        if kind not in KT_ACTIONS:
            issue(row,'Unmapped action. Native only.')
            continue
        if kind.startswith(('play_','pause_')):
            pos=row['cursor_time']
            if item not in media or type(pos)!=int or not 0<=pos<=media[item][1]:
                issue(row,'Invalid media position. Native only.')
                continue
        kt4.append(row)
        trace[seq]['kt4']=len(kt4)
        if kind=='enter' and item in bundles:
            if not attempt or attempt in drafts or attempt in finished:
                issue(row,'Missing or repeated attempt ID.')
                continue
            drafts[attempt]=(row,{})
        elif kind in ('respond','submit'):
            if attempt not in drafts:
                issue(row,'No open attempt for this action.')
                continue
            entry,answers=drafts[attempt]
            questions=bundles[entry['item_id']]
            if session!=entry['session_id'] or stamp<entry['timestamp']:
                issue(row,'Attempt session or time mismatch.')
                continue
            if kind=='respond':
                if item in questions and row['user_answer'] in ('a','b','c','d'):
                    answers[item]=row
                else:
                    issue(row,'Invalid question or answer.')
                continue
            del drafts[attempt]
            finished.add(attempt)
            if item!=entry['item_id'] or answers.keys()!=questions.keys() or any(
                    answer['timestamp']>stamp for answer in answers.values()):
                issue(row,'Incomplete or inconsistent submission. No KT1 rows.')
                continue
            solving+=1
            trace[seq]['solving_id']=solving
            for q in questions:
                final=answers[q]
                kt1.append(dict(timestamp=stamp,solving_id=solving,question_id=q,
                                user_answer=final['user_answer'],elapsed_time=stamp-entry['timestamp']))
                trace[final['seq']].update(kt1=len(kt1),solving_id=solving)
    for entry,_ in drafts.values():
        issue(entry,'No submission yet. Open or abandoned attempt, excluded from KT1.')
    return dict(events=events,trace=trace,issues=issues,submissions=solving,
                counts=dict(native=len(events),kt4=len(kt4),kt1=len(kt1)),
                files=dict(native=csv_text(NATIVE,events),kt4=csv_text(KT4,kt4),kt1=csv_text(KT1,kt1)))
