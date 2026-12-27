from contextlib import asynccontextmanager
from datetime import timezone
from pathlib import Path
from typing import Literal
from uuid import UUID, uuid4

import psycopg
from psycopg.types.json import Jsonb
from psycopg.rows import dict_row
from fastapi import FastAPI, HTTPException, Query, Response
from fastapi.responses import FileResponse
from pydantic import AliasChoices, BaseModel, Field

from learner import exports, journeys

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

BUNDLES = {
    'b1': QUESTIONS,
    'b2': {
        'q4': ('When will the shuttle leave?', ['1:45','2:00','2:15','2:30'], 'd'),
        'q5': ('When should guests meet in the lobby?', ['2:00','2:15','2:30','2:45'], 'b'),
        'q6': ('What should guests bring?', ['Their room key','A ticket','A passport','A map'], 'a'),
    },
}

EXPLANATIONS = {
    'e4': 'Two o’clock was the original plan. The driver is late, so the shuttle will leave at two thirty instead.',
    'e5': 'Guests should meet fifteen minutes before the new departure time. Subtract 15 minutes from 2:30 to get 2:15.',
    'e6': 'Listen to the final request: “Bring your room key.” The speaker does not ask for a ticket or passport.',
    'e1': 'The library cannot accommodate everyone who registered. The larger auditorium solves the capacity problem. The start time stays the same.',
    'e2': 'Lin asks for a paragraph from a report by Wednesday. A paragraph you wrote is a writing sample. Visitor passes are collected on Friday.',
    'e3': 'The workshop starts at 9:30 a.m. Visitors need to arrive 15 minutes early, which puts them at reception at 9:15 a.m.',
}

class Practice(BaseModel):
    user_id: UUID
    session_id: UUID
    attempt_id: UUID
    event_id: UUID
    action_type: Literal['enter','respond','submit','quit','erase_choice','undo_erase_choice']
    item_id: str
    retry_of: UUID | None = None
    user_answer: Literal['a','b','c','d'] | None = None

