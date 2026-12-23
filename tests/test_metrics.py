import csv, io, unittest
from unittest.mock import patch
from analytics import build

def history(events):
    header = 'timestamp,action_type,item_id,cursor_time,source,user_answer,platform\n'
    return (header+''.join(f'{t},{a},{i},,,{v},mobile\n' for t,a,i,v in events)).encode()

class Metrics(unittest.TestCase):
    def test_observation_windows(self):
        d = build.DAY
        events = [(0,'enter','b1',''), (1,'respond','q1','a'), (2,'respond','q1','b'),
                  (3,'submit','b1',''), (4,'submit','b1',''), (d,'pay','p1',''),
                  (7*d,'pay','p1',''), (31*d,'enter','e1','')]
        with patch.object(build,'archive') as z:
            z.read.return_value = history(events)
            c = build.process(['demo'])['Mobile only']
        self.assertEqual((c['correct'],c['graded'],c['completed']), (1,1,1))
        self.assertEqual((c['day_0'],c['activeDays']), (1,4))
        self.assertEqual((c['d1_0'],c['d7_0'],c['d30_0']), (1,1,0))
        self.assertEqual((c['p1_0'],c['p7_0'],c['p30_0'],c['repeat']), (0,1,1,1))

    def test_journey_and_refund(self):
        events = [(0,'enter','b1',''),(1,'respond','q1','a'),(2,'respond','q1','b'),
                  (3,'submit','b1',''), (4,'enter','e1',''),(1800004,'enter','l1',''),
                  (1800005,'pay','p1',''),(1800006,'refund','p1',''),(1800007,'refund','p1','')]
        rows = csv.reader(io.StringIO(history(events).decode()))
        _,c,*_ = build.summarize(rows)
        self.assertEqual((c['activated'],c['changes'],c['toRight']), (1,1,1))
        self.assertEqual((c['sessions'],c['path:Practice → Explanation'],c['path:Explanation → Lecture']), (2,1,0))
        self.assertEqual(c['journey:Practice → Explanation → Lecture'],1)
        self.assertEqual((c['linked'],c['quick'],c['refund']), (1,1,2))

    def test_cutoff(self):
        c = dict(users=3,activeDays=3,day_0=1,day_1=1,day_32=1,base_0=1,base_1=1,base_32=1)
        with patch.object(build.Path,'write_text') as write:
            build.render({'All learners':c})
            data = build.json.loads(write.call_args.args[0].split('const groups=')[1].split(';')[0])['All learners']
        self.assertEqual((data['d30N'],data['p30N']), (1,2))

if __name__=='__main__':
    unittest.main()
