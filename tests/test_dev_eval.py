import os,runpy,tempfile,unittest,contextlib,io
from pathlib import Path
root=Path(__file__).resolve().parents[1]/'tools'
m=runpy.run_path(str(root/'dev-eval'))
class Checks(unittest.TestCase):
    def setUp(self):
        d=tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.path=Path(d.name)/'state'
        self.db=m['database'](self.path)
        self.addCleanup(self.db.close)
        self.key=m['begin'](self.db,'lookup','top','source')
    def test_unknown(self):
        m['finish'](self.db,self.key,'unchecked')
        with contextlib.redirect_stdout(io.StringIO()) as out: m['report'](self.db)
        self.assertIn('0/0 1 0 1 | - - - -',out.getvalue())
        with self.assertRaises(ValueError): m['finish'](self.db,self.key,'pass')
    def test_bad(self):
        for opts in ({'first':1},{'tokens':-1},{'repeats':-1}):
            with self.assertRaises(ValueError): m['finish'](self.db,self.key,'fail',**opts)
    def test_restart(self):
        self.db.execute("update runs set boot='different'")
        m['finish'](self.db,self.key,'pass',1,0,0)
        self.assertEqual(self.db.execute('select elapsed,tokens,first_pass from runs').fetchone(),(None,None,1))
    def test_private(self):
        self.path.chmod(0o755)
        with self.assertRaises(SystemExit): m['database'](self.path)
    def test_observed(self):
        m['finish'](self.db,self.key,'pass')
        for cmd,expected in [('/bin/true',0),('/bin/false',1)]:
            k=m['begin'](self.db,'review','workflow','tests')
            self.assertEqual(m['observe'](self.db,k,[cmd]),expected)
            with self.assertRaises(ValueError):m['observe'](self.db,k,[cmd])
        with contextlib.redirect_stdout(io.StringIO()) as out:m['report'](self.db)
        self.assertIn('exit-only | 1/2 0 0 2',out.getvalue())
        self.assertIn('manual | 1/1',out.getvalue())
        self.assertNotIn('verified',out.getvalue())
    def test_no_command(self):
        with self.assertRaises(ValueError):m['observe'](self.db,self.key,['/bin/true'])
        key=m['begin'](self.db,'fix','direct','tests')
        with self.assertRaises(ValueError):m['observe'](self.db,key,['/definitely/missing/executable'])
        self.assertEqual(self.db.execute('select result from runs where id=?',(key,)).fetchone(),('unchecked',))
        self.assertEqual(self.db.execute('select count(*) from observations').fetchone(),(0,))
    def test_legacy(self):
        self.db.execute('drop table observations')
        self.db.commit()
        other=m['database'](self.path)
        self.addCleanup(other.close)
        self.assertEqual(other.execute('select count(*) from runs').fetchone(),(1,))
if __name__=='__main__': unittest.main()