def practice_state(db, attempt):
    questions = []
    for q,(prompt,choices,key) in BUNDLES[attempt['bundle_id']].items():
        row = dict(question_id=q, prompt=prompt, choices=choices)
        if attempt['score'] is not None:
            explanation_id = 'e'+q[1:]
            row.update(correct_answer=key, explanation_id=explanation_id,
                       correct=attempt['answers'][q]==key)
            if attempt['open_explanation']==explanation_id:
                row['explanation'] = EXPLANATIONS[explanation_id]
        questions.append(row)
    return dict(attempt=attempt, events=recent(db,attempt['session_id']), questions=questions)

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
    explanation = item in EXPLANATIONS
    choice_action = kind in ('respond','erase_choice','undo_erase_choice')
    if action.retry_of and (kind!='enter' or item not in BUNDLES):
        raise HTTPException(422,'Only a new bundle can reference an earlier attempt')
    if explanation:
        if kind not in ('enter','quit') or answer is not None:
            raise HTTPException(422,'Expected an explanation visit')
    elif kind == 'quit':
        raise HTTPException(422,'Only explanations support quit')
    elif choice_action:
        if not answer:
            raise HTTPException(422,'Choose a valid question and answer')
    elif item not in BUNDLES or answer is not None:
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
        if attempt:
            questions = BUNDLES[attempt['bundle_id']]
            expected = 'q'+item[1:] if explanation else item
            valid_item = expected in questions if explanation or choice_action else item==attempt['bundle_id']
            if not valid_item:
                raise HTTPException(422,'Item does not belong to this bundle')
        if attempt and kind=='enter' and item in BUNDLES and attempt['retry_of']!=action.retry_of:
            raise HTTPException(409,'Attempt already exists with a different parent')
        prior = db.execute('SELECT * FROM events WHERE event_id=%s',(action.event_id,)).fetchone()
        if prior:
            if any(prior[k]!=v for k,v in action.model_dump(exclude={'retry_of'}).items()):
                raise HTTPException(409,'Event ID already used')
            return practice_state(db,attempt)
        if explanation:
            if not attempt or attempt['score'] is None:
                raise HTTPException(409,'Submit your answers before reviewing')
            opened = attempt['open_explanation']
            if (kind=='enter' and opened) or (kind=='quit' and opened!=item):
                raise HTTPException(409,'Explanation state changed. Refresh to continue.')
            attempt = db.execute("""UPDATE attempts SET open_explanation=%s
                                    WHERE attempt_id=%s RETURNING *""",
                                 (item if kind=='enter' else None,action.attempt_id)).fetchone()
        elif kind == 'enter':
            if attempt:
                return practice_state(db,attempt)
            if action.retry_of:
                parent = db.execute("""SELECT 1 FROM attempts WHERE attempt_id=%s AND user_id=%s
                    AND session_id=%s AND bundle_id=%s AND score IS NOT NULL AND open_explanation IS NULL""",
                    (action.retry_of,action.user_id,action.session_id,item)).fetchone()
                if not parent:
                    raise HTTPException(409,'Finish reviewing a submitted bundle before retrying')
            attempt = db.execute("""INSERT INTO attempts(attempt_id,user_id,session_id,source,bundle_id,retry_of)
                VALUES (%s,%s,%s,%s,%s,%s) RETURNING *""",
                (action.attempt_id,action.user_id,action.session_id,
                 'review' if action.retry_of else mode['source'],item,action.retry_of)).fetchone()
        elif not attempt:
            raise HTTPException(409,'Open a bundle first')
        elif attempt['score'] is not None:
            if kind == 'submit':
                return practice_state(db,attempt)
            raise HTTPException(409,'Already submitted. Refresh to see the score.')
        elif kind in ('erase_choice','undo_erase_choice'):
            # The row lock above serializes edits, including requests from another tab.
            eliminated = attempt['eliminated']
            letters = set(eliminated.get(item, []))
            if kind == 'erase_choice':
                if attempt['answers'].get(item)==answer:
                    raise HTTPException(409,'Select another answer before eliminating this one.')
                if answer in letters:
                    raise HTTPException(409,'Choice already eliminated. Refresh to sync.')
                letters.add(answer)
            else:
                if answer not in letters:
                    raise HTTPException(409,'Choice is not eliminated. Refresh to sync.')
                letters.remove(answer)
            if letters:
                eliminated[item] = sorted(letters)
            else:
                eliminated.pop(item)
            attempt = db.execute('UPDATE attempts SET eliminated=%s WHERE attempt_id=%s RETURNING *',
                                 (Jsonb(eliminated),action.attempt_id)).fetchone()
        elif kind == 'respond':
            if answer in attempt['eliminated'].get(item, []):
                raise HTTPException(409,'Restore this choice before selecting it.')
            answers = {**attempt['answers'],item:answer}
            attempt = db.execute('UPDATE attempts SET answers=%s WHERE attempt_id=%s RETURNING *',
                                 (Jsonb(answers),action.attempt_id)).fetchone()
        else:
            answers = attempt['answers']
            if answers.keys()!=questions.keys():
                raise HTTPException(409,'Answer all three questions before submitting')
            score = sum(answers[q]==row[2] for q,row in questions.items())
            attempt = db.execute('UPDATE attempts SET score=%s WHERE attempt_id=%s RETURNING *',
                                 (score,action.attempt_id)).fetchone()
        db.execute('''INSERT INTO events(event_id,user_id,session_id,attempt_id,action_type,
                      item_id,user_answer,source) VALUES (%s,%s,%s,%s,%s,%s,%s,%s)''',
                   (action.event_id,action.user_id,action.session_id,action.attempt_id,
                    kind,item,answer,'review' if explanation else attempt['source']))
        return practice_state(db,attempt)

# Measured durations in milliseconds. Only serve the known lesson assets.
MEDIA = {'l1': ('l1.mp4',21000), 'l2': ('l2.mp4',21000), 'b2': ('b2.wav',21000)}

@app.get('/media/{item_id}')
def media_file(item_id: str):
    if item_id not in MEDIA:
        raise HTTPException(404,'Unknown lesson')
    return FileResponse(ROOT/'media'/MEDIA[item_id][0])

class Playback(BaseModel):
    user_id: UUID
    session_id: UUID
    event_id: UUID
    attempt_id: UUID | None = None
    item_id: Literal['b2','l1','l2']
    action_type: Literal['enter','quit','play_video','pause_video','play_audio','pause_audio']
    cursor_time: int | None = Field(default=None,ge=0,strict=True)

