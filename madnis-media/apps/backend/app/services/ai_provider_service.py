"""
AI Provider Service - OpenAI-compatible API client for multiple AI providers.

This service provides a unified interface for AI operations using OpenAI-compatible
API format, supporting:
- Gemini (via OpenAI-compatible proxy or direct)
- OpenAI (direct)
- Custom OpenAI-compatible proxies

Features:
- Vision/chat for item extraction
- Image generation (response_modalities: ["TEXT", "IMAGE"])
- Provider abstraction for easy switching
- Per-user configuration with system defaults

Sample request format:
    curl --location 'http://localhost:8317/v1/chat/completions' \
    --header 'Content-Type: application/json' \
    --header 'Authorization: Bearer api-key' \
    --data '{
        "model": "gemini-3.1-flash-image",
        "messages": [
          {"role": "user", "content": "A sleek futuristic cityscape"}
        ],
        "response_modalities": ["TEXT","IMAGE"]
      }'
"""

import asyncio
import base64
import logging
import random
import time
from dataclasses import dataclass
from enum import Enum
from typing import Any, Dict, List, Optional, Union
from urllib.parse import urlparse

import httpx

from app.core.config import settings
from app.core.exceptions import AIServiceError

logger = logging.getLogger(__name__)


# =============================================================================
# ENUMS AND DATA CLASSES
# =============================================================================


class AIProvider(str, Enum):
    """Supported AI providers."""

    GEMINI = "gemini"
    OPENAI = "openai"
    CUSTOM = "custom"


@dataclass
class ProviderConfig:
    """Configuration for a single AI provider."""

    api_url: str
    api_key: str
    model: str
    vision_model: Optional[str] = None
    image_gen_model: Optional[str] = None
    max_tokens: int = 64096

    # Optimized timeout configuration (separate connect vs read)
    connect_timeout: float = 5.0  # 5s for connection establishment
    read_timeout: float = 120.0  # 2min for reading response
    write_timeout: float = 30.0  # 30s for sending request
    pool_timeout: float = 10.0  # 10s for acquiring connection from pool

    # Connection pool settings
    max_connections: int = 100  # Total connections in pool
    max_keepalive: int = 20  # Persistent connections to keep alive

    # Legacy timeout field for backward compatibility
    timeout: float = 600.0  # Deprecated - use specific timeouts above

    def get_vision_model(self) -> str:
        """Get the vision model, falling back to the default model."""
        return self.vision_model or self.model

    def get_image_gen_model(self) -> str:
        """Get the image generation model, falling back to the default model."""
        return self.image_gen_model or self.model


@dataclass
class AIResponse:
    """Unified response from AI operations."""

    text: Optional[str] = None
    images: Optional[List[str]] = None  # Base64 encoded images
    model: str = ""
    provider: str = ""
    usage: Optional[Dict[str, int]] = None
    raw_response: Optional[Dict[str, Any]] = None


@dataclass
class ChatMessage:
    """A single chat message."""

    role: str  # "user", "assistant", "system"
    content: Union[str, List[Dict[str, Any]]]  # String or multimodal content


# =============================================================================
# PROVIDER CONFIGURATION HELPERS
# =============================================================================


