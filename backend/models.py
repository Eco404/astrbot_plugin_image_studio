"""Value objects shared by Image Studio services."""

from __future__ import annotations

import copy
import json
from dataclasses import dataclass, field, replace
from decimal import Decimal, InvalidOperation
from typing import Any, Literal
from urllib.parse import urlsplit

from .providers.novelai.catalog import (
    MODEL_NAMES,
    SAMPLERS,
    advanced_parameters,
    model_capabilities,
)

GenerationMode = Literal["text2img", "img2img"]


def resolve_mode_parameters(
    parameters: dict[str, dict[str, Any]], mode: str
) -> dict[str, dict[str, Any]]:
    """Select mode fields before resolving defaults or mapping request keys.

    Overrides replace individual descriptor properties, including whole defaults
    and choice lists. A missing override inherits the shared descriptor; an
    explicit null remains null. Applicability is always controlled by ``modes``
    on the shared descriptor, not by properties inside an override.
    """
    if mode not in {"text2img", "img2img"}:
        raise ValueError("生成模式必须为 text2img 或 img2img")
    result = {}
    for name, descriptor in parameters.items():
        if not isinstance(descriptor, dict):
            continue
        modes = descriptor.get("modes")
        if isinstance(modes, list) and mode not in modes:
            continue
        resolved = copy.deepcopy(descriptor)
        overrides = resolved.pop("mode_overrides", None)
        override = overrides.get(mode) if isinstance(overrides, dict) else None
        if isinstance(override, dict):
            resolved.update(
                {
                    key: value
                    for key, value in override.items()
                    if key not in {"modes", "mode_overrides"}
                }
            )
        result[name] = resolved
    return result


def validate_parameter_value(
    name: str, value: Any, descriptor: dict[str, Any] | None
) -> None:
    """Use the same scalar/structured contract for defaults and supplied values."""
    if not isinstance(descriptor, dict):
        return
    if value is None and (
        descriptor.get("nullable") is True
        or ("default" in descriptor and descriptor["default"] is None)
    ):
        return
    choices = descriptor.get("choices")
    if isinstance(choices, list):
        values = {
            str(choice.get("value")) if isinstance(choice, dict) else str(choice)
            for choice in choices
        }
        if str(value) not in values:
            raise ValueError(f"参数 {name} 的值不在可选范围内")
    kind = str(descriptor.get("type") or "").lower()
    if kind in {"boolean", "bool"} and not isinstance(value, bool):
        raise ValueError(f"参数 {name} 必须是布尔值")
    if kind in {"json", "object"} and not isinstance(value, (dict, list)):
        raise ValueError(f"参数 {name} 必须是 JSON 对象或数组")
    if kind in {"text", "string", "textarea"} and not isinstance(
        value, (str, int, float)
    ):
        raise ValueError(f"参数 {name} 必须是文本或数字")
    if kind in {"number", "int", "integer", "float"}:
        try:
            if isinstance(value, bool):
                raise ValueError
            numeric = Decimal(str(value))
            if not numeric.is_finite():
                raise ValueError
        except (TypeError, ValueError, InvalidOperation) as exc:
            raise ValueError(f"参数 {name} 必须是有限数字") from exc
        if kind in {"int", "integer"} and numeric != numeric.to_integral_value():
            raise ValueError(f"参数 {name} 必须是整数")
        for bound, wording in (("min", "小于"), ("max", "大于")):
            if descriptor.get(bound) is None:
                continue
            try:
                if isinstance(descriptor[bound], bool):
                    raise ValueError
                limit = Decimal(str(descriptor[bound]))
                if not limit.is_finite():
                    raise ValueError
            except (TypeError, ValueError, InvalidOperation) as exc:
                raise ValueError(f"参数 {name} 的 {bound} 必须是有限数字") from exc
            if (bound == "min" and numeric < limit) or (
                bound == "max" and numeric > limit
            ):
                raise ValueError(f"参数 {name} 不能{wording} {descriptor[bound]}")


def validate_parameter_request_keys(
    parameters: dict[str, dict[str, Any]], mode: str
) -> None:
    """Reject ambiguous wire aliases, while allowing mode-disjoint descriptors."""
    seen: dict[str, str] = {}
    field_names = {
        name
        for name, descriptor in parameters.items()
        if not descriptor.get("ui_only") and name not in MODEL_SCHEDULING_KEYS
    }
    for name, descriptor in parameters.items():
        if descriptor.get("ui_only"):
            continue
        key = str(descriptor.get("request_key") or name)[:96]
        if name in MODEL_SCHEDULING_KEYS or key in MODEL_SCHEDULING_KEYS:
            continue
        if key != name and key in field_names:
            raise ValueError(
                f"参数 {name} 的 request_key：{key} 与另一个参数名冲突；请使用不同的字段名或请求键"
            )
        if key in seen:
            label = "文生图" if mode == "text2img" else "图生图"
            raise ValueError(
                f"{label}参数 {seen[key]} 和 {name} 使用相同 request_key：{key}；请保留一个或限定不同模式"
            )
        seen[key] = name


