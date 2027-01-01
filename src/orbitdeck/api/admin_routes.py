"""Local admin UI routes and APIs."""

from collections.abc import Awaitable, Callable, Mapping
from pathlib import Path
from time import perf_counter
from typing import Literal

import httpx
from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Query,
    Request,
    Response,
)
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse
from loguru import logger
from pydantic import BaseModel, Field

from orbitdeck.application.antigravity_models import models_to_test
from orbitdeck.application.connected_accounts import (
    ConnectedAccountLoginMode,
)
from orbitdeck.application.errors import ApplicationError
from orbitdeck.application.lineup import recommended_lineup
from orbitdeck.application.model_catalog import read_model_catalog, shown_by_filter
from orbitdeck.application.model_metadata import ProviderModelRefreshResult
from orbitdeck.application.model_recommendation import (
    Health,
    best_by_provider,
    is_chat_model,
    offered_from_infos,
    recommend,
    without_paid_extras,
)
from orbitdeck.config.admin.custom_providers import CustomProviderMutation
from orbitdeck.config.admin.manifest import FIELD_BY_KEY
from orbitdeck.config.errors import ConfigConflictError
from orbitdeck.config.provider_catalog import (
    PROVIDER_CATALOG,
    ProviderAuthKind,
)
from orbitdeck.core.json_types import JsonObject, JsonValue
from orbitdeck.core.version import package_version

from .admin_security import require_admin_page, require_loopback_admin
from .dependencies import get_services
from .model_probe import probe_models
from .ports import ApiServices, ExtensionPluginAction

router = APIRouter()

STATIC_DIR = Path(__file__).resolve().parent / "admin_static"
PACKAGE_ASSETS_DIR = Path(__file__).resolve().parent.parent / "assets"
_ADMIN_ASSET_VERSION_PLACEHOLDER = "__OD_VERSION__"
_ADMIN_ASSET_MEDIA_TYPES = {
    ".js": "text/javascript",
    ".css": "text/css",
    ".svg": "image/svg+xml",
    ".png": "image/png",
}
_ADMIN_ASSET_FILENAMES = frozenset(
    {
        "admin.css",
        "admin.js",
        "lineup.js",
        "dashboard.js",
        "plugins.js",
        "provider_test.js",
        "form_controls.js",
        "app-icon.svg",
        "model_combobox.js",
        "api_key_editor.js",
        *(
            f"providers/{provider.logo_filename}"
            for provider in PROVIDER_CATALOG.values()
        ),
        # The lineup shows each name with the logo of the company it refers to.
        "providers/claude-color.svg",
        "providers/gemini-color.svg",
        "providers/openai.svg",
        "providers/gateway.svg",
    }
)
_LOCAL_PROVIDER_CHECK_FAILURE_MESSAGE = (
    "Could not connect. Verify the URL and that the local provider is running."
)


class AdminConfigPayload(BaseModel):
    """Partial config update submitted by the admin UI."""

    values: JsonObject = Field(default_factory=dict, repr=False)
    custom_provider: CustomProviderMutation | None = None


class ConnectedAccountLoginPayload(BaseModel):
    """Interactive connected-account login selection."""

    mode: ConnectedAccountLoginMode | None = None


def _asset_path(filename: str) -> Path:
    asset_dir = PACKAGE_ASSETS_DIR if filename == "app-icon.svg" else STATIC_DIR
    path = asset_dir / filename
    if not path.is_file():
        raise HTTPException(status_code=404, detail="Admin asset not found")
    return path


def _asset_response(filename: str) -> FileResponse:
    path = _asset_path(filename)
    return FileResponse(path, media_type=_ADMIN_ASSET_MEDIA_TYPES[path.suffix])


def admin_page_response() -> HTMLResponse:
    template = _asset_path("index.html").read_text(encoding="utf-8")
    return HTMLResponse(
        template.replace(_ADMIN_ASSET_VERSION_PLACEHOLDER, package_version())
    )


