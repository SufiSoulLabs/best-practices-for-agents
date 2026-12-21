import shutil
import os,runpy,tempfile,unittest,subprocess,sqlite3
from pathlib import Path

tool=Path(__file__).resolve().parents[1]/'tools'/'dev-map'
module=runpy.run_path(str(tool))

class MapTest(unittest.TestCase):
    @unittest.skipUnless(shutil.which('rg'), 'requires ripgrep')
    def test_shortlist(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp)
            self.addCleanup(module['cache'](root).unlink, missing_ok=True)
            def lookup(*args):
                return subprocess.run([tool,'top',*args],cwd=root,text=True,
                                      capture_output=True,check=True).stdout.splitlines()
            for name in 'abcd':
                (root/(name+'.py')).write_text('def snapshot_copy(): pass\ndef snapshot_other(): pass\n')
            target=root/'z.py'
            target.write_text('import os\ndef snapshot(): pass\n')
            self.assertEqual(lookup('SNAPSHOT'),['z.py:2  def snapshot',
                             'a.py:1  def snapshot_copy','b.py:1  def snapshot_copy'])
            self.assertEqual(lookup('z.py','snapshot'),['z.py:2  def snapshot'])
            self.assertEqual(lookup('z.py'),['z.py'])
            target.unlink()
            self.assertEqual(lookup('z.py','snapshot'),['No metadata match. Check source directly.'])

    @unittest.skipUnless(shutil.which('rg'), 'requires ripgrep')
    def test_source(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp)
            self.addCleanup(module['cache'](root).unlink, missing_ok=True)
            def search():
                return subprocess.run([tool,'seek','Window','timeout'],cwd=root,
                      text=True,capture_output=True,check=True).stdout.splitlines()
            (root/'secret.py').write_text('# window timeout')
            (root/'docs.md').write_text('window timeout')
            (root/'alias.py').symlink_to(root/'secret.py')
            (root/'a.py').write_text('# window\n# delay\n# timeout')
            f=root/'b.py'
            f.write_text('# TIMEOUT window')
            self.assertEqual(search(),['b.py:1','a.py:1-3'])
            f.write_text('# timeout')
            self.assertEqual(search(),['a.py:1-3'])
            (root/'a.py').unlink()
            self.assertTrue(search()[0].startswith('No nearby'))
    def test_distance(self):
        span=module['closest_span']
        self.assertIsNone(span(['left']+['']*10+['right'],{'left','right'}))
        self.assertEqual(span(['left']+['']*9+['right'],{'left','right'}),(10,1,11))

    def test_main_guards(self):
        cases = [
            ('if __name__ == "__main__": pass', [1]),
            ('# start\nif "__main__" == __name__: pass', [2]),
            ('if __name__ != "__main__": pass', []),
            ('if __name__ == "other": pass', []),
            ('if __name__ == MAIN: pass', []),
            ('if __name__ == "__main__" == value: pass', []),
            ('if "__main__" == __name__ == value: pass', []),
            ('def f():\n    if __name__ == "__main__": pass', []),
            ('if flag:\n    if __name__ == "__main__": pass', []),
        ]
        for source, expected in cases:
            with self.subTest(source=source):
                _, items = module['extract'](Path('probe.py'), source)
                self.assertEqual([n for k, v, n in items if k == 'entry'], expected)

    @unittest.skipUnless(shutil.which('rg'), 'requires ripgrep')
    def test_previous_index(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            cache = module['cache'](root)
            self.addCleanup(cache.unlink, missing_ok=True)
            f = root/'probe.py'
            f.write_text('if __name__ != "__main__": pass\nif "__main__" == __name__: pass\n')
            s = f.stat()
            legacy = f'{s.st_ino}:{s.st_size}:{s.st_mtime_ns}:{s.st_ctime_ns}'
            db = sqlite3.connect(cache)
            with db:
                db.execute('create table files(path text primary key,stamp text,lang text,meta text)')
                db.execute('insert into files values(?,?,?,?)',
                           ('probe.py', legacy, 'python', '[["entry","__main__",1]]'))
            db.close()
            for message in ('1 parsed','1 reused'):
                result = subprocess.run([tool,'find','__main__'], cwd=root,
                                        text=True, capture_output=True, check=True)
                self.assertIn(message, result.stderr)
                self.assertIn('probe.py:2  entry __main__', result.stdout)
                self.assertNotIn('probe.py:1', result.stdout)

    def test_adaptive(self):
        budget=module['budget']
        self.assertEqual(budget(1200,2,0,1),2)
        for case in [(700,0,0,0),(1400,20,0,0),(1300,0,3,0),(1500,0,0,40)]:
            self.assertEqual(budget(*case),1)
        result=subprocess.run([tool,'run','python3','-c','import os;assert os.environ["CARGO_BUILD_JOBS"]=="3";raise SystemExit(12)'],env=dict(os.environ,CARGO_BUILD_JOBS='3'))
        self.assertEqual(result.returncode,12)
    @unittest.skipUnless(shutil.which('rg'), 'requires ripgrep')
    def test_refresh(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp)
            cache=module['cache'](root)
            self.addCleanup(cache.unlink,missing_ok=True)
            def query(*args):
                r=subprocess.run([tool,*args],cwd=temp,text=True,capture_output=True,check=True)
                return r.stdout+r.stderr
            f=root/'work.py'
            f.write_text('import os\ndef alpha(): return "DO_NOT_CACHE"\n')
            (root/'.gitignore').write_text('omit.py\n')
            (root/'linked.py').symlink_to(f)
            (root/'node_modules').mkdir()
            for name in ['omit.py','secrets.py','.env','node_modules/foo.py']:
                (root/name).write_text('def forbidden(): pass')
            (root/'package.json').write_text('{"scripts":{"test":"never execute"},"dependencies":{"demo":"1"}}')
            self.assertIn('2 parsed',query('map'))
            self.assertIn('work.py:2',query('find','alpha'))
            self.assertIn('2 reused',query('find','alpha'))
            self.assertIn('0 matches',query('find','forbidden'))
            self.assertIn('dep demo',query('find','demo'))
            self.assertNotIn(b'DO_NOT_CACHE',cache.read_bytes())
            self.assertNotIn(b'never execute',cache.read_bytes())
            self.assertEqual(cache.stat().st_mode&0o077,0)
            (root/'consumer.py').write_text('from work import alpha')
            self.assertIn('consumer.py:1',query('focus','work.py'))
            f.write_text('def beta(): pass')
            self.assertIn('0 matches',query('find','alpha'))
            f.rename(root/'changed.py')
            self.assertIn('changed.py:1',query('find','beta'))
            (root/'changed.py').unlink()
            self.assertIn('0 matches',query('find','beta'))
            self.assertIn('ok',sqlite3.connect(cache).execute('pragma integrity_check').fetchone())
    def test_extract(self):
        parse=module['extract']
        self.assertIn(('symbol','hello',1),parse(Path('a.ts'),'export function hello() {}')[1])
        if module['tomllib']:
            self.assertIn(('dep','numpy',1),parse(Path('pyproject.toml'),'[project]\ndependencies=["numpy>=2"]')[1])
        self.assertIn('skipped',parse(Path('error.py'),'def invalid')[0])
        self.assertEqual(parse(Path('huge.js'),'a'*2000)[1],[])
if __name__=='__main__':unittest.main()
