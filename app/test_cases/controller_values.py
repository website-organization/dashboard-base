import hashlib
import io
import json
import tarfile


def artifact(**changes):
    return {"slug": "own-unit-site", "commit": "a" * 40, "sequence": 1, "source_tree": "b" * 40, "archive_sha256": "c" * 64, **changes}


def capacity(**changes):
    return {
        "generation": 1,
        "reservation_id": 1,
        "artifact_bytes": 32 * 1024 * 1024,
        "reserved_bytes": 128 * 1024 * 1024,
        "server_version": 1,
        "authorization": "a" * 64,
        "policy_version": 2,
        **changes,
    }


def domain_record(**changes):
    return {
        "version": 3,
        "generation": 1,
        "hostname": "own-unit-shop.example.org",
        "enabled": True,
        "artifact": artifact(),
        "server_id": "server1",
        "capacity": capacity(),
        **changes,
    }


def registry_entry(record, owner="a" * 64):
    return "customer-domains/" + owner + ".json", "100644", json.dumps(record).encode()


def archive_package(directory, entries=None, descriptor=None):
    descriptor = descriptor or artifact()
    metadata = {key: descriptor[key] for key in ["slug", "commit", "sequence", "source_tree"]} | {"version": 1}
    contents = [("index.html", b"<h1>Own isolated website</h1>"), (".website-release.json", json.dumps(metadata).encode())]
    archive = directory / "own-release.tar"
    with tarfile.open(archive, "w:") as package:
        for name, value in contents if entries is None else entries:
            member = tarfile.TarInfo(name)
            if isinstance(value, bytes):
                member.size = len(value)
                package.addfile(member, io.BytesIO(value))
            else:
                member.type, member.linkname = value
                package.addfile(member)
    return archive, {**descriptor, "archive_sha256": hashlib.sha256(archive.read_bytes()).hexdigest()}
