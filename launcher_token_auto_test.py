"""Automated tests: no Windows clipboard or real MT5 required."""
import importlib.util, unittest, os, sys, tempfile, types
from pathlib import Path
from unittest.mock import patch, Mock
from fastapi import HTTPException
base=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('launcher',base/'PC'/'LANCER_MT5.py')
launcher=importlib.util.module_from_spec(spec);spec.loader.exec_module(launcher)
class LauncherTests(unittest.TestCase):
    def test_tokens(self):
        a,b=launcher.new_token(),launcher.new_token()
        self.assertRegex(a,r'^[0-9a-f]{64}$');self.assertNotEqual(a,b)
    def test_clipboard_stdin(self):
        with patch.object(launcher.subprocess,'run',return_value=types.SimpleNamespace(returncode=0)) as run:
            self.assertTrue(launcher.copy_token('x'*64))
            args,kw=run.call_args
            self.assertEqual(kw['input'],'x'*64);self.assertNotIn('x'*64,' '.join(args[0]))
    def test_clipboard_failure(self):
        with patch.object(launcher.subprocess,'run',side_effect=FileNotFoundError): self.assertFalse(launcher.copy_token('x'*64))
        with patch.object(launcher.subprocess,'run',return_value=types.SimpleNamespace(returncode=1)): self.assertFalse(launcher.copy_token('x'*64))
    def test_login_retry(self):
        with patch('builtins.input',side_effect=['abc','0','12345']): self.assertEqual(launcher.read_login(),'12345')
    def run_main(self,refuse=False):
        fake=types.ModuleType('server'); fake.app=object();fake.pair_code=Mock(return_value={'code':'01234567'});fake.verify_demo=Mock(side_effect=HTTPException(403,'demo only') if refuse else None)
        import uvicorn
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'terminal64.exe'; p.touch()
            with patch('threading.Thread') as thread, patch.object(launcher,'TERMINAL',p), patch.object(launcher.socket,'socket') as sock, patch.object(launcher,'read_login',return_value='12345'), patch.object(launcher,'copy_token',return_value=True) as cp, patch.dict(sys.modules,{'server':fake}), patch.dict(os.environ,{},clear=False), patch.object(uvicorn,'run') as run:
                sock.return_value.__enter__.return_value.connect_ex.return_value=1
                if refuse:
                    with self.assertRaises(SystemExit): launcher.main()
                    cp.assert_not_called();run.assert_not_called()
                else:
                    launcher.main();thread.assert_called_once_with(target=launcher.open_window,args=('01234567',),daemon=True);token=os.environ['AURELIS_TOKEN'];self.assertEqual(len(token),64);self.assertEqual(os.environ['AURELIS_DEMO_LOGIN'],'12345');cp.assert_called_once_with(token);run.assert_called_once_with(fake.app,host='127.0.0.1',port=8765,access_log=False)
    def test_start(self): self.run_main()
    def test_refused(self): self.run_main(True)
if __name__=='__main__': unittest.main(verbosity=2)
