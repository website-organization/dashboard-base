import json
import sys
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from flask import Flask
from PIL import Image

from app.agent_assessment import assess_source_functions
from app.assessment_images import MissingImageInspection


class ImageInspectionProcessCases(TestCase):
    def setUp(self):
        temporary = TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.binary = self.root / "own-image-cli"
        self.binary.write_text(
            "#!" + sys.executable + "\n"
            "import json,pathlib,subprocess,sys\n"
            "root=pathlib.Path(__file__).parent;args=sys.argv[1:];prompt=json.loads(sys.stdin.read())\n"
            "setting=next(a.split('=',1)[1] for a in args if a.startswith('mcp_servers.original_documents.args='))\n"
            "interpreter=json.loads(next(a.split('=',1)[1] for a in args if a.startswith('mcp_servers.original_documents.command=')))\n"
            "server=subprocess.Popen([interpreter,*json.loads(setting)],stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True)\n"
            "def call(name,arguments):\n"
            " request={'id':1,'method':'tools/call','params':{'name':name,'arguments':arguments}}\n"
            " server.stdin.write(json.dumps(request)+'\\n');server.stdin.flush()\n"
            " response=json.loads(server.stdout.readline());return response['result']['content']\n"
            "try:\n"
            " for entry in prompt.get('manifest',{}).get('documents',[]):\n"
            "  offset=0\n"
            "  while offset<entry['characters']:\n"
            "   content=call('read_source_documents',{'requests':[{'id':entry['id'],'offset':offset}]})\n"
            "   offset=json.loads(content[0]['text'])[0]['end']\n"
            " if 'image_catalogue' in prompt.get('manifest',{}):\n"
            "  listing=call('list_source_images',{});assert json.loads(listing[0]['text'])['total']==1\n"
            "  preview=call('inspect_source_images',{});assert [x['type'] for x in preview]==['text','image']\n"
            " if (root/'mode').read_text()=='inspect':\n"
            "  content=call('inspect_source_image',{'image':0,'box':[0,0,2,2],'rotation':90,'scale':2})\n"
            "  (root/'received-types.json').write_text(json.dumps([entry['type'] for entry in content]))\n"
            "finally:\n"
            " server.stdin.close();server.wait(timeout=5)\n"
            "pathlib.Path(args[args.index('--output-last-message')+1]).write_text(json.dumps({'approved':True}))\n"
        )
        self.binary.chmod(0o700)
        stream = BytesIO()
        Image.new("RGB", (4, 3), "blue").save(stream, format="PNG")
        self.image = stream.getvalue()
        self.application = Flask(__name__)
        self.application.config.update(CODEX_BINARY=str(self.binary), CODEX_HOME=str(self.root), CODEX_TIMEOUT=15)
        self.application.config["WEBSITE_RUNNER_DIRECTORY"] = str(self.root)
        self.prompt = {"instructions": "Read own image", "required_image_inspection": True}

    def test_positive_native_response_without_required_image_inspection_is_rejected(self):
        (self.root / "mode").write_text("skip")
        with self.application.app_context(), self.assertRaises(MissingImageInspection):
            assess_source_functions(self.prompt, {"type": "object"}, [self.image])
        self.assertFalse(list(self.root.glob("source-functions-*")))

    def test_native_stdio_image_inspection_allows_verified_response_and_cleans_private_files(self):
        (self.root / "mode").write_text("inspect")
        for document_input in (False, True):
            with self.subTest(document_input=document_input), self.application.app_context():
                self.assertEqual(assess_source_functions(self.prompt, {"type": "object"}, [self.image], document_input), {"approved": True})
        self.assertEqual(json.loads((self.root / "received-types.json").read_text()), ["text", "image"])
        self.assertFalse(list(self.root.glob("source-functions-*")))

    def test_native_catalogue_inspection_is_served_without_attaching_original_images(self):
        (self.root / "mode").write_text("inspect")
        with self.application.app_context():
            answer = assess_source_functions(
                self.prompt, {"type": "object"}, image_catalogue=lambda: iter([(self.image, {"url": "https://own.invalid/image.png"})])
            )
        self.assertEqual(answer, {"approved": True})
        self.assertEqual(json.loads((self.root / "received-types.json").read_text()), ["text", "image"])
        self.assertFalse(list(self.root.glob("source-functions-*")))