@router.get("/admin", include_in_schema=False)
@router.get("/admin/lineup", include_in_schema=False)
@router.get("/admin/backups", include_in_schema=False)
@router.get("/admin/keys", include_in_schema=False)
@router.get("/admin/plugins", include_in_schema=False)
@router.get("/admin/settings", include_in_schema=False)
def admin_page(request: Request):
    require_loopback_admin(request)
    return admin_page_response()


@router.get("/admin/assets/{version}/{filename:path}", include_in_schema=False)
async def admin_asset(version: str, filename: str, request: Request):
    require_loopback_admin(request)
    if version != package_version() or filename not in _ADMIN_ASSET_FILENAMES:
        raise HTTPException(status_code=404, detail="Admin asset not found")
    return _asset_response(filename)


@router.get("/admin/api/config")
async def get_admin_config(
    request: Request, services: ApiServices = Depends(get_services)
):
    require_loopback_admin(request)
    return await services.admin.admin_config()


@router.post("/admin/api/config/apply")
async def apply_admin_config(
    payload: AdminConfigPayload,
    request: Request,
    services: ApiServices = Depends(get_services),
):
    require_loopback_admin(request)
    try:
        if payload.custom_provider is not None:
            return await services.admin.apply_admin_config(
                _filtered_values(payload.values), payload.custom_provider
            )
        return await services.admin.apply_admin_config(_filtered_values(payload.values))
    except ConfigConflictError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from None


@router.get("/admin/api/status")
async def admin_status(
    request: Request,
    response: Response,
    services: ApiServices = Depends(get_services),
):
    require_loopback_admin(request)
    # A local Admin page may reconnect after Apply changes the listening port.
    # The existing security check admits only loopback callers and origins.
    if origin := request.headers.get("origin"):
        response.headers["Access-Control-Allow-Origin"] = origin
        response.headers["Vary"] = "Origin"
    return await services.admin.admin_status()


@router.get("/admin/api/providers/{provider_id}/local-status")
async def local_provider_status(
    provider_id: str, request: Request, services: ApiServices = Depends(get_services)
):
    require_loopback_admin(request)
    descriptor = PROVIDER_CATALOG.get(provider_id)
    if descriptor is None or not descriptor.local:
        raise HTTPException(status_code=404, detail="Local provider not found")
    # Probe the endpoint model discovery calls, not the URL as typed.
    base_url = services.admin.local_api_base(provider_id)
    return await _check_local_provider(provider_id, base_url or "")


@router.post("/admin/api/providers/{provider_id}/test")
async def test_provider(
    provider_id: str,
    request: Request,
    services: ApiServices = Depends(get_services),
):
    require_loopback_admin(request)
    return await services.admin.test_provider(provider_id)


@router.get("/admin/api/providers/{provider_id}/auth")
async def connected_account_status(
    provider_id: str,
    request: Request,
    services: ApiServices = Depends(get_services),
):
    require_loopback_admin(request)
    _require_connected_account_provider(provider_id)
    status = await services.admin.connected_account_status(provider_id)
    return _no_store(status.as_dict())


@router.post("/admin/api/providers/{provider_id}/auth/login")
async def start_connected_account_login(
    provider_id: str,
    payload: ConnectedAccountLoginPayload,
    request: Request,
    services: ApiServices = Depends(get_services),
):
    require_loopback_admin(request)
    _require_connected_account_provider(provider_id)
    account = await services.admin.connected_account_status(provider_id)
    mode = payload.mode or account.default_login_mode
    if mode not in account.supported_login_modes:
        raise HTTPException(
            status_code=422,
            detail="Login mode is not supported by this provider.",
        )
    try:
        status = await services.admin.start_connected_account_login(provider_id, mode)
    except Exception as exc:
        raise HTTPException(
            status_code=502,
            detail=(f"Could not start connected-account login ({type(exc).__name__})."),
        ) from exc
    return _no_store(status.as_dict())


