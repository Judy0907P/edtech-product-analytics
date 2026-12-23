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
                action=app.Action(user_id=a,session_id=session,event_id=uuid4(),mode=mode)
                app.record(action)
                app.record(action)
            assert [e['source'] for e in app.record(start)]==['sprint','diagnosis',None]
            try:
                app.record(start.model_copy(update={'user_id':b}))
            except app.HTTPException as error:
                assert error.status_code==409
            else:
                raise AssertionError('cross-user session allowed')
            other=uuid4()
            assert len(app.record(app.Action(user_id=b,session_id=other,event_id=other)))==1
print('PostgreSQL session, switching, ordering and retry checks passed')
