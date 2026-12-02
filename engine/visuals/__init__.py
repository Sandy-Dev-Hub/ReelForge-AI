"""Visual production engine, storyboard studio, hardware detection, and provider contracts."""

from engine.visuals.hardware import HardwareCapabilities, detect_hardware_capabilities
from engine.visuals.providers import (
    ImageGeneratorProvider,
    StockMediaProvider,
    StockSearchRequest,
    StockSearchResult,
    VideoGeneratorProvider,
    VisualGenerationRequest,
    VisualGenerationResult,
    VisualProviderCategory,
    VisualProviderCostTier,
    VisualProviderMode,
    VisualProviderStatus,
)
from engine.visuals.schemas import (
    STORYBOARD_EXPORT_SCHEMA_VERSION,
    VISUAL_AUTHENTICITY_LEVELS,
    VISUAL_TYPES,
    AnimationTemplateManifest,
    AssetLicenceSchema,
    MediaAssetSchema,
    StoryboardExportShotV1,
    StoryboardExportV1,
    TemplateParameterSchema,
)

__all__ = [
    "AnimationTemplateManifest",
    "AssetLicenceSchema",
    "HardwareCapabilities",
    "ImageGeneratorProvider",
    "MediaAssetSchema",
    "STORYBOARD_EXPORT_SCHEMA_VERSION",
    "StockMediaProvider",
    "StockSearchRequest",
    "StockSearchResult",
    "StoryboardExportShotV1",
    "StoryboardExportV1",
    "TemplateParameterSchema",
    "VISUAL_AUTHENTICITY_LEVELS",
    "VISUAL_TYPES",
    "VideoGeneratorProvider",
    "VisualGenerationRequest",
    "VisualGenerationResult",
    "VisualProviderCategory",
    "VisualProviderCostTier",
    "VisualProviderMode",
    "VisualProviderStatus",
    "detect_hardware_capabilities",
]
