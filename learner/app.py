from contextlib import asynccontextmanager
from pathlib import Path
from typing import Literal
from uuid import UUID, uuid4

import psycopg
from psycopg.types.json import Jsonb
from psycopg.rows import dict_row
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import AliasChoices, BaseModel, Field

ROOT = Path(__file__).parent
DB = "host=/tmp dbname=pace_learner_lab"
PROFILES = [('Maya','New learner'),('Alex','Returning learner'),
            ('Noah','Premium subscriber'),('Sofia','Inactive learner')]

def connect():
    return psycopg.connect(DB, row_factory=dict_row)

@asynccontextmanager
async def lifespan(app):
    with connect() as db:
        db.execute((ROOT/'schema.sql').read_text())
        for i,(name,persona) in enumerate(PROFILES,1):
            db.execute("INSERT INTO learners VALUES (%s,%s,%s) ON CONFLICT DO NOTHING",
                       (UUID(int=i),name,persona))
    yield

app = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None)

@app.get("/")
def home():
    return FileResponse(ROOT/'index.html',headers={'Cache-Control':'no-store'})

@app.get('/profiles')
def profiles():
    with connect() as db:
        return db.execute("SELECT * FROM learners ORDER BY user_id").fetchall()

class Profile(BaseModel):
    name: str = Field(max_length=32)

@app.post('/profiles')
def create(profile: Profile):
    if not profile.name.strip():
        raise HTTPException(422,'Enter a display name')
    with connect() as db:
        return db.execute("INSERT INTO learners VALUES (%s,%s,'Custom learner') RETURNING *",
                          (uuid4(),profile.name.strip())).fetchone()

class Action(BaseModel):
    user_id: UUID
    session_id: UUID
    event_id: UUID
    source: Literal['diagnosis','sprint'] | None = Field(
        default=None, validation_alias=AliasChoices('source', 'mode'))

@app.post('/events')
def record(action: Action):
    with connect() as db:
        if not db.execute('SELECT 1 FROM learners WHERE user_id=%s',(action.user_id,)).fetchone():
            raise HTTPException(404,'Unknown learner')
        # A session UUID belongs to just one profile. Refresh reuses its start ID.
        db.execute('SELECT pg_advisory_xact_lock(hashtext(%s))',(str(action.session_id),))
        owner = db.execute("SELECT user_id FROM events WHERE session_id=%s AND action_type='session_start'",
                           (action.session_id,)).fetchone()
        if owner and owner['user_id'] != action.user_id:
            raise HTTPException(409,'Session belongs to another learner')
        if action.source and not owner:
            raise HTTPException(409,'Start a session first')
        if (action.source is None) != (action.event_id == action.session_id):
            raise HTTPException(422,'Only session starts use the session ID as event ID')
        kind = 'mode_selected' if action.source else 'session_start'
        db.execute("""INSERT INTO events(event_id,user_id,session_id,action_type,source)
                      VALUES (%s,%s,%s,%s,%s) ON CONFLICT(event_id) DO NOTHING""",
                   (action.event_id,action.user_id,action.session_id,kind,action.source))
        saved = db.execute('SELECT * FROM events WHERE event_id=%s',(action.event_id,)).fetchone()
        if any(saved[k]!=v for k,v in [('action_type',kind),('source',action.source),('user_id',action.user_id),('session_id',action.session_id)]):
            raise HTTPException(409,'Event ID already used')
        return recent(db, action.session_id)

def recent(db, session_id):
    return db.execute("""SELECT "timestamp", action_type, item_id, cursor_time, source,
                                 user_answer, platform, event_id, user_id, session_id,
                                 attempt_id, received_at_utc, origin, schema_version, seq
                          FROM events WHERE session_id=%s ORDER BY seq DESC LIMIT 20""",
                          (session_id,)).fetchall()

BUNDLE = 'b1'
QUESTIONS = {
    'q1': ('Why has the workshop been moved?', [
        'The speaker is traveling.', 'The library closes early.',
        'More people signed up than expected.', 'The projector needs repairs.'], 'c'),
    'q2': ('What should participants do by Wednesday?', [
        'Collect a visitor pass.', 'Send a sample of their writing.',
        'Book a seat in the library.', 'Pay for lunch.'], 'b'),
    'q3': ('When should a visitor arrive to collect a pass?', [
        'At 8:30 a.m.', 'At 8:45 a.m.', 'At 9:00 a.m.', 'At 9:15 a.m.'], 'd'),
}

