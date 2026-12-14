"""Explicit trust configuration supplied by the evaluation service host."""

import re
from collections.abc import Mapping
from dataclasses import dataclass, field
from types import MappingProxyType

from cryptography.hazmat.primitives.asymmetric.rsa import RSAPublicKey

EDITOR = "Configuration.Manager"
ADMIN = "Allegro.Administrator"
READER = "Evaluation.PersonalData.Reader"


@dataclass(frozen=True, slots=True)
class Settings:
    environment: str
    tenant: str
    issuer: str
    audience: str
    tester_role: str
    keys: Mapping[str, RSAPublicKey] = field(repr=False)
    allow_real_personal_data: bool = False
    source_owners: Mapping[str, tuple[str, RSAPublicKey]] = field(default_factory=dict, repr=False)

    def __post_init__(self) -> None:
        if (
            not re.fullmatch(r"[A-Za-z0-9_-]{1,64}", self.environment)
            or not re.fullmatch(r"[A-Za-z0-9_-]{1,128}", self.tenant)
            or not self.issuer.strip()
            or not self.audience.strip()
            or not self.tester_role.strip()
            or self.tester_role in {EDITOR, ADMIN, READER}
            or not isinstance(self.allow_real_personal_data, bool)
            or not self.keys
            or any(not kid or key.key_size < 2048 for kid, key in self.keys.items())
        ):
            raise ValueError("invalid_evaluation_settings")
        object.__setattr__(self, "keys", MappingProxyType(dict(self.keys)))
        for issuer, key in self.source_owners.values():
            if (
                not issuer.strip()
                or issuer == self.issuer
                or key.key_size < 2048
                or key in self.keys.values()
            ):
                raise ValueError("invalid_source_owner")
        object.__setattr__(self, "source_owners", MappingProxyType(dict(self.source_owners)))
