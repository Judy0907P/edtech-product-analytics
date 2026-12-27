"""Exercise session isolation in a rollback-only PostgreSQL schema."""
import csv, io
from contextlib import nullcontext
from unittest.mock import patch
from uuid import uuid4
from learner import app

with app.connect() as db:
    with db.transaction(force_rollback=True):
        db.execute('CREATE SCHEMA pace_test')
        db.execute('SET LOCAL search_path TO pace_test')
        db.execute((app.ROOT/'schema.sql').read_text())
        with patch.object(app,'connect',lambda:nullcontext(db)):
            a,b=[app.create(app.Profile(name=name))['user_id'] for name in ['A','B']]
            session=uuid4()
            start=app.Action(user_id=a,session_id=session,event_id=session)
            assert len(app.record(start))==1
            for mode in ['diagnosis','sprint']:
                action=app.Action(user_id=a,session_id=session,event_id=uuid4(),source=mode)
                app.record(action)
                app.record(action)
            events=app.record(start)
            assert list(events[0])[:7]==['timestamp','action_type','item_id','cursor_time','source','user_answer','platform']
            for e in events:
                assert isinstance(e['timestamp'],int) and e['timestamp']==int(e['received_at_utc'].timestamp()*1000)
                assert e['schema_version']==2 and e['platform']=='web'
                assert all(e[k] is None for k in ['item_id','user_answer','cursor_time','attempt_id'])
            assert [e['action_type'] for e in events]==['mode_selected','mode_selected','session_start']
            assert [e['source'] for e in events]==['sprint','diagnosis',None]
            try:
                app.record(start.model_copy(update={'user_id':b}))
            except app.HTTPException as error:
                assert error.status_code==409
            else:
                raise AssertionError('cross-user session allowed')
            other=uuid4()
            assert len(app.record(app.Action(user_id=b,session_id=other,event_id=other)))==1
            # One attempt, four selections, three final answers.
            attempt=uuid4()
            def action_for(kind,item='b1',answer=None):
                return app.Practice(user_id=a,session_id=session,attempt_id=attempt,
                                    event_id=uuid4(),action_type=kind,item_id=item,user_answer=answer)

            def rejected(request,status=409):
                try:
                    app.practice(request)
                except app.HTTPException as error:
                    assert error.status_code==status
                else:
                    raise AssertionError('Invalid action accepted')

            rejected(action_for('submit'))
            app.practice(action_for('enter'))
            app.practice(action_for('enter'))
            rejected(action_for('enter','e1'))
            assert 'correct_answer' not in app.resume(attempt,a,session)['questions'][0]
            rejected(action_for('respond','q4','b'),422)
            rejected(action_for('respond','q1','a').model_copy(update={'user_id':b}))
            first=action_for('respond','q1','a')
            app.practice(first)
            rejected(action_for('submit'))
            app.practice(action_for('respond','q1','c'))
            app.practice(first)
            assert app.resume(attempt,a,session)['attempt']['answers']=={'q1':'c'}
            app.practice(action_for('respond','q2','b'))
            app.practice(action_for('respond','q3','a'))
            submit=action_for('submit')
            app.practice(submit)
            app.practice(submit)
            result=app.practice(action_for('submit'))
            assert result['attempt']['score']==2
            rejected(action_for('respond','q3','d'))
            events=[e for e in reversed(result['events']) if e['attempt_id']==attempt]
            assert [(e['action_type'],e['item_id'],e['user_answer']) for e in events]==[
                ('enter','b1',None),('respond','q1','a'),('respond','q1','c'),
                ('respond','q2','b'),('respond','q3','a'),('submit','b1',None)]
            assert all(e['source']=='sprint' and e['cursor_time'] is None and
                       e['user_id']==a and e['platform']=='web' for e in events)
            assert [q['correct'] for q in result['questions']]==[True,True,False]
            assert result['questions'][2]['correct_answer']=='d'
            rejected(action_for('quit','e3'))
            visit=action_for('enter','e3')
            app.practice(visit)
            assert '9:15' in app.practice(visit)['questions'][2]['explanation']
            rejected(action_for('quit','e2'))
            app.practice(action_for('quit','e3'))
            app.practice(action_for('enter','e3'))
            app.practice(action_for('quit','e3'))
            parent=attempt
            attempt=uuid4()
            rejected(action_for('enter').model_copy(update={'retry_of':uuid4()}))
            retry=action_for('enter').model_copy(update={'retry_of':parent})
            assert app.practice(retry)['attempt']['answers']=={}
            for item,answer in [('q1','c'),('q2','b'),('q3','d')]:
                app.practice(action_for('respond',item,answer))
            result=app.practice(action_for('submit'))
            assert result['attempt']['score']==3 and result['attempt']['retry_of']==parent
            assert app.resume(parent,a,session)['attempt']['score']==2
            review=[e for e in reversed(result['events']) if e['source']=='review']
            assert [e['action_type'] for e in review]==['enter','quit']*2+['enter','respond','respond','respond','submit']
            assert all(e['attempt_id']==parent and e['item_id']=='e3' for e in review[:4])
            assert all(e['attempt_id']==attempt for e in review[4:])
            def media(kind,item,pos=None):
                return app.Playback(user_id=a,session_id=session,event_id=uuid4(),
                    attempt_id=attempt if item=='b2' else None,
                    action_type=kind,item_id=item,cursor_time=pos)
            def invalid(request):
                try:
                    app.playback(request)
                except app.HTTPException as error:
                    assert error.status_code in (409,422)
                else:
                    raise AssertionError('Invalid playback accepted')
            invalid(media('play_video','l1',0))
            for lecture in ['l1','l2']:
                app.playback(media('enter',lecture))
                play=media('play_video',lecture,0)
                app.playback(play)
                app.playback(play)
                invalid(media('pause_video',lecture,21001))
                invalid(media('play_audio',lecture,120))
                invalid(media('play_video',lecture,100).model_copy(update={'user_id':b}))
                app.playback(media('pause_video',lecture,21000))
                rows=app.playback(media('quit',lecture))
                assert [(e['action_type'],e['cursor_time']) for e in rows[:4]]==[
                    ('quit',None),('pause_video',21000),('play_video',0),('enter',None)]
                assert all(e['item_id']==lecture and e['source']=='archive' for e in rows[:4])
            invalid(media('play_audio','b2',0))
            attempt=uuid4()
            app.practice(action_for('enter','b2'))
            rejected(action_for('respond','q1','a'),422)
            app.playback(media('play_audio','b2',0))
            paused=app.playback(media('pause_audio','b2',4231))[0]
            assert paused['cursor_time']==4231 and paused['attempt_id']==attempt
            for item,answer in [('q4','d'),('q5','b'),('q6','a')]:
                app.practice(action_for('respond',item,answer))
            assert app.practice(action_for('submit','b2'))['attempt']['score']==3
            invalid(media('play_audio','b2',0))
            rejected(action_for('enter','e1'),422)
            app.practice(action_for('enter','e4'))
            app.practice(action_for('quit','e4'))
            parent=attempt
            attempt=uuid4()
            retry=app.practice(action_for('enter','b2').model_copy(update={'retry_of':parent}))
            assert retry['attempt']['bundle_id']=='b2'
            assert app.playback(media('play_audio','b2',1200))[0]['source']=='review'
            # Both bundles support independent per-question elimination and clean retries.
            for bundle,keys in [('b1',{'q1':'c','q2':'b','q3':'d'}),
                                ('b2',{'q4':'d','q5':'b','q6':'a'})]:
                attempt=uuid4()
                q=next(iter(keys))
                app.practice(action_for('enter',bundle))
                rejected(action_for('undo_erase_choice',q,'a'))
                rejected(action_for('erase_choice',q),422)
                rejected(action_for('erase_choice','q4' if bundle=='b1' else 'q1','b'),422)
                erase=action_for('erase_choice',q,'a')
                app.practice(erase)
                app.practice(erase)
                rejected(action_for('erase_choice',q,'a'))
                rejected(action_for('respond',q,'a'))
                app.practice(action_for('respond',q,keys[q]))
                rejected(action_for('erase_choice',q,keys[q]))
                app.practice(action_for('erase_choice',q,'b'))
                resumed=app.resume(attempt,a,session)['attempt']
                assert resumed['eliminated']=={q:['a','b']} and resumed['answers']=={q:keys[q]}
                app.practice(action_for('undo_erase_choice',q,'a'))
                assert app.practice(erase)['attempt']['eliminated']=={q:['b']}
                for item,choice in list(keys.items())[1:]:
                    app.practice(action_for('respond',item,choice))
                result=app.practice(action_for('submit',bundle))
                assert result['attempt']['score']==3 and result['attempt']['answers']==keys
                rejected(action_for('undo_erase_choice',q,'b'))
                rejected(action_for('erase_choice',q,'a'))
                rows=[r for r in reversed(result['events']) if r['attempt_id']==attempt]
                assert [r['action_type'] for r in rows]==['enter','erase_choice','respond',
                    'erase_choice','undo_erase_choice','respond','respond','submit']
                assert [(r['item_id'],r['user_answer']) for r in rows if 'erase' in r['action_type']]==[
                    (q,'a'),(q,'b'),(q,'a')]
                assert all(r['source']=='sprint' and r['cursor_time'] is None for r in rows)
                parent=attempt
                attempt=uuid4()
                retry=app.practice(action_for('enter',bundle).model_copy(update={'retry_of':parent}))
                assert retry['attempt']['eliminated']=={}
                assert app.practice(action_for('erase_choice',q,'b'))['events'][0]['source']=='review'

            # Simulated commerce. Use the same session as the completed practice.
            def commerce(kind,item,**extra):
                return app.Commerce(user_id=a,session_id=session,event_id=uuid4(),
                                    action_type=kind,item_id=item,**extra)
            def denied(request):
                before=db.execute('SELECT count(*) AS n FROM events').fetchone()
                try:
                    app.transact(request)
                except app.HTTPException as error:
                    assert error.status_code in (409,422)
                else:
                    raise AssertionError('Invalid transaction accepted')
                assert db.execute('SELECT count(*) AS n FROM events').fetchone()==before

            assert app.membership(a,session)['history'] is None
            denied(commerce('pay','p89').model_copy(update={'user_id':b}))
            denied(commerce('enroll_coupon','c29',code='WRONG'))
            purchase=commerce('pay','p89')
            first=app.transact(purchase)
            assert first['premium'] and first['history'] and first['paid']['item_id']=='p89'
            assert len(app.transact(purchase)['transactions'])==1
            denied(commerce('pay','p17'))
            denied(commerce('refund','p17',refund_of=purchase.event_id))
            denied(commerce('refund','p89',refund_of=uuid4()))
            denied(commerce('enroll_coupon','c29',code='PACE7'))
            refund=commerce('refund','p89',refund_of=purchase.event_id)
            assert not app.transact(refund)['premium']
            assert len(app.transact(refund)['transactions'])==2
            denied(commerce('refund','p89',refund_of=purchase.event_id))
            voucher=commerce('enroll_coupon','c29',code=' pace7 ')
            trial=app.transact(voucher)
            assert trial['coupon']['active'] and trial['premium']
            assert len(app.transact(voucher)['transactions'])==3
            denied(commerce('enroll_coupon','c29',code='PACE7'))
            long_pass=commerce('pay','p17')
            extended=app.transact(long_pass)
            assert (extended['paid']['expires_at']-trial['coupon']['expires_at']).days==90
            snapshot=app.transact(commerce('refund','p17',refund_of=long_pass.event_id))
            assert snapshot['premium'] and not snapshot['paid']
            assert not app.membership(b,other)['premium']
            rows=snapshot['events'][:5]
            assert [(r['action_type'],r['item_id']) for r in reversed(rows)]==[
                ('pay','p89'),('refund','p89'),('enroll_coupon','c29'),('pay','p17'),('refund','p17')]
            assert all(all(r[k] is None for k in ('cursor_time','source','user_answer','platform','attempt_id')) for r in rows)
            db.execute("UPDATE pass_transactions SET expires_at=now()-interval '1 second' WHERE item_id='c29'")
            assert not app.membership(a,session)['premium']
            denied(commerce('enroll_coupon','c29',code='PACE7'))

            # A manual snapshot includes older sessions and original event IDs.
            more=uuid4()
            app.record(app.Action(user_id=a,session_id=more,event_id=more))
            def inspect(uid):
                return app.inspection(app.Response(),'local_manual',uid)
            history=inspect(a)
            native=list(csv.DictReader(io.StringIO(history['files']['native'])))
            expected=db.execute('SELECT event_id FROM events WHERE user_id=%s ORDER BY seq',(a,)).fetchall()
            assert [r['event_id'] for r in native]==[str(r['event_id']) for r in expected]
            assert all(r['origin']=='local_manual' and r['user_id']==str(a) for r in native)
            assert len(native)>20 and {r['session_id'] for r in native}=={str(session),str(more)}
            assert any(r['refund_of']==str(purchase.event_id) for r in native)
            assert any(r['retry_of'] for r in native)
            assert inspect(b)['counts']==dict(native=1,kt4=0,kt1=0)
            assert history['counts']['kt1']==3*db.execute(
                'SELECT count(*) AS n FROM attempts WHERE user_id=%s AND score IS NOT NULL',(a,)).fetchone()['n']
            generated=app.inspection(app.Response(),'synthetic',scenario='full',seed=42,start_ms=1735689600000)
            assert generated['counts']==dict(native=35,kt4=31,kt1=9)
            assert inspect(a)['files']==history['files']
print('Practice, media, commerce, manual trace and synthetic isolation checks passed')
