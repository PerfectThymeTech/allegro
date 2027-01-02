"""Frozen management startup settings read from `CALLER_*` environment variables.

Independent of the backend settings and free of live clients: local mode never discovers
credentials and needs no other setting. Live mode needs every management setting of the
application-settings contract; a missing or invalid one stops the start with one fixed reason code
and a message that never holds a value (the two secret settings arrive as Key Vault references that
the platform resolves). Content tracing is forbidden and validation errors hide their input.
`composition_fingerprint` ties a reviewed resource manifest to the settings it was reviewed under.
"""

import hashlib
import hmac
import json
import re
from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any, Literal, Self
from uuid import uuid4

from pydantic import AliasChoices, Field, SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

from management_app.page_registry import LEGACY, V2, Registry

REASON_CODES = (
    "settings_missing",
    "settings_invalid",
    "review_missing",
    "fingerprint_mismatch",
    "identity_unavailable",
    "store_unavailable",
    "key_invalid",
    "approval_needs_role",
    "approval_needs_drafts",
    "quality_gate_needs_evaluation",
    "quality_gate_needs_drafts",
    "version_move_needs_drafts",
)
GUID = re.compile(r"[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}")
ORIGIN = re.compile(r"https://[A-Za-z0-9]([A-Za-z0-9.-]*[A-Za-z0-9])?(:[0-9]{1,5})?/?")
REPOSITORY = re.compile(r"[A-Za-z0-9-]{1,39}/[A-Za-z0-9_.-]{1,100}")
ROLE = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,63}")
IDENTIFIER = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]{0,127}")
DATABASE = IDENTIFIER
BLOB_ORIGIN = re.compile(r"https://[a-z0-9]{3,24}\.blob\.core\.windows\.net")
KEY_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]{0,127}")
SCOPE = re.compile(r"api://[0-9a-fA-F-]{36}/\.default")
FINGERPRINT = re.compile(r"[0-9a-f]{64}")
PRIVATE_KEY = re.compile(
    r"-----BEGIN (EC |RSA )?PRIVATE KEY-----\s+[A-Za-z0-9+/=\s]+"
    r"-----END (EC |RSA )?PRIVATE KEY-----"
)


class StartupError(RuntimeError):
    """A start refusal carrying exactly one fixed reason code and never a value."""

    def __init__(self, code: str) -> None:
        super().__init__(code)
        self.code = code


@dataclass(frozen=True)
class Display:
    code: str
    name: str
    description: str
    tenant: str

    def __post_init__(self) -> None:
        for value in (self.code, self.name, self.description, self.tenant):
            if not value.strip():
                raise StartupError("settings_missing")
            if not value.isprintable() or value != value.strip():
                raise StartupError("settings_invalid")
        if self.code not in {"INT", "DEV", "TST", "PRD"}:
            raise StartupError("settings_invalid")


@dataclass(frozen=True)
class LiveSettings:
    azure_client_id: str
    review_reference: str
    reviewed_fingerprint: str
    cosmos_endpoint: str
    cosmos_database: str
    audit_retention_seconds: int
    tenant_id: str
    entra_client_id: str
    api_audience: str
    manager_role: str
    manager_scope: str
    test_role: str
    runtime_role: str
    management_origin: str
    public_origin: str
    runtime_endpoint: str
    runtime_audience: str
    runtime_client_id: str
    permit_issuer: str
    permit_audience: str
    signing_key_id: str
    entra_client_secret: str = field(repr=False)
    signing_key_pem: str = field(repr=False)
    recording_account: str | None = None
    recording_environment: str | None = None
    evaluation_storage: str | None = None
    notification_storage: str | None = None
    draft_storage: str | None = None
    approver_role: str | None = None
    draft_approval: str | None = None
    quality_gate: str | None = None
    mcp_servers: str | None = None
    version_move: str | None = None
    display: Display | None = field(default=None, repr=False)

    @property
    def recording_endpoint(self) -> str | None:
        if self.recording_account is None:
            return None
        return f"https://{self.recording_account}.blob.core.windows.net"

    @property
    def clip_endpoint(self) -> str | None:
        """The storage of audio clips; without one, evaluation has only text."""
        return None if self.evaluation_storage == "enabled" else self.evaluation_storage

    def non_secret(self) -> dict[str, str | int | Display | None]:
        """Every setting that is not a secret, for the reviewed-composition fingerprint."""
        return {
            name: value
            for name, value in self.__dict__.items()
            if name not in {"entra_client_secret", "signing_key_pem"}
        }


def _text(value: str | None) -> str:
    if value is None or not value.strip():
        raise StartupError("settings_missing")
    return value.strip()


def _match(pattern: re.Pattern[str], value: str | None) -> str:
    text = _text(value)
    if pattern.fullmatch(text) is None:
        raise StartupError("settings_invalid")
    return text


