from dependency_injector import providers
from fastapi import APIRouter
from pydantic import BaseModel
from src.domain.model.config import AppConfig

router = APIRouter(prefix="/config", tags=["config"])
_runtime_overrides: dict = {}

def _current_config() -> AppConfig:
    base = AppConfig()
    if _runtime_overrides:
        return base.model_copy(update=_runtime_overrides)
    return base

class ConfigPatch(BaseModel):
    model: str | None = None

@router.get("", response_model=AppConfig)
def get_config() -> AppConfig:
    return _current_config()

@router.patch("", response_model=AppConfig)
def patch_config(patch: ConfigPatch) -> AppConfig:
    if patch.model is not None:
        _runtime_overrides["model"] = patch.model
        try:
            from src.adapters.fabric.llm_runner import FabricLlmRunner
            from src.container import container
            container.llm_runner.override(providers.Factory(FabricLlmRunner, model=patch.model))
        except ImportError:
            pass
    return _current_config()