@router.post("/admin/api/providers/{provider_id}/auth/cancel")
async def cancel_connected_account_login(
    provider_id: str,
    request: Request,
    services: ApiServices = Depends(get_services),
):
    require_loopback_admin(request)
    _require_connected_account_provider(provider_id)
    status = await services.admin.cancel_connected_account_login(provider_id)
    return _no_store(status.as_dict())


@router.delete("/admin/api/providers/{provider_id}/auth")
async def disconnect_connected_account(
    provider_id: str,
    request: Request,
    services: ApiServices = Depends(get_services),
):
    require_loopback_admin(request)
    _require_connected_account_provider(provider_id)
    status = await services.admin.disconnect_connected_account(provider_id)
    return _no_store(status.as_dict())


@router.get("/admin/api/models")
async def models(
    request: Request,
    services: ApiServices = Depends(get_services),
):
    require_loopback_admin(request)
    return _model_options(services)


@router.get("/admin/api/usage")
async def token_usage(request: Request, services: ApiServices = Depends(get_services)):
    require_loopback_admin(request)
    return _no_store(await services.admin.usage())


@router.get("/admin/api/lineup")
async def lineup(request: Request, services: ApiServices = Depends(get_services)):
    require_loopback_admin(request)
    return _no_store(await services.admin.lineup())


@router.get("/admin/api/integrations/antigravity")
async def antigravity_status(
    request: Request, services: ApiServices = Depends(get_services)
):
    require_loopback_admin(request)
    return await _integration_response(services.integrations.antigravity_status)


@router.post("/admin/api/integrations/antigravity/connect")
async def connect_antigravity(
    request: Request, services: ApiServices = Depends(get_services)
):
    require_loopback_admin(request)
    return await _integration_response(services.integrations.connect_antigravity)


@router.post("/admin/api/integrations/antigravity/disconnect")
async def disconnect_antigravity(
    request: Request, services: ApiServices = Depends(get_services)
):
    require_loopback_admin(request)
    return await _integration_response(services.integrations.disconnect_antigravity)


@router.post("/admin/api/integrations/antigravity/restart")
async def restart_antigravity(
    request: Request, services: ApiServices = Depends(get_services)
):
    require_loopback_admin(request)
    return await _integration_response(services.integrations.restart_antigravity)


@router.post("/admin/api/integrations/antigravity/refresh")
async def refresh_antigravity(
    request: Request, services: ApiServices = Depends(get_services)
):
    require_loopback_admin(request)
    return await _integration_response(services.integrations.refresh_antigravity)


class ExtensionPayload(BaseModel):
    """The plugin, tool or app that one button on the Plugins page acts on."""

    id: str = Field(max_length=300)


@router.get("/admin/api/plugins")
async def plugins_overview(
    request: Request, services: ApiServices = Depends(get_services)
):
    require_loopback_admin(request)
    return await _integration_response(services.extensions.overview)


@router.get("/admin/api/plugins/search")
async def search_plugins(
    request: Request,
    q: str = Query(default="", max_length=200),
    services: ApiServices = Depends(get_services),
):
    require_loopback_admin(request)
    return await _integration_response(lambda: services.extensions.search(q))


@router.post("/admin/api/plugins/import")
async def import_claude_plugins(
    request: Request, services: ApiServices = Depends(get_services)
):
    require_admin_page(request)
    return await _integration_response(services.extensions.import_claude)


@router.post("/admin/api/plugins/apps/connect")
async def connect_app(
    payload: ExtensionPayload,
    request: Request,
    services: ApiServices = Depends(get_services),
):
    require_admin_page(request)
    return await _integration_response(
        lambda: services.extensions.connect_app(payload.id)
    )


@router.post("/admin/api/plugins/tools/{action}")
async def change_tool(
    action: Literal["check", "enable", "disable", "remove"],
    payload: ExtensionPayload,
    request: Request,
    services: ApiServices = Depends(get_services),
):
    require_admin_page(request)
    extensions = services.extensions
    if action == "check":
        return await _integration_response(lambda: extensions.check_tool(payload.id))
    if action == "remove":
        return await _integration_response(lambda: extensions.remove_tool(payload.id))
    return await _integration_response(
        lambda: extensions.set_tool(payload.id, enabled=action == "enable")
    )


