"""Providers with a free tier that need only an address, a key and a name.

Addresses, sign-up notes and free model ids were compared with the MIT-licensed
FreeLLMAPI project (github.com/tashfeenahmed/freellmapi) in December 2026. Gateways
that resell access of unclear origin, or that need a disguised client, are left out.
"""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class FreeProvider:
    provider_id: str
    display_name: str
    env_prefix: str
    base_url: str
    website_url: str
    credential_url: str
    note: str
    logo_filename: str = "gateway.svg"
    # Set when paid models share the list, so only free ones show at first.
    filtered: bool = False
    free_models: frozenset[str] = frozenset()
    # Models here answer an error when asked for parallel tool calls.
    single_tool_calls: bool = False


FREE_PROVIDERS = (
    FreeProvider(
        "zhipu",
        "Zhipu BigModel",
        "ZHIPU",
        "https://open.bigmodel.cn/api/paas/v4",
        "https://open.bigmodel.cn/",
        "https://open.bigmodel.cn/usercenter/apikeys",
        "Free GLM Flash models, one request at a time. Keys from z.ai belong "
        "under Z.ai API instead. Sign-up needs a phone number.",
        logo_filename="zhipu-color.svg",
        filtered=True,
        free_models=frozenset({"glm-4.7-flash", "glm-4.6v-flash", "glm-4.5-flash"}),
    ),
    FreeProvider(
        "modelscope",
        "ModelScope",
        "MODELSCOPE",
        "https://api-inference.modelscope.cn/v1",
        "https://modelscope.cn/",
        "https://modelscope.cn/my/myaccesstoken",
        "Daily free credits. The account must be linked to an Alibaba Cloud "
        "China account with real-name verification.",
        logo_filename="modelscope-color.svg",
    ),
    FreeProvider(
        "modelscope_intl",
        "ModelScope International",
        "MODELSCOPE_INTL",
        "https://api-inference.modelscope.ai/v1",
        "https://modelscope.ai/",
        "https://modelscope.ai/my/myaccesstoken",
        "Daily free credits for non-commercial use. Separate from modelscope.cn; "
        "needs an identity-verified Alibaba Cloud account.",
        logo_filename="modelscope-color.svg",
    ),
    FreeProvider(
        "volcengine",
        "Volcengine Ark",
        "VOLCENGINE",
        "https://ark.cn-beijing.volces.com/api/v3",
        "https://www.volcengine.com/product/ark",
        "https://console.volcengine.com/ark",
        "ByteDance's Doubao models. A daily reward quota for individual "
        "developers; needs Chinese real-name verification.",
        logo_filename="volcengine-color.svg",
    ),
    FreeProvider(
        "longcat",
        "LongCat",
        "LONGCAT",
        "https://api.longcat.chat/openai/v1",
        "https://longcat.chat/",
        "https://longcat.chat/platform",
        "Meituan's LongCat models with a daily free quota. Email sign-up works "
        "outside China.",
        logo_filename="longcat-color.svg",
    ),
    FreeProvider(
        "radeon",
        "AMD Radeon Cloud",
        "RADEON_CLOUD",
        "https://developer.amd.com.cn/radeon/api/v1",
        "https://developer.amd.com.cn/radeon/tokenfactory",
        "https://developer.amd.com.cn/radeon/tokenfactory",
        "Shared open models on AMD hardware, with free daily credits. The model "
        "list changes often. Sign-up needs a phone number.",
        logo_filename="amdradeoncloud-color.svg",
        single_tool_calls=True,
    ),
    FreeProvider(
        "sealion",
        "SEA-LION",
        "SEALION",
        "https://api.sea-lion.ai/v1",
        "https://sea-lion.ai/",
        "https://sea-lion.ai",
        "AI Singapore's models for Southeast Asian languages. Google sign-in, no card.",
    ),
    FreeProvider(
        "typhoon",
        "Typhoon",
        "TYPHOON",
        "https://api.opentyphoon.ai/v1",
        "https://opentyphoon.ai/",
        "https://playground.opentyphoon.ai",
        "Free research API for Thai and English models.",
    ),
    FreeProvider(
        "pollinations",
        "Pollinations",
        "POLLINATIONS",
        "https://gen.pollinations.ai/v1",
        "https://pollinations.ai/",
        "https://enter.pollinations.ai",
        "Community-run open models. Free capacity refills every hour.",
        logo_filename="pollinations.svg",
    ),
    FreeProvider(
        "requesty",
        "Requesty",
        "REQUESTY",
        "https://router.requesty.ai/v1",
        "https://www.requesty.ai/",
        "https://www.requesty.ai",
        "Gateway with a free tier shared by all its free models. No card.",
        filtered=True,
    ),
    FreeProvider(
        "anyapi",
        "AnyAPI",
        "ANYAPI",
        "https://api.anyapi.ai/v1",
        "https://anyapi.ai/",
        "https://anyapi.ai",
        "Gateway with a small daily free token allowance. No card.",
        filtered=True,
    ),
    FreeProvider(
        "bazaarlink",
        "BazaarLink",
        "BAZAARLINK",
        "https://bazaarlink.ai/api/v1",
        "https://bazaarlink.ai/",
        "https://bazaarlink.ai",
        "Only the auto:free route is free: it picks whichever free model is "
        "available. No card.",
        filtered=True,
        free_models=frozenset({"auto:free"}),
    ),
    FreeProvider(
        "unorouter",
        "UnoRouter",
        "UNOROUTER",
        "https://api.unorouter.com/v1",
        "https://unorouter.com/",
        "https://unorouter.com",
        "Gateway whose free models end in :free and allow about one request a "
        "minute, so it suits backups only.",
        filtered=True,
    ),
    FreeProvider(
        "powertokens",
        "PowerTokens",
        "POWERTOKENS",
        "https://api.powertokens.ai/v1",
        "https://www.powertokens.ai/",
        "https://www.powertokens.ai",
        "Gateway where GLM-4.7-Flash is free. Everything else is paid.",
        filtered=True,
        free_models=frozenset({"glm-4.7-flash"}),
    ),
)
