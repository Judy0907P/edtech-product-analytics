"""Exercise session isolation in a rollback-only PostgreSQL schema."""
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
print('Session isolation, answer edits, resume, scoring and submission checks passed')
