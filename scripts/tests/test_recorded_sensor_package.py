import importlib.util
import json
from pathlib import Path
import tempfile
import unittest
import zipfile
ROOT=Path(__file__).resolve().parents[2]
def module(name,path):
    spec=importlib.util.spec_from_file_location(name,ROOT/path);value=importlib.util.module_from_spec(spec);spec.loader.exec_module(value);return value
PACK=module('sensor_preview_pack','scripts/package-recorded-sensor-demo.py');CHECK=module('sensor_preview_check','scripts/verify-recorded-sensor-package.py')
class PortableRecordedPreviewTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        (ROOT/'.local').mkdir(exist_ok=True);cls.temporary=tempfile.TemporaryDirectory(dir=ROOT/'.local');cls.root=Path(cls.temporary.name);cls.files,cls.manifest=PACK.files_for_preview();cls.archive=PACK.write(cls.files,cls.root/'preview')
    @classmethod
    def tearDownClass(cls):cls.temporary.cleanup()
    def tampered(self,files):
        path=self.root/'tampered.zip'
        with zipfile.ZipFile(path,'w') as z:
            for name,raw in files.items():z.writestr(name,raw)
        return path
    def test_exact_reproduction_is_portable_and_deterministic(self):
        report=CHECK.verify(self.archive);self.assertEqual(report['recordings'],40);self.assertLess(report['payload_bytes'],32*1024**2);other=PACK.write(self.files,self.root/'again');self.assertEqual(self.archive.read_bytes(),other.read_bytes())
    def test_private_paths_and_source_changes_are_refused(self):
        for name in ('../escape.txt','.git/config','training/model.pt','assets/secret.py'):
            changed=dict(self.files);changed[name]=b'private'
            with self.assertRaises(ValueError):CHECK.verify(self.tampered(changed))
        changed=dict(self.files);name=next(k for k in changed if k.endswith('.mjs'));changed[name]=b'x'+changed[name][1:]
        with self.assertRaisesRegex(ValueError,'checksum'):CHECK.verify(self.tampered(changed))
    def test_removed_dependencies_and_original_recordings_are_not_optional(self):
        changed=dict(self.files);changed.pop('assets/fonts/space-grotesk-latin.woff2')
        with self.assertRaises(ValueError):CHECK.verify(self.tampered(changed))
        changed=dict(self.files);name=next(k for k in changed if k.endswith('.gz'));changed[name]=b'changed'
        with self.assertRaises(ValueError):CHECK.verify(self.tampered(changed))
    def test_writer_refuses_external_existing_and_unsafe_outputs(self):
        with self.assertRaises(ValueError):PACK.write(self.files,ROOT.parent/'outside-preview')
        with self.assertRaises(ValueError):PACK.write(self.files,self.root/'preview')
        with self.assertRaises(ValueError):PACK.write({'../escape.txt':b'bad'},self.root/'unsafe')
    def test_verifier_never_follows_source_symlinks(self):
        with tempfile.TemporaryDirectory(dir=ROOT/'assets') as directory:
            link=Path(directory)/'outside.json';link.symlink_to(ROOT.parent/'package.json')
            with self.assertRaisesRegex(ValueError,'symlink or escaped'):CHECK.source_bytes(link.relative_to(ROOT).as_posix())
if __name__=='__main__':unittest.main()
