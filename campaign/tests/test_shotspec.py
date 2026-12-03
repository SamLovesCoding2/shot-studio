import tempfile
import unittest
from pathlib import Path
from harness.shotspec import compile_shot

class ShotCompilerTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        Path(self.tmp.name, 'image.png').write_bytes(b'image')
        self.assets = {'mascot': {'path':'image.png'}, 'frame': {'path':'image.png'}}
        self.shot = {'id':'C6','intent':'Reveal and bite.', 'final_seconds':4, 'generation_seconds':6, 'camera':{'move':'push_in', 'speed':'fast'}, 'beats':[{'t':[0,2], 'text':'Open the wrapper.'}, {'t':[2,4], 'text':'Take one bite.'}], 'references':[{'id':'mascot','role':'mascot identity'}], 'sound':{'native_audio':True}, 'negative':['no text']}
    def tearDown(self): self.tmp.cleanup()
    def compile(self): return compile_shot(self.shot,self.assets,self.tmp.name,'model','Stylized animation.')
    def test_compiles_and_binds_in_order(self):
        p,b,refs=self.compile()
        self.assertIn('@Image 1: mascot identity',p)
        self.assertEqual(b['content'][1]['role'],'reference_image')
        self.assertEqual(refs[0]['id'],'mascot')
        self.assertTrue(b['draft'])
        self.assertEqual(b['resolution'],'480p')
    def test_pinned_and_reference_rejected(self):
        self.shot['pinned']={'first_frame':'frame'}
        with self.assertRaisesRegex(ValueError,'cannot be combined'): self.compile()
    def test_duration_floor(self):
        self.shot['generation_seconds']=2
        with self.assertRaisesRegex(ValueError,'4 to 30'): self.compile()
    def test_reference_limit(self):
        self.shot['references']*=6
        with self.assertRaisesRegex(ValueError,'five'): self.compile()
    def test_pinned_ratio(self):
        self.shot['references']=[]
        self.shot['pinned']={'first_frame':'frame'}
        self.assertEqual(self.compile()[1]['ratio'],'adaptive')

if __name__=='__main__':
    unittest.main()