class Practice(BaseModel):
    user_id: UUID
    session_id: UUID
    attempt_id: UUID
    event_id: UUID
    action_type: Literal['enter','respond','submit']
    item_id: str
    user_answer: Literal['a','b','c','d'] | None = None

def practice_state(db, attempt):
    return dict(attempt=attempt, events=recent(db,attempt['session_id']),
                questions=[dict(question_id=q, prompt=text, choices=choices)
                           for q,(text,choices,_) in QUESTIONS.items()])

@app.get('/practice/{attempt_id}')
def resume(attempt_id: UUID, user_id: UUID, session_id: UUID):
    with connect() as db:
        attempt = db.execute('''SELECT * FROM attempts WHERE attempt_id=%s
                              AND user_id=%s AND session_id=%s''',
                             (attempt_id,user_id,session_id)).fetchone()
        if not attempt:
            raise HTTPException(404,'Unknown attempt')
        return practice_state(db,attempt)

@app.post('/practice')
def practice(action: Practice):
    kind, item, answer = action.action_type, action.item_id, action.user_answer
    if kind == 'respond':
        if item not in QUESTIONS or not answer:
            raise HTTPException(422,'Choose a valid question and answer')
    elif item != BUNDLE or answer is not None:
        raise HTTPException(422,'Expected a bundle action')

    with connect() as db:
        # Serialize selections and submission with mode changes for this session.
        db.execute('SELECT pg_advisory_xact_lock(hashtext(%s))',(str(action.session_id),))
        mode = db.execute("""SELECT source FROM events WHERE session_id=%s AND user_id=%s
                             AND action_type='mode_selected' ORDER BY seq DESC LIMIT 1""",
                          (action.session_id,action.user_id)).fetchone()
        if not mode:
            raise HTTPException(409,'Choose a study mode first')
        attempt = db.execute('SELECT * FROM attempts WHERE attempt_id=%s FOR UPDATE',
                             (action.attempt_id,)).fetchone()
        if attempt and (attempt['user_id'],attempt['session_id']) != (action.user_id,action.session_id):
            raise HTTPException(409,'Attempt belongs to another session')
        prior = db.execute('SELECT * FROM events WHERE event_id=%s',(action.event_id,)).fetchone()
        if prior:
            if any(prior[k]!=v for k,v in action.model_dump().items()):
                raise HTTPException(409,'Event ID already used')
            return practice_state(db,attempt)
        if kind == 'enter':
            if attempt:
                return practice_state(db,attempt)
            attempt = db.execute('''INSERT INTO attempts(attempt_id,user_id,session_id,source,bundle_id)
                VALUES (%s,%s,%s,%s,%s) RETURNING *''',
                (action.attempt_id,action.user_id,action.session_id,mode['source'],item)).fetchone()
        elif not attempt:
            raise HTTPException(409,'Open a bundle first')
        elif attempt['score'] is not None:
            if kind == 'submit':
                return practice_state(db,attempt)
            raise HTTPException(409,'Already submitted. Refresh to see the score.')
        elif kind == 'respond':
            answers = {**attempt['answers'],item:answer}
            attempt = db.execute('UPDATE attempts SET answers=%s WHERE attempt_id=%s RETURNING *',
                                 (Jsonb(answers),action.attempt_id)).fetchone()
        else:
            answers = attempt['answers']
            if answers.keys()!=QUESTIONS.keys():
                raise HTTPException(409,'Answer all three questions before submitting')
            score = sum(answers[q]==row[2] for q,row in QUESTIONS.items())
            attempt = db.execute('UPDATE attempts SET score=%s WHERE attempt_id=%s RETURNING *',
                                 (score,action.attempt_id)).fetchone()
        db.execute('''INSERT INTO events(event_id,user_id,session_id,attempt_id,action_type,
                      item_id,user_answer,source) VALUES (%s,%s,%s,%s,%s,%s,%s,%s)''',
                   (action.event_id,action.user_id,action.session_id,action.attempt_id,
                    kind,item,answer,attempt['source']))
        return practice_state(db,attempt)