@router.post("/admin/api/plugins/{action}")
async def change_plugin(
    action: ExtensionPluginAction,
    payload: ExtensionPayload,
    request: Request,
    services: ApiServices = Depends(get_services),
):
    require_admin_page(request)
    return await _integration_response(
        lambda: services.extensions.change_plugin(action, payload.id)
    )


async def _integration_response(
    operation: Callable[[], Awaitable[JsonObject]],
) -> JSONResponse:
    try:
        return _no_store(await operation())
    except ApplicationError as exc:
        return JSONResponse(
            {"detail": exc.message},
            status_code=exc.status_code,
            headers={"Cache-Control": "no-store"},
        )


# Enough to tell a broken provider from one broken model, and still quick.
_TESTS_PER_PROVIDER = 3


class RecommendPayload(BaseModel):
    """Whether to test each candidate with a tiny request first."""

    probe: bool = True


@router.post("/admin/api/models/recommend")
async def recommend_models(
    request: Request,
    payload: RecommendPayload | None = None,
    services: ApiServices = Depends(get_services),
):
    """Suggest a model for every name and shared backups; nothing is saved."""
    require_loopback_admin(request)
    probe = payload is None or payload.probe
    # Only models discovered through providers that have keys or are
    # connected, after each provider's "Models to show" choice; configured
    # names alone (such as the default MODEL) do not count.
    settings = services.requests.current_settings()
    offered = without_paid_extras(
        offered_from_infos(
            info
            for info in services.requests.cached_prefixed_model_infos()
            if shown_by_filter(settings, info)
        )
    )
    health: dict[str, Health] = {}
    reasons: dict[str, str] = {}
    seconds: dict[str, float] = {}
    plan = recommend(offered)
    if probe and plan.values:
        lease = await services.requests.acquire()
        try:
            tested: set[str] = set()
            # Test what the plan uses and some models of every provider, so each
            # one gets its chance; later passes test the replacements for models
            # that failed.
            samples = [
                model.ref
                for models in best_by_provider(
                    model for model in offered if is_chat_model(model.ref)
                ).values()
                for model in models[:_TESTS_PER_PROVIDER]
            ]
            for _attempt in range(3):
                wanted = dict.fromkeys((*plan.refs(), *samples))
                pending = [ref for ref in wanted if ref not in tested][:60]
                if not pending:
                    break
                results = await probe_models(pending, lease)
                tested.update(results)
                for ref, result in results.items():
                    health[ref] = result.state
                    reasons[ref] = result.reason
                    if result.seconds is not None:
                        seconds[ref] = result.seconds
                plan = recommend(offered, health, seconds)
            # Suggest only what was actually tested.
            offered = [model for model in offered if model.ref in tested]
            plan = recommend(offered, health, seconds)
        finally:
            await lease.release()
    values, rows = recommended_lineup(settings, plan)
    return _no_store(
        {
            "providers": list(plan.providers),
            "tested": probe,
            "slots": rows,
            "values": values if plan.values else {},
            "results": {
                ref: {"status": str(health[ref]), "reason": reasons.get(ref, "")}
                for ref in health
            },
        }
    )


@router.post("/admin/api/providers/probe")
async def probe_providers(
    request: Request, services: ApiServices = Depends(get_services)
):
    """Ask a few models of every saved provider for one word."""
    require_loopback_admin(request)
    picked = models_to_test(
        services.requests.current_settings(), services.requests, _TESTS_PER_PROVIDER
    )
    lease = await services.requests.acquire()
    try:
        results = await probe_models(
            [ref for refs in picked.values() for ref in refs], lease
        )
    finally:
        await lease.release()
    return _no_store(
        {
            "providers": [
                {
                    "provider": provider,
                    "models": [
                        {
                            "ref": ref,
                            "status": str(results[ref].state),
                            "reason": results[ref].reason,
                        }
                        for ref in refs
                    ],
                }
                for provider, refs in picked.items()
            ]
        }
    )


