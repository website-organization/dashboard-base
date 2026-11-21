from app.agent_errors import CodexTimeout
from app.agent_files import AgentFileError
from integration.agent_process_fixture import NativeAgentCase


class GenerationDocumentInputCases(NativeAgentCase):
    def setUp(self):
        super().setUp()
        bridge = (
            "if 'manifest' in prompt:\n"
            " transport=prompt\n"
            " setting=next(a.split('=',1)[1] for a in arguments if a.startswith('mcp_servers.original_documents.args='))\n"
            " server=subprocess.Popen([sys.executable,*json.loads(setting)],stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True)\n"
            " documents={}\n"
            " try:\n"
            "  for entry in prompt['manifest']['documents']:\n"
            "   offset=0;parts=[]\n"
            "   while offset<entry['characters']:\n"
            "    if configuration.get('document_mode')=='partial':limit=1\n"
            "    else:limit=131072\n"
            "    query={'id':1,'method':'tools/call','params':{'name':'read_source_documents',"
            "'arguments':{'requests':[{'id':entry['id'],'offset':offset,'limit':limit}]}}}\n"
            "    server.stdin.write(json.dumps(query)+'\\n');server.stdin.flush()\n"
            "    response=json.loads(server.stdout.readline())\n"
            "    part=json.loads(response['result']['content'][0]['text'])[0]\n"
            "    parts.append(part['content']);offset=part['end']\n"
            "    if configuration.get('document_mode')=='partial':break\n"
            "   if configuration.get('document_mode')!='partial':documents[entry['id']]=json.loads(''.join(parts))\n"
            " finally:\n"
            "  server.stdin.close();server.wait(timeout=5)\n"
            " def restore(node):\n"
            "  if 'document' in node:return restore(documents[node['document']])\n"
            "  if 'literal' in node:return node['literal']\n"
            "  if 'array' in node:return [restore(child) for child in node['array']]\n"
            "  return {key:restore(child) for key,child in node['object'].items()}\n"
            " if configuration.get('document_mode')!='partial':prompt=restore(transport['manifest']['root'])\n"
            " if configuration.get('document_mode')=='changed':\n"
            "  entry=transport['manifest']['documents'][0]\n"
            "  own=pathlib.Path(json.loads(setting)[1]).parent/entry['path']\n"
            "  own.write_bytes(own.read_bytes()+b' ')\n"
        )
        program = self.binary.read_text().replace("observed={'arguments':", bridge + "observed={'arguments':")
        self.binary.write_text(program)
        self.brief["requested_changes"] = "Eigene vollständige öffentliche Quelle äö中 / <untrusted> " * 22000

    def test_large_native_generation_reads_its_bound_documents_completely_and_preserves_all_input(self):
        before = self.workspace.fingerprint()
        result = self.generate()
        self.assertEqual(result["files"], [{"path": "index.html", "content": "Own generated website"}])
        observed = self.observed()
        self.assertEqual(observed["prompt"]["brief"], self.brief)
        self.assertEqual(observed["prompt"]["website_files"], self.workspace.snapshot())
        self.assertEqual(self.workspace.fingerprint(), before)
        self.assertIn('mcp_servers.original_documents.enabled_tools=["read_source_documents"]', observed["arguments"])
        self.assertIn("permissions.website-agent.network.enabled=false", observed["arguments"])
        self.assertIn("features.shell_tool=false", observed["arguments"])
        self.assertFalse(list(self.workspace.root.glob("generation-documents-*")))
        self.assertEqual(self.generate(), result)
        self.assertFalse(list(self.workspace.root.glob("generation-documents-*")))

    def test_partial_native_document_reads_cannot_return_success_and_private_files_are_cleaned(self):
        self.configure(document_mode="partial")
        before = self.workspace.fingerprint()
        with self.assertRaisesRegex(AgentFileError, "vollständig gelesen"):
            self.generate()
        self.assertIn("manifest", self.observed()["prompt"])
        self.assertEqual(self.workspace.fingerprint(), before)
        self.assertFalse(list(self.workspace.root.glob("generation-documents-*")))

    def test_changed_native_document_bytes_cannot_be_accepted_after_complete_reads(self):
        self.configure(document_mode="changed")
        with self.assertRaisesRegex(AgentFileError, "verändert"):
            self.generate()
        self.assertEqual(self.observed()["prompt"]["brief"], self.brief)
        self.assertFalse(list(self.workspace.root.glob("generation-documents-*")))

    def test_large_native_generation_timeout_terminates_descendants_and_cleans_private_documents(self):
        self.configure(mode="timeout")
        with self.assertRaises(CodexTimeout):
            self.generate(timeout=15)
        self.own_children(self.directory / "own-children.json")
        self.assertFalse(list(self.workspace.root.glob("generation-documents-*")))
