import app, tempfile, unittest, sqlite3
from pathlib import Path

class CRMTest(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.old=app.DB
        self.addCleanup(setattr,app,'DB',self.old)
        app.DB=str(Path(tmp.name)/'test.db')
        app.setup()
        app.demo()

    def test_demo(self):
        s=app.snapshot()
        self.assertEqual(len(s['client']),4)
        self.assertEqual(sum(d['amount'] for d in s['deal'] if d['stage'] in app.STAGES[:3]),915000)

    def test_unique(self):
        with self.assertRaises(sqlite3.IntegrityError):
            app.save(dict(op='client',name='Тест',code=' k-100 '))
    def test_amount(self):
        with self.assertRaises(ValueError):
            app.save(dict(op='deal',amount=-50))
    def test_fk(self):
        with self.assertRaises(sqlite3.IntegrityError):
            app.save(dict(op='deal',client_id=999,title='Сынақ',owner='А',due='2026-12-10',amount=1))
    def test_history(self):
        app.save(dict(op='stage',id=2,stage='Сәтті'))
        app.setup()
        s=app.snapshot()
        self.assertEqual(s['event'][0]['stage'],'Сәтті')
        self.assertEqual(sum(d['amount'] for d in s['deal'] if d['stage']=='Сәтті'),280000)
    def test_invalid_stage(self):
        with self.assertRaises(ValueError):
            app.save(dict(op='stage',id=2,stage='???'))
        self.assertEqual(len(app.snapshot()['event']),7)
    def test_date(self):
        with self.assertRaises(ValueError):
            app.save(dict(op='deal',amount=50,due='2026-02-30'))
    def test_blank(self):
        with self.assertRaises(ValueError):
            app.save(dict(op='client',name='  ',code='T-1'))
if __name__=='__main__':unittest.main()