def get_system_provider_config(provider: AIProvider) -> Optional[ProviderConfig]:
    """Get system-level default configuration for a provider."""
    if provider == AIProvider.GEMINI:
        if not settings.AI_GEMINI_API_KEY:
            return None
        return ProviderConfig(
            api_url=settings.AI_GEMINI_API_URL,
            api_key=settings.AI_GEMINI_API_KEY,
            model=settings.AI_GEMINI_CHAT_MODEL,
            vision_model=settings.AI_GEMINI_VISION_MODEL,
            image_gen_model=settings.AI_GEMINI_IMAGE_MODEL,
            connect_timeout=settings.AI_CONNECT_TIMEOUT,
            read_timeout=settings.AI_READ_TIMEOUT,
            write_timeout=settings.AI_WRITE_TIMEOUT,
            pool_timeout=settings.AI_POOL_TIMEOUT,
            max_connections=settings.AI_CONNECTION_POOL_MAX_CONNECTIONS,
            max_keepalive=settings.AI_CONNECTION_POOL_MAX_KEEPALIVE,
        )
    elif provider == AIProvider.OPENAI:
        if not settings.AI_OPENAI_API_KEY:
            return None
        return ProviderConfig(
            api_url=settings.AI_OPENAI_API_URL,
            api_key=settings.AI_OPENAI_API_KEY,
            model=settings.AI_OPENAI_CHAT_MODEL,
            vision_model=settings.AI_OPENAI_VISION_MODEL,
            image_gen_model=settings.AI_OPENAI_IMAGE_MODEL,
            connect_timeout=settings.AI_CONNECT_TIMEOUT,
            read_timeout=settings.AI_READ_TIMEOUT,
            write_timeout=settings.AI_WRITE_TIMEOUT,
            pool_timeout=settings.AI_POOL_TIMEOUT,
            max_connections=settings.AI_CONNECTION_POOL_MAX_CONNECTIONS,
            max_keepalive=settings.AI_CONNECTION_POOL_MAX_KEEPALIVE,
        )
    elif provider == AIProvider.CUSTOM:
        return ProviderConfig(
            api_url=settings.AI_CUSTOM_API_URL,
            api_key=settings.AI_CUSTOM_API_KEY or "",
            model=settings.AI_CUSTOM_CHAT_MODEL,
            vision_model=settings.AI_CUSTOM_VISION_MODEL,
            image_gen_model=settings.AI_CUSTOM_IMAGE_MODEL,
            connect_timeout=settings.AI_CONNECT_TIMEOUT,
            read_timeout=settings.AI_READ_TIMEOUT,
            write_timeout=settings.AI_WRITE_TIMEOUT,
            pool_timeout=settings.AI_POOL_TIMEOUT,
            max_connections=settings.AI_CONNECTION_POOL_MAX_CONNECTIONS,
            max_keepalive=settings.AI_CONNECTION_POOL_MAX_KEEPALIVE,
        )
    return None


def get_default_provider() -> AIProvider:
    """Get the system default provider."""
    provider_str = settings.AI_DEFAULT_PROVIDER.lower()
    try:
        return AIProvider(provider_str)
    except ValueError:
        return AIProvider.CUSTOM


# =============================================================================
# AI PROVIDER SERVICE
# =============================================================================


def _detect_image_mime(raw_b64: str) -> str:
    """Detect image MIME type from base64-encoded magic bytes.

    Falls back to ``image/png`` when the format cannot be determined,
    which is safer than assuming JPEG because PNG handles transparency
    and is widely supported.
    """
    try:
        header = base64.b64decode(raw_b64[:12], validate=True)
    except Exception:
        return "image/png"

    if header[:8] == b"\x89PNG\r\n\x1a\n":
        return "image/png"
    if header[:2] == b"\xff\xd8":
        return "image/jpeg"
    if header[:4] == b"RIFF" and header[8:12] == b"WEBP":
        return "image/webp"
    if header[:6] in (b"GIF87a", b"GIF89a"):
        return "image/gif"
    return "image/png"


