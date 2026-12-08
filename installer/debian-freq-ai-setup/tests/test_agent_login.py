#!/usr/bin/python3
"""Device-login flow: failure never launches a model or exposes a delivery pane."""
import os
from pathlib import Path
import pwd
import subprocess
import tempfile
import unittest

ASSETS = Path(__file__).resolve().parents[1] / 'assets'

class LoginFlow(unittest.TestCase):
    def run_flow(self, mode, fail=False):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            log=root/'calls'
            for name,body in {
                'codex': '#!/bin/bash\nprintf "codex:%s\\n" "$*" >> "$CALLS"\nif [[ $1 == login ]]; then exit "${LOGIN_EXIT:-0}"; fi\n',
                'tmux': '#!/bin/bash\nprintf "tmux:%s\\n" "$*" >> "$CALLS"\n',
                'notify': '#!/bin/bash\nprintf "notify\\n" >> "$CALLS"\n',
            }.items():
                path=root/name;path.write_text(body);path.chmod(0o755)
            script=root/'login'
            script.write_text((ASSETS/'agent-device-login').read_text().replace('/usr/local/libexec/freq-ai-setup/agent-startup-notify',str(root/'notify')))
            script.chmod(0o755)
            env=dict(os.environ,PATH=str(root)+':/usr/bin:/bin',CALLS=str(log),LOGIN_EXIT='9' if fail else '0')
            result=subprocess.run([str(script),pwd.getpwuid(os.getuid()).pw_name,'/fixture/socket',mode],env=env,capture_output=True,text=True)
            calls=log.read_text().splitlines() if log.exists() else []
            return result,calls

    def test_failed_login_never_marks_or_launches(self):
        result,calls=self.run_flow('start',True)
        self.assertEqual(result.returncode,9)
        self.assertIn('codex:login --device-auth',calls)
        self.assertFalse(any('@freq_delivery_pane 1' in c or c.startswith('codex:--no-daemon') for c in calls))

    def test_fresh_login_launches_after_authentication(self):
        result,calls=self.run_flow('start')
        self.assertEqual(result.returncode,0,result.stderr)
        self.assertIn('@freq_delivery_pane 0',calls[0])
        self.assertEqual(calls[1],'codex:login --device-auth')
        marker=next(i for i,c in enumerate(calls) if '@freq_delivery_pane 1' in c)
        runtime=next(i for i,c in enumerate(calls) if c.startswith('codex:--no-daemon'))
        self.assertLess(marker,runtime)
        self.assertIn('notify',calls)

    def test_refresh_preserves_live_agent(self):
        result,calls=self.run_flow('refresh')
        self.assertEqual(result.returncode,0,result.stderr)
        self.assertEqual(calls,['codex:login --device-auth'])

    def test_invalid_mode_cannot_login(self):
        result,calls=self.run_flow('invalid')
        self.assertEqual(result.returncode,2)
        self.assertEqual(calls,[])

@unittest.skipUnless(os.geteuid()==0, 'root-owned boot configuration fixtures')
class BootFlow(unittest.TestCase):
    def run_boot(self, running=False, launch_exit=0, unsafe=False, agent='sample'):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);config=root/'config';(config/'agents.d').mkdir(parents=True)
            for name,body in {'site.conf':"FREQ_MASTER_USER=operator\nFREQ_MASTER_HOME=/operator\n",'coms.conf':"FREQ_COMS_TMUX_DIR=/fixture/tmux\n",'agents.d/sample.conf':"AGENT=sample\n"}.items():
                path=config/name;path.write_text(body);path.chmod(0o644)
            if unsafe:(config/'site.conf').chmod(0o666)
            log=root/'calls'
            sudo=root/'sudo';sudo.write_text('#!/bin/bash\nprintf "%s\\n" "$*" >> "$CALLS"\nif [[ $* == *list-sessions* ]]; then exit "${TMUX_EXIT}"; fi\nexit "${LAUNCH_EXIT}"\n');sudo.chmod(0o755)
            script=root/'boot';script.write_text((ASSETS/'agent-autostart').read_text().replace('/etc/freq-ai-setup',str(config)));script.chmod(0o755)
            env=dict(os.environ,PATH=str(root)+':/usr/bin:/bin',CALLS=str(log),TMUX_EXIT='0' if running else '1',LAUNCH_EXIT=str(launch_exit))
            result=subprocess.run([str(script),agent],env=env,capture_output=True,text=True)
            return result,log.read_text().splitlines() if log.exists() else []

    def test_preserves_existing_session(self):
        result,calls=self.run_boot(running=True)
        self.assertEqual(result.returncode,0,result.stderr)
        self.assertEqual(len(calls),1)
        self.assertIn('list-sessions',calls[0])

    def test_boot_runs_normal_launcher_as_operator(self):
        result,calls=self.run_boot()
        self.assertEqual(result.returncode,0,result.stderr)
        self.assertEqual(calls[-1],'-H -u operator -- /operator/agents/sample/sample-start')

    def test_failed_launcher_is_not_reported_successful(self):
        result,calls=self.run_boot(launch_exit=34)
        self.assertEqual(result.returncode,34)

    def test_unsafe_config_refuses_before_start(self):
        result,calls=self.run_boot(unsafe=True)
        self.assertEqual(result.returncode,2)
        self.assertEqual(calls,[])

    def test_invalid_agent_refuses_before_start(self):
        result,calls=self.run_boot(agent='../sample')
        self.assertEqual(result.returncode,2)
        self.assertEqual(calls,[])

if __name__=='__main__': unittest.main()
