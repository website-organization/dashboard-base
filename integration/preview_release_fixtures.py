import shlex

from app.database import database
from app.models import WebsiteBuild
from app.preview_requirements import required_build_checks
from app.website_test_source import website_source
from integration.build_fixtures import ActualBuildCase

release_program = """
import json,os,shutil,subprocess,sys
from pathlib import Path
slug=sys.argv[1]
commit=os.environ['SITE_RELEASE_COMMIT']
sequence=int(os.environ['SITE_RELEASE_SEQUENCE'])
root=Path('dist')/slug
root.mkdir(parents=True,exist_ok=True)
shutil.copyfile(Path('all_websites')/slug/'index.html',root/'index.html')
tree=subprocess.check_output(['git','rev-parse',commit+':all_websites/'+slug],text=True).strip()
(root/'.website-release.json').write_text(json.dumps(dict(version=1,slug=slug,commit=commit,sequence=sequence,source_tree=tree)))
"""


class PreviewReleaseCase(ActualBuildCase):
    def setUp(self):
        super().setUp()
        self.storage = self.directory / "own-preview-storage"
        self.storage.mkdir()
        identity, hosts = self.directory / "own-not-a-real-key", self.directory / "own-not-real-hosts"
        identity.write_text("Own isolated placeholder, never sent to SSH")
        identity.chmod(0o600)
        hosts.write_text("Own isolated placeholder, never sent to SSH")
        self.application.config.update(
            WEBSITE_STORAGE_DIRECTORY=str(self.storage),
            WEBSITE_PUBLISH_KEY_FILE=str(identity),
            WEBSITE_PUBLISH_HOSTS_FILE=str(hosts),
            WEBSITE_PUBLISH_HOST="own.invalid",
            WEBSITE_PUBLISH_USER="own-local-fixture",
            WEBSITE_PUBLISH_PORT="22",
            WEBSITE_PUBLISH_STORAGE_DIRECTORY=str(self.storage),
        )
        program = self.seed / "scripts/own-release.py"
        program.parent.mkdir(exist_ok=True)
        program.write_text(release_program)
        publisher = website_source()[0] / "scripts/publish.py"
        justfile = self.seed / "justfile"
        justfile.write_text(
            justfile.read_text().replace("build-site slug:", "old-build-site slug:")
            + "\nrelease-sequence commit:\n    git rev-list --count {{commit}}\n"
            + "\nbuild-site slug:\n    python3 scripts/own-release.py {{slug}}\n"
            + "\npublish-site slug version sequence:\n    python3 "
            + shlex.quote(str(publisher))
            + " {{slug}} {{version}} "
            + shlex.quote(str(self.storage))
            + " {{sequence}}\n"
        )
        self.commit_seed("Own deterministic versioned artifact fixture and local publisher boundary")
        build = database.session.get(WebsiteBuild, self.progress.build_id)
        checks = dict.fromkeys(required_build_checks(build) - {"selective_build"}, "PASSED")
        self.progress.state.pop("source_function_policy", None)
        self.progress.save("VALIDATED", checks=checks)