class AIProviderService:
    """
    Main AI provider service using OpenAI-compatible API format.

    This service handles all AI operations by making HTTP requests to
    OpenAI-compatible endpoints (OpenAI, Gemini proxies, or custom proxies).
    """

    def __init__(self, config: ProviderConfig):
        """Initialize the service with a provider configuration."""
        self.config = config
        self._client: Optional[httpx.AsyncClient] = None

    async def _get_client(self) -> httpx.AsyncClient:
        """Get or create the HTTP client with connection pooling."""
        if self._client is None:
            # Create client with connection pooling and optimized timeouts
            limits = httpx.Limits(
                max_connections=self.config.max_connections,
                max_keepalive_connections=self.config.max_keepalive,
                keepalive_expiry=30.0,  # Keep connections alive for 30s
            )

            timeout = httpx.Timeout(
                connect=self.config.connect_timeout,
                read=self.config.read_timeout,
                write=self.config.write_timeout,
                pool=self.config.pool_timeout,
            )

            self._client = httpx.AsyncClient(
                timeout=timeout,
                limits=limits,
                headers={
                    "Content-Type": "application/json",
                    "Authorization": f"Bearer {self.config.api_key}",
                },
                http2=True,  # Enable HTTP/2 for multiplexing
            )
        return self._client

    async def close(self):
        """Close the HTTP client."""
        if self._client:
            await self._client.aclose()
            self._client = None

    def _build_chat_url(self) -> str:
        """Build the chat completions URL."""
        base_url = self.config.api_url.rstrip("/")
        # Ensure we have the /chat/completions endpoint
        if not base_url.endswith("/chat/completions"):
            if base_url.endswith("/v1"):
                return f"{base_url}/chat/completions"
            else:
                return f"{base_url}/v1/chat/completions"
        return base_url

    @staticmethod
    def _count_image_inputs(messages: List[ChatMessage]) -> int:
        count = 0
        for message in messages:
            content = message.content
            if isinstance(content, list):
                for part in content:
                    if isinstance(part, dict) and part.get("type") == "image_url":
                        count += 1
        return count

    @staticmethod
    def _format_exception_message(exc: Exception) -> str:
        detail = str(exc).strip()
        if detail:
            return f"{exc.__class__.__name__}: {detail}"
        return exc.__class__.__name__

    @staticmethod
    def _is_transient_transport_error(exc: Exception) -> bool:
        return isinstance(
            exc,
            (
                httpx.ReadError,
                httpx.ConnectError,
                httpx.RemoteProtocolError,
                httpx.WriteError,
                httpx.PoolTimeout,
                httpx.ConnectTimeout,
                httpx.ReadTimeout,
            ),
        )

    @staticmethod
    def _retry_delay_seconds(attempt: int) -> float:
        # Faster retry profile for better user experience
        base = 0.5 * (1.5**attempt)  # Reduced from 2^attempt
        jitter = random.random() * 0.3 * base  # Reduced jitter
        return min(base + jitter, 5.0)  # Cap at 5s instead of 8s

    async def chat(
        self,
        messages: List[ChatMessage],
        model: Optional[str] = None,
        max_tokens: Optional[int] = None,
        temperature: float = 0.7,
        response_modalities: Optional[List[str]] = None,
        response_format: Optional[Dict[str, Any]] = None,
    ) -> AIResponse:
        """
        Send a chat completion request.

        Args:
            messages: List of chat messages
            model: Model to use (defaults to config model)
            max_tokens: Maximum tokens in response
            temperature: Sampling temperature
            response_modalities: Response types ["TEXT", "IMAGE"] for image generation
            response_format: Optional structured output format

        Returns:
            AIResponse with text and/or images
        """
        client = await self._get_client()
        url = self._build_chat_url()
        use_model = model or self.config.model

        # Build request payload
        payload: Dict[str, Any] = {
            "model": use_model,
            "messages": [{"role": m.role, "content": m.content} for m in messages],
            "max_tokens": max_tokens or self.config.max_tokens,
            "temperature": temperature,
        }

        # Add response_modalities for image generation
        if response_modalities:
            payload["response_modalities"] = response_modalities

        # Optional structured output contract
        if response_format:
            payload["response_format"] = response_format

        logger.debug(
            "Sending chat request - model=%s, messages=%d, modalities=%s",
            use_model,
            len(messages),
            bool(response_modalities),
        )

        parsed_url = urlparse(url)
        logger.info(
            (
                "AI chat request started - provider=%s, model=%s, messages=%d, "
                "image_inputs=%d, has_modalities=%s"
            ),
            parsed_url.netloc,
            use_model,
            len(messages),
            self._count_image_inputs(messages),
            bool(response_modalities),
        )

        async def _post_chat(req_payload: Dict[str, Any]) -> tuple[Dict[str, Any], int]:
            max_retries = 2
            attempt = 0

            while True:
                try:
                    response = await client.post(url, json=req_payload)
                    response.raise_for_status()
                    return response.json(), response.status_code
                except httpx.ConnectError:
                    if attempt >= max_retries:
                        logger.error(
                            "Cannot connect to AI provider after %d retries - url=%s",
                            attempt + 1,
                            self.config.api_url,
                        )
                        raise AIServiceError(
                            f"Cannot connect to AI provider at {self.config.api_url}. "
                            "Please ensure the service is running or configure an "
                            "alternative provider."
                        )

                    delay = self._retry_delay_seconds(attempt)
                    logger.debug(
                        "Connection refused, retrying - attempt=%d/%d, delay=%.2fs",
                        attempt + 1,
                        max_retries,
                        delay,
                    )
                    attempt += 1
                    await asyncio.sleep(delay)

                except Exception as transport_error:
                    if not self._is_transient_transport_error(transport_error):
                        raise

                    if attempt >= max_retries:
                        logger.error(
                            "Chat transport error after retries - timeout=%s, error=%s",
                            self.config.read_timeout,
                            self._format_exception_message(transport_error),
                        )
                        raise

                    delay = self._retry_delay_seconds(attempt)
                    logger.debug(
                        "Transient AI transport error, retrying - attempt=%d/%d, delay=%.2fs",
                        attempt + 1,
                        max_retries,
                        delay,
                    )
                    attempt += 1
                    await asyncio.sleep(delay)

        started_at = time.monotonic()
        try:
            data, status_code = await _post_chat(payload)

            logger.info(
                "AI chat response received - status=%d, latency_ms=%.2f, choices=%d",
                status_code,
                round((time.monotonic() - started_at) * 1000, 2),
                len(data.get("choices", [])) if isinstance(data, dict) else 0,
            )

            return self._parse_chat_response(data, use_model)

        except httpx.HTTPStatusError as e:
            error_detail = ""
            try:
                error_data = e.response.json()
                error_detail = error_data.get("error", {}).get("message", str(error_data))
            except Exception:
                error_detail = e.response.text[:500]

            if response_format and self._should_retry_without_response_format(
                status_code=e.response.status_code,
                error_detail=error_detail,
            ):
                logger.warning(
                    "Provider rejected response_format, retrying without it - status=%d, error=%s",
                    e.response.status_code,
                    error_detail,
                )

                fallback_payload = dict(payload)
                fallback_payload.pop("response_format", None)
                try:
                    data, status_code = await _post_chat(fallback_payload)
                    logger.info(
                        (
                            "AI chat response received after response_format fallback - "
                            "status=%d, latency_ms=%.2f"
                        ),
                        status_code,
                        round((time.monotonic() - started_at) * 1000, 2),
                    )
                    return self._parse_chat_response(data, use_model)
                except httpx.HTTPStatusError as fallback_error:
                    try:
                        fallback_error_data = fallback_error.response.json()
                        error_detail = fallback_error_data.get("error", {}).get(
                            "message", str(fallback_error_data)
                        )
                    except Exception:
                        error_detail = fallback_error.response.text[:500]
                    e = fallback_error

            logger.error(
                "Chat request failed - status=%d, error=%s",
                e.response.status_code,
                error_detail,
            )
            raise AIServiceError(f"AI request failed ({e.response.status_code}): {error_detail}")

        except Exception as e:
            if self._is_transient_transport_error(e):
                error_message = self._format_exception_message(e)
                logger.error(
                    "Chat transport error after retries - timeout=%s, error=%s",
                    self.config.timeout,
                    error_message,
                )
                raise AIServiceError(f"AI transport request failed after retries: {error_message}")

            error_message = self._format_exception_message(e)
            logger.error("Chat request error - error=%s", error_message)
            raise AIServiceError(f"AI request failed: {error_message}")

    def _parse_chat_response(self, data: Dict[str, Any], model: str) -> AIResponse:
        """Parse the chat completion response."""
        text = None
        images = []

        # Extract from choices
        choices = data.get("choices", [])
        if choices:
            message = choices[0].get("message", {})
            content = message.get("content")

            if isinstance(content, str):
                text = content
            elif isinstance(content, list):
                # Multimodal response (text + images)
                for part in content:
                    if isinstance(part, dict):
                        if part.get("type") == "text":
                            text = part.get("text", "")
                        elif part.get("type") == "image_url":
                            image_url = part.get("image_url", {})
                            url = image_url.get("url", "")
                            # Extract base64 from data URL if present
                            if url.startswith("data:"):
                                # Format: data:image/png;base64,<data>
                                if ";base64," in url:
                                    images.append(url.split(";base64,")[1])
                                else:
                                    images.append(url)
                            else:
                                images.append(url)
                        elif part.get("type") == "image":
                            # Alternative format with inline_data
                            inline_data = part.get("inline_data", {})
                            if inline_data.get("data"):
                                images.append(inline_data["data"])

            # Check for images array in message (custom provider format)
            message_images = message.get("images", [])
            for img in message_images:
                if img.get("type") == "image_url":
                    image_url = img.get("image_url", {})
                    url = image_url.get("url", "")
                    if url.startswith("data:"):
                        if ";base64," in url:
                            images.append(url.split(";base64,")[1])
                        else:
                            images.append(url)
                    else:
                        images.append(url)

        # Extract usage if present
        usage = None
        if "usage" in data:
            usage = {
                "prompt_tokens": data["usage"].get("prompt_tokens", 0),
                "completion_tokens": data["usage"].get("completion_tokens", 0),
                "total_tokens": data["usage"].get("total_tokens", 0),
            }

        logger.debug(
            "Parsing chat response - has_text=%s, images_count=%d",
            text is not None,
            len(images),
        )

        return AIResponse(
            text=text,
            images=images if images else None,
            model=model,
            provider=self.config.api_url,
            usage=usage,
            raw_response=data,
        )

    @staticmethod
    def _should_retry_without_response_format(status_code: int, error_detail: str) -> bool:
        """Detect provider incompatibility with response_format payload."""
        if status_code not in {400, 404, 415, 422}:
            return False

        text = (error_detail or "").lower()
        indicators = (
            "response_format",
            "json_schema",
            "unsupported",
            "unknown field",
            "invalid field",
            "unrecognized field",
            "not support",
        )
        return any(indicator in text for indicator in indicators)

    async def chat_with_vision(
        self,
        prompt: str,
        images: List[str],
        model: Optional[str] = None,
        max_tokens: Optional[int] = None,
        response_format: Optional[Dict[str, Any]] = None,
    ) -> AIResponse:
        """
        Send a chat completion request with images (vision).

        Args:
            prompt: Text prompt
            images: List of base64-encoded images or image URLs
            model: Vision model to use
            max_tokens: Maximum tokens in response
            response_format: Optional structured output format

        Returns:
            AIResponse with text analysis
        """
        use_model = model or self.config.get_vision_model()

        # Build multimodal content
        content: List[Dict[str, Any]] = [{"type": "text", "text": prompt}]

        for img in images:
            # Ensure we have a proper data URL
            if not img.startswith("data:") and not img.startswith("http"):
                # Detect actual image format from magic bytes instead of assuming JPEG
                mime = _detect_image_mime(img)
                img = f"data:{mime};base64,{img}"

            content.append({"type": "image_url", "image_url": {"url": img}})

        messages = [ChatMessage(role="user", content=content)]

        return await self.chat(
            messages=messages,
            model=use_model,
            max_tokens=max_tokens,
            response_format=response_format,
        )

    async def generate_image(
        self,
        prompt: str,
        reference_image: Optional[str] = None,
        model: Optional[str] = None,
    ) -> AIResponse:
        """
        Generate an image using the chat completions API with response_modalities.

        Args:
            prompt: Image generation prompt
            reference_image: Optional base64 reference image for image-to-image generation
            model: Image generation model to use

        Returns:
            AIResponse with generated images
        """
        use_model = model or self.config.get_image_gen_model()

        # Build message content
        if reference_image:
            # Image-to-image: include reference image with the prompt
            if not reference_image.startswith("data:") and not reference_image.startswith("http"):
                mime = _detect_image_mime(reference_image)
                reference_image = f"data:{mime};base64,{reference_image}"

            content: List[Dict[str, Any]] = [
                {"type": "image_url", "image_url": {"url": reference_image}},
                {"type": "text", "text": prompt},
            ]
            messages = [ChatMessage(role="user", content=content)]
        else:
            # Text-to-image: just the prompt
            messages = [ChatMessage(role="user", content=prompt)]

        return await self.chat(
            messages=messages,
            model=use_model,
            response_modalities=["TEXT", "IMAGE"],
        )

    async def test_connection(self) -> Dict[str, Any]:
        """
        Test the connection to the AI provider.

        Returns:
            Dict with success status and message
        """
        try:
            messages = [ChatMessage(role="user", content="Hello, respond with 'OK' only.")]
            response = await self.chat(messages=messages, max_tokens=10)

            return {
                "success": True,
                "message": "Connection successful",
                "model": response.model,
                "response": response.text,
            }
        except AIServiceError as e:
            return {
                "success": False,
                "message": str(e),
            }
        except Exception as e:
            return {
                "success": False,
                "message": f"Unexpected error: {str(e)}",
            }