def browser_safe_integers(value: Any) -> Any:
    """Keep uint64 seeds lossless when JSON passes through a browser."""
    if isinstance(value, bool):
        return value
    if isinstance(value, int) and abs(value) > 2**53 - 1:
        return str(value)
    if isinstance(value, dict):
        return {key: browser_safe_integers(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [browser_safe_integers(item) for item in value]
    return value


COMMON_MODEL_PARAMETERS: dict[str, dict[str, Any]] = {
    "size": {
        "type": "text",
        "label": "尺寸",
        "default": "1024x1024",
        "request_key": "size",
    },
    "count": {
        "type": "number",
        "label": "数量",
        "default": 1,
        "min": 1,
        "max": 20,
        "request_key": "count",
        "refill_from_history": False,
    },
}

BATCH_LIMIT = 20
MODEL_SCHEDULING_KEYS = frozenset(
    {
        "concurrency",
        "batch_mode",
        "native_count_supported",
        "native_batch_size",
        "native_batch_size_source",
        "max_concurrent_requests",
    }
)
BATCH_PARAMETERS: dict[str, dict[str, Any]] = {
    "count": {
        "type": "integer",
        "label": "生图张数",
        "description": "本次希望生成的总图片数；按模型原生批次上限自动拆分请求，实际返回取决于上游。",
        "default": 1,
        "min": 1,
        "max": BATCH_LIMIT,
        "step": 1,
        "request_key": "count",
        "refill_from_history": False,
    },
}

NAI_DEFAULT_NEGATIVE = (
    "{{bad anatomy}},{bad feet},bad hands,{{{bad proportions}}},{blurry},cloned face,cropped,"
    "{{{deformed}}},{{{disfigured}}},error,{{{extra arms}}},{extra digit},{{{extra legs}}},extra limbs,"
    "{{extra limbs}},{fewer digits},{{{fused fingers}}},gross proportions,ink eyes,ink hair,"
    "jpeg artifacts,{{{{long neck}}}},low quality,{malformed limbs},{{missing arms}},{missing fingers},"
    "{{missing legs}},{{{more than 2 nipples}}},mutated hands,{{{mutation}}},normal quality,owres,"
    "{{poorly drawn face}},{{poorly drawn hands}},reen eyes,signature,text,{{too many fingers}},"
    "{{{ugly}}},username,uta,watermark,worst quality,{{{more than 2 legs}}},"
    "awkward hand sign,weird hand gesture,contorted hand,unnatural finger pose,deformed hand gesture,"
    "{shaka},{hang loose},{{rock on}},{shaka sign}"
)
NAI_TOOL_PROMPT_INSTRUCTIONS = (
    "使用英文逗号分隔标签，保留用户指定的主体、数量、动作、服装与构图。"
)
NOVELAI_OFFICIAL_TOOL_PROMPT_INSTRUCTIONS = (
    "使用英文逗号分隔标签，可结合自然语言补充关系与动作；保留用户明确指定的内容。"
)
NOVELAI_UNKNOWN_TOOL_PROMPT_INSTRUCTIONS = (
    "优先使用英文逗号分隔标签；其他提示词格式请按所用模型的说明配置。"
)

NOVELAI_OFFICIAL_PARAMETERS: dict[str, dict[str, Any]] = {
    "size": {
        "type": "text",
        "label": "尺寸",
        "default": "1024x1024",
        "request_key": "size",
    },
    "count": dict(BATCH_PARAMETERS["count"]),
    "seed": {
        "type": "integer",
        "label": "种子",
        "default": -1,
        "min": -1,
        "max": 4294967295,
        "description": "-1 时每次请求使用随机种子；指定数字时保持该种子。",
    },
    "steps": {"type": "integer", "label": "步数", "default": 28, "min": 1, "max": 50},
    "scale": {
        "type": "number",
        "label": "提示词引导强度",
        "default": 5,
        "min": 0,
        "max": 20,
        "step": 0.1,
    },
    "cfg_rescale": {
        "type": "number",
        "label": "引导重缩放",
        "default": 0,
        "min": 0,
        "max": 1,
        "step": 0.05,
    },
    "sampler": {
        "type": "select",
        "label": "采样器",
        "default": "k_euler_ancestral",
        "choices": list(SAMPLERS),
    },
    "noise_schedule": {
        "type": "select",
        "label": "噪声调度",
        "default": "karras",
        "choices": ["karras", "exponential", "polyexponential", "native"],
    },
    "image_format": {
        "type": "select",
        "label": "图片格式",
        "default": "png",
        "choices": ["png", "webp"],
    },
    "strength": {
        "type": "number",
        "label": "重绘强度",
        "default": 0.7,
        "min": 0,
        "max": 1,
        "step": 0.05,
        "modes": ["img2img"],
    },
    "noise": {
        "type": "number",
        "label": "新增噪声",
        "default": 0,
        "min": 0,
        "max": 1,
        "step": 0.05,
        "modes": ["img2img"],
    },
}


def _model_parameters(
    value: Any, kind: str, model_id: str = ""
) -> dict[str, dict[str, Any]]:
    if kind == "agnes" and not value:
        from .providers.agnes import agnes_parameter_schema

        value = agnes_parameter_schema(model_id)
    if kind == "novelai_official" and not value:
        value = copy.deepcopy(NOVELAI_OFFICIAL_PARAMETERS)
        value["steps"]["default"] = 23
        value["scale"]["default"] = 7 if model_id.startswith("nai-diffusion-5-") else 5
        value["scale"]["max"] = 10
        value["size"].update(
            type="select",
            choices=["1024x1024", "832x1216", "1216x832", "1024x1536", "1536x1024"],
        )
        if model_id.startswith("nai-diffusion-5-"):
            value["noise_schedule"]["choices"] = ["karras"]
        else:
            value["noise_schedule"]["choices"] = [
                "karras",
                "exponential",
                "polyexponential",
            ]
    result = _normalize_parameters(value)
    if kind == "novelai_official":
        caps = model_capabilities(model_id)
        if caps:
            unsupported = (
                {"straight_alpha", "tag_hint_transparent_background"}
                if not caps["transparency"]
                else {"variety_boost", "normalize_reference_strength_multiple"}
            )
            result = {
                name: descriptor
                for name, descriptor in result.items()
                if descriptor.get("request_key", name) not in unsupported
            }
            for name, descriptor in result.items():
                key = descriptor.get("request_key", name)
                if key == "reference_mode":
                    descriptor["choices"] = advanced_parameters(model_id)[
                        "reference_mode"
                    ]["choices"]
                    if descriptor.get("default") not in caps["reference_modes"]:
                        descriptor["default"] = "img2img"
                elif key == "noise_schedule":
                    descriptor["choices"] = caps["noise_schedules"]
                    if descriptor.get("default") not in caps["noise_schedules"]:
                        descriptor["default"] = "karras"
                elif key == "sampler":
                    descriptor["choices"] = caps["samplers"]
                    if descriptor.get("default") not in caps["samplers"]:
                        descriptor["default"] = "k_euler_ancestral"
                elif key in {"straight_alpha", "tag_hint_transparent_background"}:
                    current = advanced_parameters(model_id)[key]
                    # Correct old explanatory text without replacing saved
                    # defaults, custom titles, or parameter behavior policies.
                    if (
                        key == "straight_alpha"
                        and descriptor.get("label") == "透明通道输出"
                    ):
                        descriptor["label"] = current["label"]
                    descriptor["description"] = current["description"]
        # Add new controls without changing saved defaults or parameter policies.
        keys = {item.get("request_key", name) for name, item in result.items()}
        for name, descriptor in advanced_parameters(model_id).items():
            if name not in result and name not in keys:
                result[name] = descriptor
    return result


PROVIDER_TRANSPORT_DEFAULTS: dict[str, dict[str, str]] = {
    "agnes": {
        "base_url": "https://api.agnes-ai.cn/v1",
        "generate_path": "/images/generations",
        "edit_path": "/images/generations",
        "edit_request_format": "json_data_url",
    },
    "comfyui": {
        "base_url": "http://127.0.0.1:8188",
        "generate_path": "/prompt",
        "edit_path": "/prompt",
        "edit_request_format": "json_data_url",
    },
    "openai_images": {
        "base_url": "https://api.openai.com/v1",
        "generate_path": "/images/generations",
        "edit_path": "/images/edits",
        "edit_request_format": "multipart",
    },
    "gemini": {
        "base_url": "https://generativelanguage.googleapis.com",
        "generate_path": "/v1beta/models/{model}:generateContent",
        "edit_path": "/v1beta/models/{model}:generateContent",
        "edit_request_format": "json_data_url",
    },
    "nai_direct": {
        "base_url": "https://nai.sta1n.cn",
        "generate_path": "/generate",
        "edit_path": "",
        "edit_request_format": "json_data_url",
    },
    "novelai_official": {
        "base_url": "https://image.novelai.net",
        "generate_path": "/ai/generate-image",
        "edit_path": "/ai/generate-image",
        "edit_request_format": "json_data_url",
    },
    "custom_json": {
        "base_url": "",
        "generate_path": "/v1/images/generations",
        "edit_path": "/v1/images/edits",
        "edit_request_format": "json_data_url",
    },
}


@dataclass(frozen=True, slots=True)
class ImageModel:
    """A model entry with model-specific capabilities and parameter schema."""

    id: str
    name: str
    text2img: bool
    img2img: bool
    negative_prompt: bool
    max_reference_images: int
    negative_prompt_default: str = ""
    parameters: dict[str, dict[str, Any]] = field(default_factory=dict)
    tool: dict[str, Any] = field(default_factory=dict)
    capability_source: str = "manual"
    native_batch_size: int = 1
    max_concurrent_requests: int = 8
    native_batch_size_source: str = "default"
    novelai_capabilities: dict[str, Any] = field(default_factory=dict)
    comfyui: dict[str, Any] = field(default_factory=dict)
    excluded_parameter_names: frozenset[str] = field(
        default_factory=frozenset, repr=False
    )

    def for_mode(self, mode: str) -> ImageModel:
        """Return an independent effective schema and tool policy for one mode."""
        parameters = resolve_mode_parameters(self.parameters, mode)
        validate_parameter_request_keys(parameters, mode)
        active_keys = {
            str(item.get("request_key") or name) for name, item in parameters.items()
        }
        excluded = set(self.parameters) - set(parameters)
        excluded.update(
            str(item.get("request_key") or name)
            for name, item in self.parameters.items()
            if name not in parameters
            and str(item.get("request_key") or name) not in active_keys
            and str(item.get("request_key") or name) not in parameters
        )
        tool = copy.deepcopy(self.tool)
        if isinstance(tool.get("parameters"), dict):
            tool["parameters"] = resolve_mode_parameters(tool["parameters"], mode)
        return replace(
            self,
            parameters=parameters,
            tool=tool,
            excluded_parameter_names=self.excluded_parameter_names | excluded,
        )

    def validate_parameters(self) -> None:
        """Check saved mode contracts without discarding a provider during load."""
        for mode in ("text2img", "img2img"):
            if not self.supports(mode):
                continue
            effective = self.for_mode(mode)
            for name, descriptor in effective.active_parameters.items():
                # Scheduling controls have their own bounds/clamping rules,
                # and presets only populate the provider's real fields.
                if descriptor.get("ui_only") or descriptor.get("request_key") in {
                    "count",
                    "n",
                }:
                    continue
                for source in ("webui", "llm_tool"):
                    missing = object()
                    default = effective.parameter_default(
                        name, source=source, fallback=missing
                    )
                    if default is not missing:
                        validate_parameter_value(name, default, descriptor)

    @property
    def comfyui_capabilities(self) -> dict[str, Any]:
        bindings = self.comfyui.get("bindings", {})
        sources = {item.get("source", "parameter") for item in bindings.values()}
        references = [
            int(item.get("reference_index", 0))
            for item in bindings.values()
            if item.get("source") == "reference"
        ]
        return {
            "prompt_required": "prompt" in sources,
            "count_bound": "count" in sources,
            "supports_text2img": self.text2img,
            "supports_img2img": self.img2img,
            "supports_negative_prompt": self.negative_prompt,
            "max_reference_images": max(references, default=-1) + 1,
        }

    @property
    def active_parameters(self) -> dict[str, dict[str, Any]]:
        """Model scheduling settings are never caller-controlled parameters."""

        return {
            name: descriptor
            for name, descriptor in self.parameters.items()
            if name not in MODEL_SCHEDULING_KEYS
            and descriptor.get("request_key") not in MODEL_SCHEDULING_KEYS
        }

    def supports(self, mode: GenerationMode) -> bool:
        """Return whether the model supports a requested generation mode."""

        return self.text2img if mode == "text2img" else self.img2img

    def public_dict(self) -> dict[str, Any]:
        """Return the model descriptor consumed by the WebUI."""

        return {
            "id": self.id,
            "name": self.name,
            "supports_text2img": self.text2img,
            "supports_img2img": self.img2img,
            "supports_negative_prompt": self.negative_prompt,
            "negative_prompt_default": self.negative_prompt_default,
            "max_reference_images": self.max_reference_images,
            "parameters": browser_safe_integers(self.parameters)
            if self.comfyui
            else self.parameters,
            "tool": browser_safe_integers(self.tool) if self.comfyui else self.tool,
            "capability_source": self.capability_source,
            "native_batch_size": self.native_batch_size,
            "max_concurrent_requests": self.max_concurrent_requests,
            "native_batch_size_source": self.native_batch_size_source,
            **(
                {
                    "comfyui": browser_safe_integers(self.comfyui),
                    "comfyui_capabilities": self.comfyui_capabilities,
                }
                if self.comfyui
                else {}
            ),
            **(
                {"novelai_capabilities": self.novelai_capabilities}
                if self.novelai_capabilities
                else {}
            ),
        }

    @property
    def llm_enabled(self) -> bool:
        """Whether this model is exposed to the LLM image tools."""

        return _as_bool(self.tool.get("enabled"), True)

    @property
    def llm_max_reference_images(self) -> int:
        """Return the LLM-specific reference limit within model capability."""

        if not self.img2img:
            return 0
        configured = _as_int(
            self.tool.get("max_reference_images"), self.max_reference_images
        )
        configured = max(1, min(8, configured))
        return min(max(1, self.max_reference_images), configured)

    @property
    def llm_negative_prompt_policy(self) -> dict[str, Any]:
        parameters = self.tool.get("parameters")
        policy = (
            parameters.get("negative_prompt") if isinstance(parameters, dict) else None
        )
        return policy if isinstance(policy, dict) else {}

    @property
    def llm_negative_prompt_enabled(self) -> bool:
        """Whether the LLM may override this model's negative prompt."""

        return self.negative_prompt and _as_bool(
            self.llm_negative_prompt_policy.get("exposed"),
            _as_bool(self.tool.get("negative_prompt_exposed"), self.negative_prompt),
        )

    @property
    def llm_negative_prompt_default(self) -> str:
        """Resolve the tool default without changing page or command defaults."""

        if not self.negative_prompt:
            return ""
        policy = self.llm_negative_prompt_policy
        if policy.get("use_model_default") is True:
            return self.negative_prompt_default
        value = policy.get(
            "default_override", policy.get("default", self.negative_prompt_default)
        )
        return value if isinstance(value, str) else self.negative_prompt_default

    def parameter_default(
        self, name: str, *, source: str = "webui", fallback: Any = None
    ) -> Any:
        """Resolve the same schema/tool default for discovery and execution."""

        if source == "llm_tool":
            policies = self.tool.get("parameters")
            policy = policies.get(name) if isinstance(policies, dict) else None
            if isinstance(policy, dict):
                if policy.get("use_model_default") is True:
                    return self.parameters.get(name, {}).get("default", fallback)
                for key in ("default_override", "default"):
                    if key in policy:
                        return policy[key]
        return self.parameters.get(name, {}).get("default", fallback)

    @property
    def comfyui_reference_slots(self) -> list[dict[str, Any]]:
        """Describe ordered caller inputs without exposing workflow node data."""

        return [
            {
                "name": self.parameters.get(key, {}).get("label")
                or binding.get("label")
                or key,
                "index": int(binding.get("reference_index", 0)),
                "type": binding.get("type", "image"),
                "required": bool(binding.get("required", False)),
            }
            for key, binding in self.comfyui.get("bindings", {}).items()
            if binding.get("source") == "reference"
        ]

    @property
    def llm_exposed_parameter_names(self) -> frozenset[str]:
        """Return schema keys that the LLM may override for this model."""

        configured = self.tool.get("parameters")
        restrict_to_configured = isinstance(configured, dict) and any(
            name != "negative_prompt" for name in configured
        )
        exposed: set[str] = set()
        for name, descriptor in self.active_parameters.items():
            if name == "negative_prompt":
                continue
            if (
                descriptor.get("ui_only")
                and str(descriptor.get("type") or "").lower() != "preset"
            ):
                continue
            if restrict_to_configured:
                policy = configured.get(name)
                if not isinstance(policy, dict) or not policy.get("exposed", True):
                    continue
            exposed.add(name)
        if self.llm_negative_prompt_enabled:
            exposed.add("negative_prompt")
        return frozenset(exposed)


@dataclass(frozen=True, slots=True)
class ProviderCapabilities:
    """Declared image-generation abilities for one provider.

    Args:
        text2img: Whether text-to-image requests are accepted.
        img2img: Whether image-to-image requests are accepted.
        max_reference_images: Maximum images accepted by image-to-image.
        negative_prompt: Whether the provider accepts a dedicated negative prompt.
    """

    text2img: bool = True
    img2img: bool = False
    max_reference_images: int = 0
    negative_prompt: bool = False

    def supports(self, mode: GenerationMode) -> bool:
        """Return whether the provider supports a requested mode."""

        return self.text2img if mode == "text2img" else self.img2img


@dataclass(frozen=True, slots=True)
class ImageProvider:
    """Normalized persisted provider configuration.

    API keys remain in this value because the plugin WebUI is deliberately the
    single-user configuration surface. They are never copied to history or logs.
    """

    id: str
    name: str
    enabled: bool
    kind: str
    base_url: str
    generate_path: str
    edit_path: str
    model: str
    api_key: str
    custom_headers: str
    timeout_seconds: int
    capabilities: ProviderCapabilities
    models: tuple[ImageModel, ...] = ()
    edit_request_format: str = "multipart"
    request_template: str = ""
    response_image_path: str = ""
    max_concurrent_generations: int = 2
    models_path: str = ""
    discovered_models: tuple[dict[str, Any], ...] = ()
    proxy: str = field(default="", repr=False)
    request_templates: dict[str, str] = field(default_factory=dict)

    def request_template_for_mode(self, mode: str) -> str:
        """Use a configured mode template, falling back to the legacy template."""
        return self.request_templates.get(mode) or self.request_template

    @classmethod
    def from_mapping(
        cls, value: dict[str, Any], *, migrate_comfyui: bool = True
    ) -> ImageProvider:
        """Create a bounded provider value from persisted configuration."""

        kind = _text(value.get("kind"), 32) or "openai_images"
        transport_defaults = PROVIDER_TRANSPORT_DEFAULTS.get(
            kind, PROVIDER_TRANSPORT_DEFAULTS["custom_json"]
        )
        legacy_model_id = _text(value.get("model"), 160)
        discovered_models = _normalize_discovered_models(value.get("discovered_models"))
        discovered_by_id = {item["id"]: item for item in discovered_models}
        native_size, native_source = _native_batch_fields(
            value, kind, discovered_by_id.get(legacy_model_id)
        )
        max_refs = max(1, min(8, _as_int(value.get("max_reference_images"), 1)))
        if kind == "novelai_official":
            max_refs = model_capabilities(legacy_model_id).get(
                "max_reference_images", 1
            )
        img2img = kind != "nai_direct" and _as_bool(
            value.get("supports_img2img"), kind in {"novelai_official", "agnes"}
        )
        supports_negative_prompt = (
            False
            if kind in {"gemini", "agnes"}
            else _as_bool(
                value.get("supports_negative_prompt"),
                kind in {"nai_direct", "novelai_official"},
            )
        )
        legacy_model = ImageModel(
            id=legacy_model_id,
            name=legacy_model_id,
            text2img=_as_bool(value.get("supports_text2img"), True),
            img2img=img2img,
            negative_prompt=supports_negative_prompt,
            max_reference_images=max_refs,
            negative_prompt_default=_model_negative_default(value, kind),
            parameters=_model_parameters(
                value.get("parameters"), kind, legacy_model_id
            ),
            tool=_normalize_tool(
                value.get("tool"),
                img2img,
                max_refs,
                supports_negative_prompt,
                kind,
                model_parameters=value.get("parameters"),
                model_id=legacy_model_id,
            ),
            capability_source=_text(value.get("capability_source"), 32) or "manual",
            novelai_capabilities=model_capabilities(legacy_model_id)
            if kind == "novelai_official"
            else {},
            native_batch_size=native_size,
            max_concurrent_requests=max(
                1, min(16, _as_int(value.get("max_concurrent_requests"), 8))
            ),
            native_batch_size_source=native_source,
        )
        raw_models = value.get("models")
        models = (
            tuple(
                _model_from_mapping(
                    item,
                    kind,
                    discovered_by_id.get(str(item.get("id", ""))),
                    migrate_comfyui=migrate_comfyui,
                )
                for item in raw_models[:32]
                if isinstance(item, dict) and _text(item.get("id"), 160)
            )
            if isinstance(raw_models, list)
            else ()
        )
        # An explicitly supplied model list is authoritative, including an
        # empty list after deleting its last entry. The scalar is migration
        # input only for configurations that predate the list field entirely.
        if "models" not in value and legacy_model_id:
            if kind == "comfyui":
                legacy_model = _model_from_mapping(
                    {**value, "id": legacy_model_id, "name": legacy_model_id},
                    kind,
                    discovered_by_id.get(legacy_model_id),
                    migrate_comfyui=migrate_comfyui,
                )
            models = (legacy_model,)
        primary_model = models[0] if models else legacy_model
        return cls(
            id=_text(value.get("id"), 64),
            name=_text(value.get("name"), 96),
            enabled=_as_bool(value.get("enabled"), True),
            kind=kind,
            base_url=_text(
                value.get("base_url") or transport_defaults["base_url"], 500
            ).rstrip("/"),
            generate_path=_normalized_path(
                value.get("generate_path"), transport_defaults["generate_path"]
            ),
            edit_path=_normalized_path(
                value.get("edit_path"), transport_defaults["edit_path"]
            ),
            model=primary_model.id if models else "",
            api_key=str(value.get("api_key") or ""),
            custom_headers=str(value.get("custom_headers") or ""),
            timeout_seconds=max(
                15,
                min(
                    7200 if kind == "comfyui" else 600,
                    _as_int(
                        value.get("timeout_seconds"), 1800 if kind == "comfyui" else 180
                    ),
                ),
            ),
            capabilities=ProviderCapabilities(
                text2img=any(item.text2img for item in models),
                img2img=any(item.supports("img2img") for item in models),
                max_reference_images=max(
                    (item.max_reference_images for item in models if item.img2img),
                    default=0,
                ),
                negative_prompt=any(item.negative_prompt for item in models),
            ),
            models=models,
            edit_request_format=_text(value.get("edit_request_format"), 24)
            or transport_defaults["edit_request_format"],
            request_template=str(value.get("request_template") or ""),
            request_templates={
                mode: template
                for mode, template in (
                    value.get("request_templates", {}).items()
                    if isinstance(value.get("request_templates"), dict)
                    else ()
                )
                if mode in {"text2img", "img2img"} and isinstance(template, str)
            },
            response_image_path=_text(value.get("response_image_path"), 240),
            max_concurrent_generations=max(
                1, min(16, _as_int(value.get("max_concurrent_generations"), 2))
            )
            if kind != "novelai_official"
            else 1,
            models_path=_normalized_path(
                value.get("models_path"),
                "/v1beta/models" if kind == "gemini" else "/models",
            ),
            discovered_models=discovered_models,
            proxy=_provider_proxy(value.get("proxy")),
        )

    def public_dict(self) -> dict[str, Any]:
        """Return provider data used by the explicitly single-user WebUI."""

        return {
            "id": self.id,
            "name": self.name,
            "enabled": self.enabled,
            "kind": self.kind,
            "base_url": self.base_url,
            "generate_path": self.generate_path,
            "edit_path": self.edit_path,
            "model": self.model,
            "api_key": self.api_key,
            "custom_headers": self.custom_headers,
            "proxy": self.proxy,
            "timeout_seconds": self.timeout_seconds,
            "supports_text2img": self.capabilities.text2img,
            "supports_img2img": self.capabilities.img2img,
            "max_reference_images": self.capabilities.max_reference_images,
            "supports_negative_prompt": self.capabilities.negative_prompt,
            "edit_request_format": self.edit_request_format,
            "request_template": self.request_template,
            "request_templates": self.request_templates,
            "response_image_path": self.response_image_path,
            "max_concurrent_generations": self.max_concurrent_generations,
            "models_path": self.models_path,
            "discovered_models": list(self.discovered_models),
            "models": [item.public_dict() for item in self.models],
        }

    def get_model(self, model_id: str = "") -> ImageModel:
        """Return a configured model, falling back to the provider's first model."""

        requested = str(model_id or "").strip()
        for model in self.models:
            if model.id == requested:
                return model
        return (
            self.models[0]
            if self.models
            else ImageModel(
                id=self.model,
                name=self.model,
                text2img=self.capabilities.text2img,
                img2img=self.capabilities.img2img,
                negative_prompt=self.capabilities.negative_prompt,
                max_reference_images=self.capabilities.max_reference_images,
                tool={"enabled": True},
            )
        )


def novelai_model_presets() -> list[dict[str, Any]]:
    """Return one source of model defaults for the settings and generation UI."""
    return [
        ImageProvider.from_mapping(
            {
                "kind": "novelai_official",
                "models": [
                    {"id": model_id, "name": name, "capability_source": "builtin"}
                ],
            }
        )
        .models[0]
        .public_dict()
        for model_id, name in MODEL_NAMES.items()
    ]


@dataclass(frozen=True, slots=True)
class ReferenceImage:
    """An image supplied as a generation reference."""

    id: str
    filename: str
    data: bytes
    mime_type: str


@dataclass(frozen=True, slots=True)
class InvocationSource:
    """Identity snapshot for the chat event that requested a generation."""

    context_type: str = ""
    platform_name: str = ""
    platform_id: str = ""
    group_id: str = ""
    group_name: str = ""
    user_id: str = ""
    user_name: str = ""

    def public_dict(self) -> dict[str, str]:
        """Return the snapshot fields used by gallery details and exports."""

        return {
            "context_type": self.context_type,
            "platform_name": self.platform_name,
            "platform_id": self.platform_id,
            "group_id": self.group_id,
            "group_name": self.group_name,
            "user_id": self.user_id,
            "user_name": self.user_name,
        }


@dataclass(frozen=True, slots=True)
class GenerationRequest:
    """A validated normalized image generation request."""

    mode: GenerationMode
    provider_id: str
    prompt: str
    negative_prompt: str = ""
    model: str = ""
    size: str = ""
    count: int = 1
    parameters: dict[str, Any] = field(default_factory=dict)
    references: tuple[ReferenceImage, ...] = ()
    source: str = "webui"
    selection_source: str = "fallback"
    invocation_source: InvocationSource = field(default_factory=InvocationSource)
    native_batch_size: int = 1
    max_concurrent_requests: int = 8
    local_parameters: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class GeneratedImage:
    """A normalized image returned by any provider."""

    data: bytes
    mime_type: str
    effective_parameters: dict[str, Any] = field(default_factory=dict)
    response_index: int | None = None


@dataclass(frozen=True, slots=True)
class WorkflowImageAsset:
    """A session-authorized image asset plus an optional LLM preview."""

    asset_id: str
    mime_type: str
    size_bytes: int
    preview: GeneratedImage | None = None


WorkflowImageLoadStatus = Literal[
    "ok",
    "invalid_asset_id",
    "not_found",
    "access_denied",
    "file_missing",
    "decode_failed",
]


@dataclass(frozen=True, slots=True)
class WorkflowImageLoadResult:
    """Detailed result for a scoped workflow asset lookup."""

    asset_id: str
    status: WorkflowImageLoadStatus
    image: GeneratedImage | None = None
    internal_path: str = ""

    @property
    def ok(self) -> bool:
        return self.status == "ok" and self.image is not None


@dataclass(frozen=True, slots=True)
class GenerationResult:
    """Result from the image service before presentation to a caller."""

    provider: ImageProvider
    request: GenerationRequest
    images: tuple[GeneratedImage, ...]
    elapsed_ms: int
    generation_id: str = ""
    error: str = ""
    warning: str = ""
    partial: bool = False


def _provider_proxy(value: Any) -> str:
    """Validate an optional HTTP(S) proxy without echoing its credentials."""

    if value is None:
        return ""
    error = "网络代理地址无效，请填写 http:// 或 https:// 开头的代理地址，或留空不启用"
    if not isinstance(value, str):
        raise ValueError(error)
    proxy = value.strip()
    if not proxy:
        return ""
    if len(proxy) > 2048 or any(char.isspace() or ord(char) < 32 for char in proxy):
        raise ValueError(error)
    try:
        parsed = urlsplit(proxy)
        if (
            parsed.scheme not in {"http", "https"}
            or not parsed.hostname
            or parsed.port == 0
            or parsed.path not in {"", "/"}
            or parsed.query
            or parsed.fragment
        ):
            raise ValueError(error)
    except ValueError:
        raise ValueError(error) from None
    return proxy


def _as_bool(value: Any, default: bool) -> bool:
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        return value.strip().lower() in {
            "1",
            "true",
            "yes",
            "on",
            "enabled",
            "enable",
            "开启",
        }
    return default if value is None else bool(value)


def _as_int(value: Any, default: int) -> int:
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def _text(value: Any, limit: int) -> str:
    return str(value or "").replace("\x00", " ").strip()[:limit]


def _normalized_path(value: Any, default: str) -> str:
    path = _text(value, 300) or default
    if not path:
        return ""
    if path.startswith(("http://", "https://")):
        return path
    return path if path.startswith("/") else f"/{path}"


def positive_batch_size(value: Any) -> int | None:
    """Accept only explicit positive integral capabilities, never booleans."""

    if isinstance(value, bool):
        return None
    try:
        parsed = int(value)
        if parsed > 0 and float(value) == parsed:
            return parsed
    except (TypeError, ValueError, OverflowError):
        pass
    return None


def _native_batch_fields(
    value: dict[str, Any], kind: str, discovered: dict[str, Any] | None = None
) -> tuple[int, str]:
    if kind in {"nai_direct", "agnes"}:
        return 1, "fixed"
    configured = positive_batch_size(value.get("native_batch_size"))
    source = str(value.get("native_batch_size_source") or "")
    if configured is not None and source in {"", "manual"}:
        return configured, "manual"
    if discovered and discovered.get("native_batch_size_source") == "remote":
        return int(discovered["native_batch_size"]), "remote"
    if configured is not None and source == "remote":
        return configured, "remote"
    return 1, "default"


PARAMETER_POLICY_FIELDS = ("webui_visible", "record_in_history", "refill_from_history")


def parameter_flag(descriptor: dict[str, Any], name: str) -> bool:
    return _as_bool(descriptor.get(name), True)


def _upgrade_count_preset(descriptor: dict[str, Any]) -> dict[str, Any]:
    """Update saved built-in count presets without changing custom constraints."""
    fields = {
        key: value
        for key, value in descriptor.items()
        if key not in PARAMETER_POLICY_FIELDS
    }
    description = fields.pop("description", "")
    maximum = fields.get("max")
    if maximum not in {4, 16}:
        return descriptor
    generic = BATCH_PARAMETERS["count"]["description"]
    descriptions = {
        "",
        generic,
        f"{generic}取值范围：[1, {maximum}]。",
    }
    labels = {"数量"} if maximum == 4 else {"生图张数", "本次总张数"}
    if maximum == 16:
        descriptions.update(
            {
                "本次生成的总图片数量，插件根据模型单次请求图片上限自动分批。取值范围：[1, 16]。",
                "本次批次生成的图片数量；每张图片独立请求和计费。取值范围：[1, 16]。",
                "本次目标总张数，按工作流单次出图张数安排执行轮次。每轮只保留计划张数，超出截断，不足不补。",
                "本次期望获取的总图片数；按每轮出图张数安排固定轮次，超量截断，不足时不自动补齐，不修改工作流节点参数。",
            }
        )
    expected = {
        "type": "number" if maximum == 4 else "integer",
        "label": fields.get("label"),
        "default": 1,
        "min": 1,
        "max": maximum,
        "request_key": "count",
    }
    if "step" in fields:
        expected["step"] = 1
    if (
        fields != expected
        or fields.get("label") not in labels
        or description not in descriptions
    ):
        return descriptor
    upgraded = {**descriptor, "max": BATCH_LIMIT}
    if description:
        upgraded["description"] = description.replace(
            f"取值范围：[1, {maximum}]。", f"取值范围：[1, {BATCH_LIMIT}]。"
        )
    return upgraded


def _normalize_parameters(value: Any) -> dict[str, dict[str, Any]]:
    """Normalize model parameter descriptors while preserving unknown fields."""

    if isinstance(value, str):
        try:
            value = json.loads(value)
        except json.JSONDecodeError:
            value = None
    if not isinstance(value, dict):
        value = {}
    result: dict[str, dict[str, Any]] = {}
    for key, descriptor in value.items():
        name = _text(key, 64)
        if not name or not isinstance(descriptor, dict):
            continue
        item = dict(descriptor)
        item["type"] = _text(item.get("type"), 16) or (
            "json" if isinstance(item.get("default"), (dict, list)) else "text"
        )
        item["label"] = _text(item.get("label"), 96) or name
        item["request_key"] = _text(item.get("request_key"), 96) or name
        if (
            name in MODEL_SCHEDULING_KEYS
            or item["request_key"] in MODEL_SCHEDULING_KEYS
        ):
            continue
        result[name] = item
    if not result:
        result = {name: dict(item) for name, item in COMMON_MODEL_PARAMETERS.items()}
    for control, defaults in BATCH_PARAMETERS.items():
        aliases = {"count", "n"} if control == "count" else {control}
        name = next(
            (
                key
                for key, item in result.items()
                if key in value
                and (key in aliases or item.get("request_key") in aliases)
            ),
            control,
        )
        configured = result.get(name, {}) if name in value else {}
        if name == "count":
            configured = _upgrade_count_preset(configured)
        result[name] = {**defaults, **configured, "request_key": control}
        # Only injected presets set policy defaults; an existing schema's
        # omitted switches always mean true, including count aliases.
        for flag in PARAMETER_POLICY_FIELDS:
            if configured and flag not in configured:
                result[name].pop(flag, None)
        if not configured.get("description"):
            lower = result[name].get("min")
            upper = result[name].get("max")
            lower = 1 if lower is None else lower
            upper = BATCH_LIMIT if upper is None else upper
            result[name]["description"] = (
                f"{defaults['description']}取值范围：[{lower}, {upper}]。"
            )
    for descriptor in result.values():
        for flag in PARAMETER_POLICY_FIELDS:
            if flag in descriptor:
                descriptor[flag] = parameter_flag(descriptor, flag)
    return result


def _model_from_mapping(
    value: dict[str, Any],
    kind: str,
    discovered: dict[str, Any] | None = None,
    *,
    migrate_comfyui: bool = True,
) -> ImageModel:
    """Create a model descriptor from a provider-owned model mapping."""

    model_id = _text(value.get("id"), 160)
    comfy = {}
    if kind == "comfyui" and value.get("comfyui"):
        from .providers.comfyui.workflows import (
            migrate_fixed_outputs,
            normalize_workflow,
        )

        comfy = normalize_workflow(value["comfyui"])
        if migrate_comfyui:
            migrated = migrate_fixed_outputs(
                comfy, value.get("parameters"), value.get("tool")
            )
            value = {**value, **migrated}
            comfy = value["comfyui"]
    native_size, native_source = _native_batch_fields(value, kind, discovered)
    img2img = kind != "nai_direct" and _as_bool(
        value.get("supports_img2img"), kind in {"novelai_official", "agnes"}
    )
    capability_source = _text(value.get("capability_source"), 32) or "manual"
    max_reference_images = max(1, min(8, _as_int(value.get("max_reference_images"), 1)))
    if kind == "novelai_official":
        max_reference_images = model_capabilities(model_id).get(
            "max_reference_images", 1
        )
    supports_negative_prompt = (
        False
        if kind in {"gemini", "agnes"}
        else _as_bool(
            value.get("supports_negative_prompt"),
            kind in {"nai_direct", "novelai_official"},
        )
    )
    if kind == "comfyui":
        bindings = comfy.get("bindings", {})
        references = [
            int(item.get("reference_index", 0))
            for item in bindings.values()
            if item.get("source") == "reference"
        ]
        img2img = bool(references)
        max_reference_images = max(references, default=0) + 1
        supports_negative_prompt = any(
            item.get("source") == "negative_prompt" for item in bindings.values()
        )
        if (
            not migrate_comfyui
            and not comfy.get("execution_policy")
            and not any(item.get("source") == "count" for item in bindings.values())
        ):
            native_size = 1
        elif migrate_comfyui or comfy.get("execution_policy"):
            native_size = positive_batch_size(value.get("native_batch_size")) or 1
            native_source = (
                "manual"
                if native_size != 1 or value.get("native_batch_size_source") == "manual"
                else "default"
            )
    parameters = _model_parameters(value.get("parameters"), kind, model_id)
    if kind == "comfyui":
        seed_keys = {
            key
            for key, binding in comfy.get("bindings", {}).items()
            if binding.get("source") == "seed"
        }
        for name, descriptor in parameters.items():
            if str(descriptor.get("request_key") or name) not in seed_keys:
                continue
            minimum = descriptor.get("min")
            try:
                allows_random = minimum is not None and float(minimum) <= -1
            except (TypeError, ValueError, OverflowError):
                allows_random = False
            if not allows_random:
                # -1 is a plugin-level random sentinel. The binding still
                # retains the node's original nonnegative execution bounds.
                descriptor["min"] = -1
    if kind == "comfyui" and (migrate_comfyui or comfy.get("execution_policy")):
        from .providers.comfyui.workflows import FIXED_OUTPUT_COUNT_DESCRIPTION

        old_description = BATCH_PARAMETERS["count"]["description"]
        for name, descriptor in parameters.items():
            if descriptor.get("request_key", name) == "count":
                description = str(descriptor.get("description") or "")
                if not description or description.startswith(old_description):
                    descriptor["description"] = FIXED_OUTPUT_COUNT_DESCRIPTION
                descriptor["refill_from_history"] = False
    return ImageModel(
        id=model_id,
        name=_text(value.get("name"), 160) or model_id,
        text2img=not img2img
        if kind == "comfyui"
        else _as_bool(value.get("supports_text2img"), True),
        img2img=img2img,
        negative_prompt=supports_negative_prompt,
        max_reference_images=max_reference_images,
        negative_prompt_default=_model_negative_default(value, kind),
        parameters=parameters,
        comfyui=comfy,
        tool=_normalize_tool(
            value.get("tool"),
            img2img,
            max_reference_images,
            supports_negative_prompt,
            kind,
            model_parameters=value.get("parameters"),
            model_id=model_id,
        ),
        capability_source=capability_source,
        novelai_capabilities=model_capabilities(model_id)
        if kind == "novelai_official"
        else {},
        native_batch_size=native_size,
        max_concurrent_requests=max(
            1, min(16, _as_int(value.get("max_concurrent_requests"), 8))
        ),
        native_batch_size_source=native_source,
    )


def _normalize_tool(
    value: Any,
    img2img: bool,
    max_reference_images: int,
    negative_prompt: bool,
    kind: str,
    *,
    model_parameters: Any = None,
    model_id: str = "",
) -> dict[str, Any]:
    """Normalize the LLM-facing model policy without changing model schema."""

    raw = value if isinstance(value, dict) else {}
    if isinstance(model_parameters, str):
        try:
            model_parameters = json.loads(model_parameters)
        except json.JSONDecodeError:
            model_parameters = {}
    removed_aliases = {
        name
        for name, descriptor in (
            model_parameters.items() if isinstance(model_parameters, dict) else ()
        )
        if isinstance(descriptor, dict)
        and descriptor.get("request_key") in MODEL_SCHEDULING_KEYS
    }
    parameters = raw.get("parameters")
    normalized_parameters: dict[str, dict[str, Any]] = {}
    if isinstance(parameters, dict):
        for key, descriptor in parameters.items():
            name = _text(key, 64)
            if (
                name
                and name not in MODEL_SCHEDULING_KEYS
                and name not in removed_aliases
                and isinstance(descriptor, dict)
            ):
                item = dict(descriptor)
                choice_descriptions = item.get("choice_descriptions")
                if isinstance(choice_descriptions, dict):
                    normalized_choices = {
                        choice: description
                        for key, value in choice_descriptions.items()
                        if (choice := _text(key, 160))
                        and (description := _text(value, 1000))
                    }
                    if normalized_choices:
                        item["choice_descriptions"] = normalized_choices
                    else:
                        item.pop("choice_descriptions", None)
                else:
                    item.pop("choice_descriptions", None)
                normalized_parameters[name] = item
    limit_default = max(1, min(8, max_reference_images))
    nai = kind == "nai_direct"
    official = kind == "novelai_official"
    comfy = kind == "comfyui"
    if comfy and (
        _text(raw.get("selection_description"), 1200),
        _text(raw.get("prompt_profile"), 48),
        _text(raw.get("prompt_instructions"), 4000),
    ) == (
        "适合一般自然语言生图需求。",
        "natural_language",
        "使用清晰、连贯的自然语言描述，不要使用英文逗号分隔的 NAI tag 串。",
    ):
        # Only the complete former automatic default is migrated. A custom
        # description or explicit format mixed with custom text stays intact.
        raw = {
            **raw,
            "selection_description": "",
            "prompt_profile": "",
            "prompt_instructions": "",
        }
    return {
        "enabled": _as_bool(raw.get("enabled", raw.get("available_to_llm")), True),
        "selection_description": _text(raw.get("selection_description"), 1200)
        or (
            ""
            if comfy
            else "使用英文标签生成插画。"
            if nai
            else (
                "NovelAI 官方图像生成。参考图片支持哪些用途，请查看查询结果中的 novelai_capabilities。"
                if model_id in MODEL_NAMES
                else "NovelAI 官方图像生成。此模型的参考图片用途尚未核实。"
            )
            if official
            else "适合一般自然语言生图需求。"
        ),
        "prompt_profile": _text(raw.get("prompt_profile"), 48)
        or (
            ""
            if comfy
            else "nai_tags"
            if nai
            else "custom"
            if official
            else "natural_language"
        ),
        "prompt_instructions": _text(raw.get("prompt_instructions"), 4000)
        or (
            ""
            if comfy
            else NAI_TOOL_PROMPT_INSTRUCTIONS
            if nai
            else (
                NOVELAI_OFFICIAL_TOOL_PROMPT_INSTRUCTIONS
                if model_id in MODEL_NAMES
                else NOVELAI_UNKNOWN_TOOL_PROMPT_INSTRUCTIONS
            )
            if official
            else "使用清晰、连贯的自然语言描述，不要使用英文逗号分隔的 NAI tag 串。"
        ),
        "negative_prompt_exposed": (
            _as_bool(
                normalized_parameters.get("negative_prompt", {}).get("exposed"),
                _as_bool(raw.get("negative_prompt_exposed"), True),
            )
            if negative_prompt
            else False
        ),
        "max_reference_images": max(
            1,
            min(limit_default, _as_int(raw.get("max_reference_images"), limit_default)),
        ),
        "parameters": normalized_parameters,
    }


def _normalize_discovered_models(value: Any) -> tuple[dict[str, Any], ...]:
    if not isinstance(value, list):
        return ()
    result: list[dict[str, Any]] = []
    seen: set[str] = set()
    for item in value[:128]:
        if not isinstance(item, dict):
            continue
        model_id = _text(item.get("id"), 160)
        if not model_id or model_id in seen:
            continue
        seen.add(model_id)
        native_size = positive_batch_size(item.get("native_batch_size"))
        result.append(
            {
                "id": model_id,
                "name": _text(item.get("name"), 160) or model_id,
                "supports_text2img": bool(item.get("supports_text2img")),
                "supports_img2img": bool(item.get("supports_img2img")),
                "supports_negative_prompt": bool(item.get("supports_negative_prompt")),
                "max_reference_images": max(
                    0, min(8, _as_int(item.get("max_reference_images"), 0))
                ),
                "capability_source": _text(item.get("capability_source"), 32)
                or "unknown",
                "native_batch_size": native_size or 1,
                "native_batch_size_source": (
                    "remote"
                    if native_size and item.get("native_batch_size_source") != "default"
                    else "default"
                ),
            }
        )
    return tuple(result)


def _model_negative_default(value: dict[str, Any], kind: str) -> str:
    configured = (
        value.get("negative_prompt_default")
        if "negative_prompt_default" in value
        else NAI_DEFAULT_NEGATIVE
        if kind == "nai_direct"
        else ""
    )
    return _text(configured, 4000)