@app.post('/playback')
def playback(action: Playback):
    kind,item,pos = action.action_type,action.item_id,action.cursor_time
    audio = item=='b2'
    boundary = kind in ('enter','quit')
    if audio != kind.endswith('_audio') or audio != (action.attempt_id is not None):
        raise HTTPException(422,'Wrong media type or attempt')
    if boundary != (pos is None) or (pos is not None and pos>MEDIA[item][1]):
        raise HTTPException(422,'Invalid playback position')
    with connect() as db:
        db.execute('SELECT pg_advisory_xact_lock(hashtext(%s))',(str(action.session_id),))
        prior = db.execute('SELECT * FROM events WHERE event_id=%s',(action.event_id,)).fetchone()
        if prior:
            if any(prior[k]!=v for k,v in action.model_dump().items()):
                raise HTTPException(409,'Event ID already used')
            return recent(db,action.session_id)
        if audio:
            attempt = db.execute("""SELECT source FROM attempts WHERE attempt_id=%s AND
                user_id=%s AND session_id=%s AND bundle_id=%s AND score IS NULL""",
                (action.attempt_id,action.user_id,action.session_id,item)).fetchone()
            if not attempt:
                raise HTTPException(409,'Open a listening attempt first')
            source = attempt['source']
        else:
            source = 'archive'
            if not db.execute("""SELECT 1 FROM events WHERE user_id=%s AND session_id=%s
                              AND action_type='session_start'""",(action.user_id,action.session_id)).fetchone():
                raise HTTPException(409,'Unknown learner session')
            last = db.execute("""SELECT action_type FROM events WHERE session_id=%s AND item_id=%s
                AND action_type IN ('enter','quit') ORDER BY seq DESC LIMIT 1""",
                (action.session_id,item)).fetchone()
            if kind!='enter' and (not last or last['action_type']!='enter'):
                raise HTTPException(409,'Open the lecture first')
        db.execute("""INSERT INTO events(event_id,user_id,session_id,attempt_id,action_type,
                   item_id,cursor_time,source) VALUES (%s,%s,%s,%s,%s,%s,%s,%s)""",
                   (action.event_id,action.user_id,action.session_id,action.attempt_id,kind,item,pos,source))
        return recent(db,action.session_id)

# Fixed-duration simulations. No billing credentials, amounts or external calls.
PASS_DAYS = {'p89':30, 'p17':90}
COUPON = 'PACE7'
DEMO_PREMIUM = UUID(int=3)  # Noah has a preview without a fabricated payment.

class Commerce(BaseModel):
    user_id: UUID
    session_id: UUID
    event_id: UUID
    action_type: Literal['pay','refund','enroll_coupon']
    item_id: Literal['p89','p17','c29']
    refund_of: UUID | None = None
    code: str | None = Field(default=None,max_length=32)

def membership_state(db, user_id, session_id):
    if not db.execute("""SELECT 1 FROM events WHERE session_id=%s AND user_id=%s
                      AND action_type='session_start'""",(session_id,user_id)).fetchone():
        raise HTTPException(409,'Start a session for this learner first.')
    ledger = db.execute("""SELECT t.*, r.transaction_id IS NOT NULL AS refunded,
                           COALESCE(t.expires_at>now() AND r.transaction_id IS NULL,false) AS active
                           FROM pass_transactions t LEFT JOIN pass_transactions r
                             ON r.refund_of=t.transaction_id
                           WHERE t.user_id=%s ORDER BY t.created_at DESC""",(user_id,)).fetchall()
    paid = next((t for t in ledger if t['active'] and t['action_type']=='pay'),None)
    coupon = next((t for t in ledger if t['action_type']=='enroll_coupon'),None)
    preview = user_id==DEMO_PREMIUM
    premium = bool(preview or paid or (coupon and coupon['active']))
    # Only return completed practice history when this learner has access.
    history = None
    if premium:
        history = db.execute("""SELECT a.bundle_id,a.source,a.score,e.received_at_utc AS submitted
            FROM attempts a JOIN events e ON e.attempt_id=a.attempt_id AND e.action_type='submit'
            WHERE a.user_id=%s AND a.score IS NOT NULL ORDER BY e.seq DESC LIMIT 10""",
            (user_id,)).fetchall()
    return dict(preview=preview,premium=premium,paid=paid,coupon=coupon,
                transactions=ledger,history=history,events=recent(db,session_id))