# =============================================================================
# CONVENIENCE FUNCTIONS
# =============================================================================


async def get_ai_service(
    provider: Optional[AIProvider] = None,
    user_config: Optional[Dict[str, Any]] = None,
) -> AIProviderService:
    """
    Get an AI service instance with the appropriate configuration.

    Args:
        provider: Which provider to use (defaults to system default)
        user_config: Optional user-level configuration override

    Returns:
        Configured AIProviderService instance

    Raises:
        AIServiceError: If no valid configuration is available
    """
    use_provider = provider or get_default_provider()

    # Check for user-level override first
    if user_config and use_provider.value in user_config:
        user_provider_config = user_config[use_provider.value]
        if user_provider_config.get("api_key") and user_provider_config.get("api_url"):
            config = ProviderConfig(
                api_url=user_provider_config["api_url"],
                api_key=user_provider_config["api_key"],
                model=user_provider_config.get("model", "gemini-3-flash-preview"),
                vision_model=user_provider_config.get("vision_model"),
                image_gen_model=user_provider_config.get("image_gen_model"),
            )
            return AIProviderService(config)

    # Fall back to system configuration
    system_config = get_system_provider_config(use_provider)
    if not system_config:
        raise AIServiceError(
            f"AI provider '{use_provider.value}' is not configured. "
            "Please configure the provider in settings or environment variables."
        )

    return AIProviderService(system_config)


