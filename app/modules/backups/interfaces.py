"""Storage operations required by local backup workflows."""

from pathlib import Path
from typing import Protocol


class SnapshotStorage(Protocol):
    """Create and validate an isolated finance database image."""

    def snapshot(self, source: Path, destination: Path) -> None: ...

    def validate(self, database: Path) -> None: ...


class EncryptedArchiveStore(Protocol):
    """Transfer versioned ciphertext by archive name."""

    def upload(self, archive: Path) -> None: ...

    def download(self, name: str, destination: Path) -> None: ...


class ArchiveEncryption(Protocol):
    """Encrypt snapshots and decrypt them for isolated restore."""

    def encrypt(self, source: Path, destination: Path, recipient: str) -> None: ...

    def decrypt(self, source: Path, destination: Path, identity: Path) -> None: ...