@app.get('/membership')
def membership(user_id: UUID, session_id: UUID):
    with connect() as db:
        return membership_state(db,user_id,session_id)

@app.post('/membership')
def transact(action: Commerce):
    kind,item = action.action_type,action.item_id
    if (kind=='enroll_coupon') != (item=='c29') or (kind=='refund') != (action.refund_of is not None):
        raise HTTPException(422,'Invalid product or refund reference.')
    if kind=='enroll_coupon' and (action.code or '').strip().upper()!=COUPON:
        raise HTTPException(422,'Invalid demo coupon. Try PACE7.')
    with connect() as db:
        # Serialize changes across tabs and sessions for this particular learner.
        db.execute('SELECT user_id FROM learners WHERE user_id=%s FOR UPDATE',(action.user_id,))
        state = membership_state(db,action.user_id,action.session_id)
        old = db.execute("""SELECT e.*,t.refund_of FROM events e
                          LEFT JOIN pass_transactions t ON t.transaction_id=e.event_id
                          WHERE e.event_id=%s""",(action.event_id,)).fetchone()
        if old:
            if any(old[k]!=v for k,v in action.model_dump(exclude={'code'}).items()):
                raise HTTPException(409,'Event ID already used.')
            return state
        paid,coupon=state['paid'],state['coupon']
        if state['preview']:
            raise HTTPException(409,'Use a free learner to simulate a purchase.')
        days,start=None,None
        if kind=='refund':
            if not paid or paid['transaction_id']!=action.refund_of or paid['item_id']!=item:
                raise HTTPException(409,'That purchase is no longer refundable.')
        elif kind=='pay':
            if paid:
                raise HTTPException(409,'This learner already has a paid pass.')
            days=PASS_DAYS[item]
            if coupon and coupon['active']:
                start=coupon['expires_at']
        else:
            if coupon:
                raise HTTPException(409,'This learner already redeemed PACE7.')
            if paid:
                raise HTTPException(409,'Redeem a coupon on a free account.')
            days=7
        db.execute("""INSERT INTO events(event_id,user_id,session_id,action_type,item_id,platform)
                      VALUES (%s,%s,%s,%s,%s,NULL)""",
                   (action.event_id,action.user_id,action.session_id,kind,item))
        db.execute("""INSERT INTO pass_transactions
                      (transaction_id,user_id,action_type,item_id,refund_of,expires_at)
                      VALUES (%s,%s,%s,%s,%s,COALESCE(%s::timestamptz,now()) + %s::int * interval '24 hours')""",
                   (action.event_id,action.user_id,kind,item,action.refund_of,start,days))
        return membership_state(db,action.user_id,action.session_id)

# The inspector is a separate page so viewing a snapshot never starts a learner session.

@app.get('/inspector')
def inspector():
    return FileResponse(ROOT/'inspector.html',headers={'Cache-Control':'no-store'})

@app.get('/inspection')
def inspection(response: Response, origin: Literal['local_manual','synthetic'],
               user_id: UUID | None = None, scenario: str = 'full',
               seed: int = Query(42,ge=0,le=999999),
               start_ms: int = Query(1735689600000,ge=0,le=4102444800000)):
    response.headers['Cache-Control']='no-store'
    if origin=='synthetic':
        if scenario not in journeys.SCENARIOS or user_id is not None:
            raise HTTPException(422,'Choose a synthetic scenario without a manual learner.')
        rows=journeys.generate(scenario,seed,start_ms)
        user_id=rows[0]['user_id']
    else:
        with connect() as db:
            if not user_id or not db.execute('SELECT 1 FROM learners WHERE user_id=%s',(user_id,)).fetchone():
                raise HTTPException(404,'Choose a local learner.')
            rows=db.execute("""SELECT e.*,a.retry_of,t.refund_of FROM events e
                LEFT JOIN attempts a ON a.attempt_id=e.attempt_id
                LEFT JOIN pass_transactions t ON t.transaction_id=e.event_id
                WHERE e.origin='local_manual' AND e.user_id=%s ORDER BY e.seq""",(user_id,)).fetchall()
            for row in rows:
                row['received_at_utc']=row['received_at_utc'].astimezone(timezone.utc).isoformat()
    report=exports.snapshot(rows,BUNDLES,MEDIA)
    return dict(report,origin=origin,user_id=user_id,scenarios=journeys.SCENARIOS)
