import ipaddress
import os
import ssl
from datetime import UTC, datetime, timedelta
from pathlib import Path

from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.x509.oid import ExtendedKeyUsageOID, NameOID

directory = Path(".local/local-preview-tls")
directory.mkdir(parents=True, exist_ok=True, mode=0o700)
if directory.is_symlink() or directory.stat().st_uid != os.geteuid():
    raise ValueError("Lokale Zertifikate benötigen ein eigenes unverknüpftes Verzeichnis")
directory.chmod(0o700)
certificate_file, private_file = directory / "certificate.pem", directory / "private-key.pem"
if certificate_file.exists() or private_file.exists():
    if any(path.is_symlink() or not path.is_file() for path in [certificate_file, private_file]):
        raise ValueError("Lokales Zertifikat und Schlüssel müssen gemeinsam vorhanden sein")
    certificate = x509.load_pem_x509_certificate(certificate_file.read_bytes())
    key = serialization.load_pem_private_key(private_file.read_bytes(), password=None)
    if certificate.public_key().public_numbers() != key.public_key().public_numbers() or certificate.not_valid_after_utc <= datetime.now(UTC):
        raise ValueError("Lokales Zertifikat ist abgelaufen oder gehört zu einem anderen Schlüssel")
else:
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "Local dashboard preview")])
    now = datetime.now(UTC)
    certificate = (
        x509.CertificateBuilder()
        .subject_name(name)
        .issuer_name(name)
        .public_key(key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(now - timedelta(minutes=5))
        .not_valid_after(now + timedelta(days=365))
        .add_extension(x509.BasicConstraints(ca=True, path_length=0), critical=True)
        .add_extension(x509.KeyUsage(True, False, True, False, False, True, True, False, False), critical=True)
        .add_extension(x509.SubjectKeyIdentifier.from_public_key(key.public_key()), critical=False)
        .add_extension(x509.AuthorityKeyIdentifier.from_issuer_public_key(key.public_key()), critical=False)
        .add_extension(x509.ExtendedKeyUsage([ExtendedKeyUsageOID.SERVER_AUTH]), critical=False)
        .add_extension(
            x509.SubjectAlternativeName(
                [x509.DNSName("*.preview.localhost"), x509.DNSName("localhost"), x509.IPAddress(ipaddress.ip_address("127.0.0.1"))]
            ),
            critical=False,
        )
        .sign(key, hashes.SHA256())
    )
    secret = key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption())
    for path, content in [(private_file, secret), (certificate_file, certificate.public_bytes(serialization.Encoding.PEM))]:
        with path.open("xb") as destination:
            path.chmod(0o600)
            destination.write(content)
certificate_content = certificate.public_bytes(serialization.Encoding.PEM)
roots = Path(ssl.get_default_verify_paths().cafile).read_bytes()
trust_file = directory / "trust.pem"
if trust_file.is_symlink():
    raise ValueError("Lokaler Zertifikatspeicher darf keine Verknüpfung sein")
with trust_file.open("wb") as destination:
    trust_file.chmod(0o600)
    destination.write(roots + b"\n" + certificate_content)
print("Lokales Vorschau-Zertifikat und separater Vertrauensspeicher vorbereitet.")
