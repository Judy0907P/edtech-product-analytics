"""Run from the repository root with Python's standard library."""
import csv
import io
import unittest
from learner import exports, journeys

BUNDLES={'b1':dict.fromkeys(['q1','q2','q3']), 'b2':dict.fromkeys(['q4','q5','q6'])}
MEDIA={'l1':('l1.mp4',21000),'b2':('b2.wav',21000)}
START=1735689600000

def journey(key='complete',seed=42):
    return journeys.generate(key,seed,START)

def project(rows):
    return exports.snapshot(rows,BUNDLES,MEDIA)

def csv_rows(report,view):
    return list(csv.DictReader(io.StringIO(report['files'][view])))

class Exports(unittest.TestCase):
    def test_examples(self):
        for name in journeys.SCENARIOS:
            with self.subTest(name=name):
                rows=journey(name)
                data=project(rows)
                self.assertEqual(data['files'],project(journey(name))['files'])
                self.assertNotEqual(rows,journey(name,7))
                self.assertEqual(rows[0]['timestamp'],START)
                self.assertTrue(all(r['origin']=='synthetic' for r in rows))
                self.assertEqual(len({r['event_id'] for r in rows}),len(rows))
                self.assertEqual(bool(data['issues']),name=='abandon')
                self.assertEqual(data['files']['kt4'].splitlines()[0],
                    'timestamp,action_type,item_id,cursor_time,source,user_answer,platform')
                self.assertEqual(data['files']['kt1'].splitlines()[0],
                    'timestamp,solving_id,question_id,user_answer,elapsed_time')
                for view,n in data['counts'].items():
                    self.assertEqual(len(csv_rows(data,view)),n)
                for row in csv_rows(data,'kt4'):
                    self.assertNotIn(row['action_type'],('session_start','mode_selected'))
        self.assertEqual(project(journey('abandon'))['counts']['kt1'],0)

    def test_final_choice_trace_and_clock(self):
        rows=journey()
        data=project(rows)
        self.assertEqual(data['counts'],{'native':10,'kt4':8,'kt1':3})
        answers=csv_rows(data,'kt1')
        self.assertEqual([r['user_answer'] for r in answers],list('cbd'))
        self.assertEqual(int(answers[0]['elapsed_time']),rows[-1]['timestamp']-rows[2]['timestamp'])
        self.assertNotIn('kt1',data['trace'][6])
        self.assertEqual(data['trace'][7],dict(native=7,kt4=5,kt1=1,solving_id=1))
        self.assertEqual(csv_rows(data,'kt4')[4]['user_answer'],'c')
        self.assertEqual([r['timestamp']-START for r in journey('return') if r['action_type']=='session_start'],[0,604800000])

    def test_full(self):
        data=project(journey('full'))
        self.assertEqual(data['counts'],{'native':35,'kt4':31,'kt1':9})
        self.assertEqual([r['solving_id'] for r in csv_rows(data,'kt1')],list('111222333'))
        native=csv_rows(data,'native')
        self.assertEqual(native[-1]['refund_of'],native[-2]['event_id'])
        retry=next(r for r in native if r['retry_of'])
        self.assertEqual(retry['retry_of'],native[2]['attempt_id'])
        self.assertEqual(csv_rows(data,'kt4')[-1]['platform'],'')

    def test_bad_sequences(self):
        rows=journey()
        duplicate=dict(rows[-1],seq=11)
        data=project(rows+[duplicate])
        self.assertEqual(data['counts'],{'native':11,'kt4':8,'kt1':3})
        self.assertIn('Duplicate',data['issues'][0]['message'])
        self.assertEqual(project(rows[3:])['counts']['kt1'],0)
        self.assertEqual(project(rows[:-2]+rows[-1:])['counts']['kt1'],0)
        rows[-1]['timestamp']=START-1
        self.assertTrue(project(rows)['issues'])
        self.assertEqual(project(rows)['counts']['kt1'],0)
        media=journey('media')
        media[2]['cursor_time']=21001
        self.assertIn('position',project(media)['issues'][0]['message'])
        with self.assertRaises(ValueError):
            project(rows+journey('abandon'))
        with self.assertRaises(ValueError):
            project(rows+[dict(rows[0],origin='local_manual')])