def _number(value: str | None, low: int, high: int) -> int:
    text = _text(value)
    if re.fullmatch(r"[0-9]{1,9}", text) is None or not low <= int(text) <= high:
        raise StartupError("settings_invalid")
    return int(text)


def _secret(value: SecretStr | None) -> str:
    return _text(value.get_secret_value() if value is not None else None)


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="CALLER_",
        frozen=True,
        extra="ignore",
        hide_input_in_errors=True,
    )

    mode: Literal["local", "live"] = "local"
    instance_id: str = Field(default_factory=lambda: uuid4().hex, pattern=r"^[a-f0-9]{32}$")
    trace_destination: Literal["memory"] = "memory"
    trace_include_content: bool = False
    # Live settings stay raw text so that a bad value gives a fixed reason code, never an echo.
    azure_client_id: str | None = Field(
        default=None, validation_alias=AliasChoices("AZURE_CLIENT_ID")
    )
    review_reference: str | None = None
    reviewed_fingerprint: str | None = None
    cosmos_endpoint: str | None = None
    cosmos_database: str | None = None
    audit_retention_seconds: str | None = None
    tenant_id: str | None = None
    entra_client_id: str | None = None
    entra_client_secret: SecretStr | None = Field(default=None, repr=False)
    api_audience: str | None = None
    manager_role: str | None = None
    manager_scope: str | None = None
    test_role: str | None = None
    runtime_role: str | None = None
    management_origin: str | None = None
    public_origin: str | None = None
    runtime_endpoint: str | None = None
    runtime_audience: str | None = None
    runtime_client_id: str | None = None
    permit_issuer: str | None = None
    permit_audience: str | None = None
    signing_key_id: str | None = None
    signing_key_pem: SecretStr | None = Field(default=None, repr=False)
    recording_account: str | None = None
    recording_environment: str | None = None
    evaluation_storage: str | None = Field(default=None, repr=False)
    notification_storage: str | None = Field(default=None, repr=False)
    draft_storage: str | None = Field(default=None, repr=False)
    approver_role: str | None = Field(default=None, repr=False)
    draft_approval: str | None = Field(default=None, repr=False)
    quality_gate: str | None = Field(default=None, repr=False)
    mcp_servers: str | None = Field(default=None, repr=False)
    version_move: str | None = Field(default=None, repr=False)
    management_shell: str = Field(default="legacy", repr=False)
    environment_code: str | None = Field(default=None, repr=False)
    environment_name: str | None = Field(default=None, repr=False)
    environment_description: str | None = Field(default=None, repr=False)
    tenant_display_name: str | None = Field(default=None, repr=False)

    @model_validator(mode="after")
    def validate_privacy(self) -> Self:
        if self.trace_include_content:
            raise ValueError("trace_content_forbidden")
        return self

    def release_registry(self) -> Registry:
        """Resolve only the deployed choice, never the offline review or test registry."""
        if self.management_shell == "legacy":
            return LEGACY
        if self.management_shell != "v2" or self.mode != "live":
            raise StartupError("settings_invalid")
        if self._display().code != "INT":
            raise StartupError("settings_invalid")
        return V2

    def _check_optional_settings(self) -> None:
        evaluation = self.evaluation_storage
        if (
            self.notification_storage not in {None, "enabled"}
            or self.draft_storage not in {None, "enabled"}
            or self.mcp_servers not in {None, "enabled"}
            or (
                evaluation not in {None, "enabled"}
                and BLOB_ORIGIN.fullmatch(evaluation or "") is None
            )
        ):
            raise StartupError("settings_invalid")

    def _check_approval(self) -> None:
        role = self.approver_role
        others = {self.manager_role, self.test_role, self.runtime_role}
        if (role is not None and (ROLE.fullmatch(role) is None or role in others)) or (
            self.draft_approval not in (None, "required")
        ):
            raise StartupError("settings_invalid")
        if self.draft_approval is not None:
            # Only the disposable test host serves approvals, also where drafts are on.
            raise StartupError("approval_needs_drafts" if role else "approval_needs_role")

    def _check_drafts(self, *, drafts: bool) -> None:
        if self.version_move is not None:
            if REPOSITORY.fullmatch(self.version_move) is None:
                raise StartupError("settings_invalid")
            if not drafts:
                raise StartupError("version_move_needs_drafts")
        if self.quality_gate is None:
            return
        if self.quality_gate != "required":
            raise StartupError("settings_invalid")
        if self.evaluation_storage is None:
            raise StartupError("quality_gate_needs_evaluation")
        if not drafts:
            raise StartupError("quality_gate_needs_drafts")

    def _display(self) -> Display:
        return Display(
            code=self.environment_code or "",
            name=self.environment_name or "",
            description=self.environment_description or "",
            tenant=self.tenant_display_name or "",
        )

    def live(self, *, reviewable: bool = False, registry: Registry | None = None) -> LiveSettings:
        """Validate every live setting; raises `StartupError` with one fixed reason code.

        `reviewable` skips what a reviewer cannot hold before the apply (the review reference, the
        reviewed fingerprint and the two secrets) so the fingerprint tool can run on the rest.
        """
        client = _match(GUID, self.azure_client_id)
        reference = (self.review_reference or "").strip()
        reviewed = (self.reviewed_fingerprint or "").strip()
        origins = {_match(ORIGIN, self.management_origin).rstrip("/")}
        origins.add(_match(ORIGIN, self.public_origin).rstrip("/"))
        if len(origins) != 1:
            raise StartupError("settings_invalid")
        pem = ""
        if not reviewable:
            if not reference:
                raise StartupError("review_missing")
            if IDENTIFIER.fullmatch(reference) is None:
                raise StartupError("settings_invalid")
            reviewed = _text(reviewed)
            if FINGERPRINT.fullmatch(reviewed) is None:
                raise StartupError("settings_invalid")
            pem = _secret(self.signing_key_pem)
            if len(pem) > 8192 or PRIVATE_KEY.fullmatch(pem) is None:
                raise StartupError("key_invalid")
        account = self.recording_account or None
        environment = self.recording_environment or None
        if account or environment:
            if not account or not environment:
                raise StartupError("settings_missing")
            if environment not in {"int", "dev", "tst", "prd"} or not re.fullmatch(
                r"[a-z0-9]{3,24}", account
            ):
                raise StartupError("settings_invalid")
        self._check_optional_settings()
        self._check_approval()
        selected = registry if registry is not None else self.release_registry()
        # The older console has no drafts, so it can't require the result or move a version.
        self._check_drafts(drafts=selected.v2 and self.draft_storage is not None)
        return LiveSettings(
            azure_client_id=client,
            review_reference=reference,
            reviewed_fingerprint=reviewed,
            cosmos_endpoint=_match(ORIGIN, self.cosmos_endpoint),
            cosmos_database=_match(DATABASE, self.cosmos_database),
            audit_retention_seconds=_number(self.audit_retention_seconds, 3600, 315_360_000),
            tenant_id=_match(GUID, self.tenant_id),
            entra_client_id=_match(GUID, self.entra_client_id),
            api_audience=_match(GUID, self.api_audience),
            manager_role=_match(ROLE, self.manager_role),
            manager_scope=_match(SCOPE, self.manager_scope),
            test_role=_match(ROLE, self.test_role),
            runtime_role=_match(ROLE, self.runtime_role),
            management_origin=_match(ORIGIN, self.management_origin),
            public_origin=_match(ORIGIN, self.public_origin),
            runtime_endpoint=_match(ORIGIN, self.runtime_endpoint),
            runtime_audience=_match(GUID, self.runtime_audience),
            runtime_client_id=_match(GUID, self.runtime_client_id),
            permit_issuer=_match(ORIGIN, self.permit_issuer),
            permit_audience=_match(ORIGIN, self.permit_audience),
            signing_key_id=_match(KEY_ID, self.signing_key_id),
            entra_client_secret="" if reviewable else _secret(self.entra_client_secret),
            signing_key_pem=pem,
            recording_account=account,
            recording_environment=environment,
            evaluation_storage=self.evaluation_storage,
            # The older console has none of these, so there these settings change nothing.
            notification_storage=self.notification_storage if selected.v2 else None,
            draft_storage=self.draft_storage if selected.v2 else None,
            approver_role=self.approver_role if selected.v2 else None,
            draft_approval=self.draft_approval,
            quality_gate=self.quality_gate,
            mcp_servers=self.mcp_servers if selected.v2 else None,
            version_move=self.version_move,
            display=self._display() if selected.v2 else None,
        )

    def require_fingerprint(self, computed: str) -> None:
        """Refuse the start when the computed fingerprint differs from the reviewed one."""
        reviewed = self.live().reviewed_fingerprint
        if not hmac.compare_digest(reviewed.encode(), computed.encode()):
            raise StartupError("fingerprint_mismatch")

    def validate_startup(self) -> None:
        if self.mode == "live":
            self.live()
        else:
            self._check_optional_settings()
            self._check_approval()
            self._check_drafts(drafts=False)
            self.release_registry()

    def composition_fingerprint(self, manifest: Mapping[str, Any]) -> str:
        value = {
            "mode": self.mode,
            "trace_destination": self.trace_destination,
            "trace_include_content": self.trace_include_content,
            "manifest": dict(manifest),
        }
        return hashlib.sha256(
            json.dumps(value, sort_keys=True, separators=(",", ":")).encode()
        ).hexdigest()