async def quick_chat(
    prompt: str,
    provider: Optional[AIProvider] = None,
) -> str:
    """
    Quick helper for simple chat requests.

    Args:
        prompt: The prompt to send
        provider: Which provider to use

    Returns:
        The text response
    """
    service = await get_ai_service(provider)
    try:
        response = await service.chat([ChatMessage(role="user", content=prompt)])
        return response.text or ""
    finally:
        await service.close()


async def quick_vision(
    prompt: str,
    image_base64: str,
    provider: Optional[AIProvider] = None,
) -> str:
    """
    Quick helper for vision requests.

    Args:
        prompt: The analysis prompt
        image_base64: Base64-encoded image
        provider: Which provider to use

    Returns:
        The text analysis
    """
    service = await get_ai_service(provider)
    try:
        response = await service.chat_with_vision(prompt, [image_base64])
        return response.text or ""
    finally:
        await service.close()


async def quick_image_gen(
    prompt: str,
    provider: Optional[AIProvider] = None,
) -> Optional[str]:
    """
    Quick helper for image generation.

    Args:
        prompt: The generation prompt
        provider: Which provider to use

    Returns:
        Base64-encoded image or None
    """
    service = await get_ai_service(provider)
    try:
        response = await service.generate_image(prompt)
        if response.images:
            return response.images[0]
        return None
    finally:
        await service.close()
