"""Aggregate complete KT4 histories without combining overlapping KT levels."""
from datetime import date, timedelta
import csv, io, json, re, zipfile, multiprocessing
from collections import Counter, defaultdict
from pathlib import Path

DAY = 86400000

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"

with zipfile.ZipFile(DATA / 'contents.zip') as archive:
    def table(name):
        return csv.DictReader(io.StringIO(archive.read('contents/'+name+'.csv').decode()))
    parts = {r['question_id']:r['part'] for r in table('questions')}
    durations = {r['lecture_id']:int(r['video_length']) for r in table('lectures')}
    products = {r['payment_item_id']:r['type'] for r in table('payments')}
    questions = {r['question_id']:(r['bundle_id'],r['correct_answer']) for r in table('questions')}

def summarize(rows):
    assert next(rows) == 'timestamp,action_type,item_id,cursor_time,source,user_answer,platform'.split(',')
    devices, counts, drafts = set(), Counter(), {}
    days, offsets, first, payment = set(), set(), None, None
    starts, choices, video, paid, paths = {}, {}, {}, {}, []
    last = previous = None
    for t,action,item,cursor,source,answer,platform in sorted(rows,key=lambda r:int(r[0])):
        t = int(t)
        if first is None:
            first = t
        if action == 'pay' and payment is None:
            payment = t-first
        days.add(t//DAY)
        offsets.add((t-first)//DAY)
        if last is None or t-last >= 1800000:
            counts['sessions'] += 1
            previous = None
        else:
            counts['session_ms'] += t-last
        last = t
        if action == 'enter':
            step = {'b':'Practice','e':'Explanation','l':'Lecture'}.get(item[:1])
            if step:
                if previous:
                    counts['path:'+previous+' → '+step] += 1
                previous = step
                if len(paths)<3:
                    paths.append(step)
        if action in ('play_video','pause_video') and durations.get(item,0)>0 and cursor.isdigit():
            pos = int(cursor)/durations[item]
            if pos <= 1.05:
                video[item] = max(video.get(item,0),pos)
        if action in ('pay','refund'):
            counts[action+':'+item] += 1
            if action == 'pay':
                paid[item] = t
            elif item in paid:
                counts['linked'] += 1
                counts['quick'] += int(t-paid.pop(item)<7*DAY)
        if platform:
            devices.add(platform)
        counts['events'] += 1
        counts[action] += 1
        if action == 'enter':
            if item.startswith('b'):
                drafts[item] = {}
                starts[item] = t
                counts['mode:'+(source or 'unknown')] += 1
                counts['starts'] += 1
            elif item.startswith('e'):
                counts['explanation'] += 1
            elif item.startswith('l'):
                counts['lecture'] += 1
        elif action == 'respond' and item in questions and answer:
            bundle, key = questions[item]
            if bundle in drafts:
                if item in drafts[bundle] and choices[item]!=answer:
                    counts['changes'] += 1
                    counts['toRight'] += int(not drafts[bundle][item] and answer==key)
                    counts['toWrong'] += int(drafts[bundle][item] and answer!=key)
                choices[item] = answer
                drafts[bundle][item] = answer == key
        elif action == 'submit' and item in drafts:
            final = drafts.pop(item)
            elapsed = t-starts[item]
            counts['slow'] += int(elapsed>=120000)
            counts['fast'] += int(elapsed<5000)
            if final:
                counts['answered'] += 1
                if counts['answered']==1:
                    counts['activated'] = int(t-first<DAY)
                for q,right in final.items():
                    counts['part'+parts[q]] += 1
                    counts['right'+parts[q]] += right
            counts['completed'] += 1
            counts['graded'] += len(final)
            counts['correct'] += sum(final.values())
        elif action == 'pay':
            counts[products.get(item,'unknown')] += 1
    if len(paths)==3:
        counts['journey:'+' → '.join(paths)] = 1
    counts['videoPairs'] = len(video)
    counts['nearEnd'] = sum(pos>=.9 for pos in video.values())
    counts['five'] = int(counts['answered']>=5)
    counts['second'] = int(counts['answered']>=2)
    counts['days'+str(sum(len(days)>=n for n in (2,4,8,15,31)))] = 1
    counts['depth'+str(sum(counts['answered']>=n for n in (1,2,6,21,101)))] = 1
    if payment is not None:
        counts['lag'+str(sum(payment>=n for n in (3600000,DAY,7*DAY,30*DAY)))] = 1
        counts['buyerDays'] = len(days)
        counts['buyerRefund'] = int(bool(counts['refund']))
        counts['buyerCoupon'] = int(bool(counts['enroll_coupon']))
        counts['threePay'] = int(counts['pay']>=3)
    segment = {'mobile':'Mobile only','web':'Web only','mobile web':'Both devices'}.get(' '.join(sorted(devices)),'Unspecified')
    return segment, counts, days, offsets, payment

def init():
    global archive
    archive = zipfile.ZipFile(DATA / 'KT4.zip')

def process(names):
    result = defaultdict(Counter)
    for name in names:
        rows = csv.reader(io.StringIO(archive.read(name).decode()))
        segment, counts, days, offsets, payment = summarize(rows)
        if not days:
            continue
        totals = result[segment]
        totals['users'] += 1
        totals.update(counts)
        totals.update('u_'+k for k,v in counts.items() if v)
        totals['repeat'] += int(counts['pay']>1)
        totals['activeDays'] += len(days)
        totals.update('day_'+str(d) for d in days)
        cohort = str(min(days))
        totals['base_'+cohort] += 1
        for n in (1,3,7,14,30,60,90):
            if n in offsets:
                totals[f'd{n}_'+cohort] += 1
            if payment is not None and payment < n*DAY:
                totals[f'p{n}_'+cohort] += 1
    return dict(result)

def build():
    with zipfile.ZipFile(DATA / 'KT4.zip') as z:
        names = [n for n in z.namelist() if re.fullmatch(r'KT4/u\d+\.csv',n)]
        assert len(names)==len(set(names)) and len(names)>100000
        known = set(names)
        assert not [n for n in z.namelist() if n.endswith('.csv') and n not in known and not n.startswith('__MACOSX/')]
    groups = defaultdict(Counter)
    print(len(names),flush=True)
    with multiprocessing.Pool(4,init) as pool:
        for i,batch in enumerate(pool.imap_unordered(process,(names[j:j+400] for j in range(0,len(names),400)))):
            for key,c in batch.items():
                groups[key].update(c)
                groups['All learners'].update(c)
            if i%100==0:
                print(i*400,flush=True)
    (DATA / 'counts.json').write_text(json.dumps(groups))
    render(groups)

def render(groups):
    days = sorted(int(k[4:]) for k in groups['All learners'] if k.startswith('day_'))
    output = {}
    for name in ['All learners']+sorted(set(groups)-{'All learners'}):
        c = Counter(groups[name])
        assert c['correct'] <= c['graded'] and c['completed'] <= c['starts']
        out = {k:v for k,v in c.items() if not k.rsplit('_',1)[-1].isdigit()}
        out['start'] = days[0]
        out['daily'] = [c[f'day_{i}'] for i in range(days[0],days[-1]+1)]
        assert sum(out['daily'])==out['activeDays']
        for n in (1,3,7,14,30,60,90):
            for prefix,span in [('d',n+1),('p',n)]:
                # Exclude the final shifted date and allow a full extra day for first-event time.
                eligible = range(days[0],days[-1]-span)
                key = prefix+str(n)
                out[key] = sum(c[f'{key}_{i}'] for i in eligible)
                out[key+'N'] = sum(c[f'base_{i}'] for i in eligible)
                assert out[key]<=out[key+'N']<=c['users']
        months = defaultdict(Counter)
        for i in days:
            month = (date(1970,1,1)+timedelta(days=i)).isoformat()[:7]
            m = months[month]
            m['users'] += c[f'base_{i}']
            for n in (1,3,7,14,30,60,90):
                for prefix,span in [('d',n+1),('p',n)]:
                    if i+span<days[-1]:
                        key = prefix+str(n)
                        m[key] += c[f'{key}_{i}']
                        m[key+'N'] += c[f'base_{i}']
        out['months'] = months
        output[name] = out
        print(name,out['users'])
    output['reference'] = json.loads((DATA / 'benchmark.json').read_text())
    (ROOT / 'dashboard.html').write_text(Path(__file__).with_name('template.html').read_text().replace('DATA_HERE',json.dumps(output)))

if __name__ == '__main__':
    build()
