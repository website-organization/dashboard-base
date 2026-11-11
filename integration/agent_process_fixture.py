import json
import sys

from app.agent_cli import generate_changes
from app.agent_workspace import AgentWorkspace
from integration.process_fixtures import NativeProcessCase


class NativeAgentCase(NativeProcessCase):
    def setUp(self):
        super().setUp()
        self.workspace = AgentWorkspace(self.directory / "own-workspace", "own-agent")
        (self.workspace.site / "index.html").write_text("Own original website")
        self.brief = {"slug": self.workspace.slug, "source_url": "https://own-source.example.invalid/"}
        self.authentication = self.directory / "own-authentication"
        self.authentication.mkdir(mode=0o700)
        self.binary = self.directory / "own-agent-cli"
        program = (
            "import json,os,pathlib,subprocess,sys,time\n"
            "root=pathlib.Path(__file__).parent\n"
            "configuration=json.loads((root/'fixture.json').read_text())\n"
            "arguments=sys.argv[1:]\n"
            "if 'login' in arguments:\n"
            " print(configuration.get('login','Logged in using ChatGPT'))\n"
            " raise SystemExit(configuration.get('login_exit',0))\n"
            "prompt=json.loads(sys.stdin.read())\n"
            "observed={'arguments':arguments,'prompt':prompt,'cwd':os.getcwd(),'authentication':os.environ.get('CODEX_HOME'),"
            "'foreign_secret_present':'OWN_RUNNER_SECRET' in os.environ}\n"
            "(root/'observed.json').write_text(json.dumps(observed))\n"
            "mode=configuration.get('mode','valid')\n"
            "if mode=='timeout':\n"
            " child=subprocess.Popen([sys.executable,'-c','import time;time.sleep(60)'])\n"
            " value={'parent':os.getpid(),'child':child.pid,'group':os.getpgrp(),'directory':str(root)}\n"
            " (root/'own-children.json').write_text(json.dumps(value))\n"
            " time.sleep(60)\n"
            "if mode=='failed':\n"
            " sys.stderr.write(configuration.get('diagnostic','own execution failure'))\n"
            " raise SystemExit(3)\n"
            "output=pathlib.Path(arguments[arguments.index('--output-last-message')+1])\n"
            "if mode=='missing':raise SystemExit(0)\n"
            "if mode=='directory':output.mkdir();raise SystemExit(0)\n"
            "if mode=='linked':output.symlink_to(root/'own-protected.json');raise SystemExit(0)\n"
            "if mode=='mutate':(pathlib.Path.cwd()/'all_websites/own-agent/index.html').write_text('Own forbidden mutation')\n"
            "response=configuration.get('response',{'files':[{'path':'index.html','content':'Own generated website'}],'delete':[],'media':[]})\n"
            "content=json.dumps(response).encode()\n"
            "if mode=='invalid-json':content=b'{'\n"
            "if mode=='invalid-unicode':content=b'\\xff'\n"
            "if 'size' in configuration:content+=b' '*max(0,configuration['size']-len(content))\n"
            "output.write_bytes(content)\n"
        )
        self.binary.write_text("#!" + sys.executable + "\n" + program)
        self.binary.chmod(0o700)
        self.configure()

    def configure(self, **values):
        (self.directory / "fixture.json").write_text(json.dumps(values))

    def generate(self, **options):
        return generate_changes(self.workspace, self.brief, str(self.binary), str(self.authentication), **options)

    def observed(self):
        return json.loads((self.directory / "observed.json").read_text())