@router.post("/admin/api/models/refresh")
async def refresh_models(
    request: Request,
    services: ApiServices = Depends(get_services),
):
    require_loopback_admin(request)
    result = await services.admin.refresh_models()
    return _model_options(services, refresh_result=result)


def _model_options(
    services: ApiServices,
    *,
    refresh_result: ProviderModelRefreshResult | None = None,
) -> JsonObject:
    catalog = read_model_catalog(services.requests)
    failed_provider_ids = (
        refresh_result.failed_provider_ids if refresh_result is not None else ()
    )
    return {
        "models": [model.provider_model_ref for model in catalog.models],
        "model_labels": {
            model.provider_model_ref: model.display_name for model in catalog.models
        },
        "failed_providers": list(failed_provider_ids),
    }


def _filtered_values(values: Mapping[str, JsonValue]) -> JsonObject:
    return {key: value for key, value in values.items() if key in FIELD_BY_KEY}


async def _check_local_provider(provider_id: str, base_url: str) -> JsonObject:
    path = "/models"
    clean_url = base_url.strip().rstrip("/")
    if not clean_url:
        return {
            "provider_id": provider_id,
            "status": "missing_url",
            "label": "Missing URL",
            "base_url": base_url,
            "probe_path": path,
            "latency_ms": None,
            "error_type": None,
        }

    url = f"{clean_url}{path}"
    started = perf_counter()
    try:
        async with httpx.AsyncClient(timeout=1.5) as client:
            response = await client.get(url)
        ok = 200 <= response.status_code < 300
        return {
            "provider_id": provider_id,
            "status": "reachable" if ok else "offline",
            "label": "Reachable" if ok else "Offline",
            "base_url": base_url,
            "status_code": response.status_code,
            "probe_path": path,
            "latency_ms": round((perf_counter() - started) * 1000, 2),
            "error_type": None if ok else "http_error",
        }
    except Exception as exc:
        logger.debug(
            "Admin local provider check failed: provider={} exc_type={}",
            provider_id,
            type(exc).__name__,
        )
        error_type, message = _local_provider_failure(exc)
        return {
            "provider_id": provider_id,
            "status": "offline",
            "label": "Offline",
            "base_url": base_url,
            "message": message,
            "probe_path": path,
            "latency_ms": round((perf_counter() - started) * 1000, 2),
            "error_type": error_type,
        }


def _local_provider_failure(exc: Exception) -> tuple[str, str]:
    if isinstance(exc, httpx.TimeoutException):
        return (
            "timeout",
            "The local provider availability check timed out. Check that its server is responsive and retry.",
        )
    if isinstance(exc, (httpx.ConnectError, httpx.ProxyError)):
        return "connection_error", _LOCAL_PROVIDER_CHECK_FAILURE_MESSAGE
    if isinstance(exc, (httpx.InvalidURL, httpx.UnsupportedProtocol)):
        return (
            "invalid_url",
            "Check the local provider's HTTP or HTTPS base URL and port.",
        )
    if isinstance(exc, httpx.RequestError):
        return (
            "transport_error",
            "The connection ended before the availability check completed. Retry and check the local server logs.",
        )
    return "unexpected_error", _LOCAL_PROVIDER_CHECK_FAILURE_MESSAGE


def _require_connected_account_provider(provider_id: str) -> None:
    descriptor = PROVIDER_CATALOG.get(provider_id)
    if (
        descriptor is None
        or descriptor.auth_kind is not ProviderAuthKind.CONNECTED_ACCOUNT
    ):
        raise HTTPException(
            status_code=404,
            detail="Provider does not support connected-account login.",
        )


def _no_store(payload: JsonValue) -> JSONResponse:
    return JSONResponse(payload, headers={"Cache-Control": "no-store"})
