from contextlib import asynccontextmanager
from pathlib import Path
from typing import Literal
from uuid import UUID, uuid4

import psycopg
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
        if any(saved[k]!=v for k,v in [('source',action.source),('user_id',action.user_id),('session_id',action.session_id)]):
            raise HTTPException(409,'Event ID already used')
        return db.execute("""SELECT "timestamp", action_type, item_id, cursor_time, source,
                                 user_answer, platform, event_id, user_id, session_id,
                                 attempt_id, received_at_utc, origin, schema_version, seq
                          FROM events WHERE session_id=%s ORDER BY seq DESC LIMIT 20""",
                          (action.session_id,)).fetchall()
