"""Path layout of the zsh shlib installation."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from lion.shlib.bootstrap import LOCK_NAME, ORIGINAL_NAME
from lion.shlib.errors import ShlibError


@dataclass(frozen=True, slots=True)
class ShlibLayout:
    """Paths used by ``lion shlib`` below a home directory.

    Attributes:
        home: Home directory on which the command operates.
    """

    home: Path

    @property
    def root(self) -> Path:
        """Return the shlib root directory."""
        return self.home / ".shlib"

    @property
    def zshrc(self) -> Path:
        """Return the zsh configuration file."""
        return self.home / ".zshrc"

    @property
    def locks(self) -> Path:
        """Return the lock directory."""
        return self.root / "locks"

    @property
    def shlibs(self) -> Path:
        """Return the directory with sourced shlib files."""
        return self.root / "shlibs"

    @property
    def exports(self) -> Path:
        """Return the directory with exported values."""
        return self.root / "exports"

    @property
    def dash(self) -> Path:
        """Return the directory with user-maintained dash links."""
        return self.root / "dash"

    @property
    def redaction_key(self) -> Path:
        """Return the per-installation secret redaction key."""
        return self.root / ".redaction-key"

    @property
    def secret_prefixes(self) -> Path:
        """Return the user-maintained secret prefix overlay."""
        return self.root / "secret-prefixes.txt"

    def lock_for(self, name: str) -> Path:
        """Return the lock copy for a dash entry.

        Args:
            name: Direct, non-hidden dash entry name.

        Returns:
            The lock path below ``locks/``.
        """
        return self.locks / f"{name}.lock"

    @property
    def lock_file(self) -> Path:
        """Return the lock file that mirrors the generated ``.zshrc``."""
        return self.locks / LOCK_NAME

    @property
    def original(self) -> Path:
        """Return the copy of the former ``.zshrc``."""
        return self.shlibs / ORIGINAL_NAME

    @classmethod
    def from_option(cls, home: str | None) -> ShlibLayout:
        """Build a layout from the ``--home`` option.

        Args:
            home: Home directory given on the command line, or ``None`` to use
                the current user's home directory.

        Returns:
            The resolved layout.

        Raises:
            ShlibError: If the home directory cannot be determined.
        """
        if home is None:
            try:
                path = Path.home()
            except RuntimeError as exc:
                raise ShlibError(f"cannot determine the home directory: {exc}") from exc
        else:
            try:
                path = Path(home).expanduser()
            except (OSError, RuntimeError) as exc:
                raise ShlibError(f"cannot determine the home directory: {exc}") from exc
        try:
            return cls(path.resolve())
        except (OSError, RuntimeError) as exc:
            raise ShlibError(f"cannot resolve home directory {path}: {exc}") from exc
