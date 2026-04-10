# Google AI API Guide

How to use Google's generative AI models for image, video, and music generation via the `google-genai` Python SDK.

## Setup

All three models (Nano Banana Pro, Veo 3, Lyria 3) use the same SDK and API key.

### Install

```bash
pip install google-genai python-dotenv Pillow
```

### Initialize Client

```python
import os
from dotenv import load_dotenv
from google import genai
from google.genai import types

load_dotenv()
client = genai.Client(api_key=os.getenv("GOOGLE_AI_API_KEY"))
```

### .env File

```
GOOGLE_AI_API_KEY=your_api_key_here
```

Get your API key from [Google AI Studio](https://aistudio.google.com/apikey).

---

## Image Generation

### Option A: Nano Banana Pro (Recommended)

Nano Banana Pro (Gemini 3 Pro Image) generates high-fidelity images up to 4K resolution with excellent text rendering and character consistency.

**Model ID:** `gemini-3-pro-image-preview`

```python
response = client.models.generate_content(
    model="gemini-3-pro-image-preview",
    contents=prompt_text,
    config=types.GenerateContentConfig(
        image_config=types.ImageConfig(
            aspect_ratio="16:9",    # "1:1","2:3","3:2","3:4","4:3","4:5","5:4","9:16","16:9","21:9"
            image_size="1K",         # "1K", "2K", "4K"
        ),
    ),
)

# Extract and save image
for part in response.parts:
    if image := part.as_image():
        image.save("output.png")
```

### Option B: Imagen 3 (Fallback)

Imagen 3 is a dedicated image generation model with native negative prompt support.

**Model ID:** `imagen-3.0-generate-002`

```python
response = client.models.generate_images(
    model="imagen-3.0-generate-002",
    prompt=prompt_text,
    config=types.GenerateImagesConfig(
        number_of_images=1,
        aspect_ratio="16:9",        # "1:1", "3:4", "4:3", "9:16", "16:9"
        output_mime_type="image/png",
        include_rai_reason=True,
        # negative_prompt="text, watermark, blurry",  # Imagen supports this natively
    ),
)

# Save image
if response.generated_images:
    response.generated_images[0].image.save("output.png")
```

---

## Video Generation with Veo 3

Veo 3.1 generates 5-8 second video clips at up to 1080p with native audio.

**Model ID:** `veo-3.1-generate-preview`
**Alternative:** `veo-3.0-fast-generate-001` (faster, lower quality)

### Text-to-Video

```python
import time

operation = client.models.generate_videos(
    model="veo-3.1-generate-preview",
    prompt=prompt_text,
    config=types.GenerateVideosConfig(
        number_of_videos=1,
        duration_seconds=8,        # 5 or 8
        aspect_ratio="16:9",       # "16:9" or "9:16"
        enhance_prompt=True,
        person_generation="allow_adult",  # "dont_allow" or "allow_adult"
    ),
)

# Poll until complete (videos take 1-5 minutes)
while not operation.done:
    time.sleep(20)
    operation = client.operations.get(operation)

# Save video
for i, generated_video in enumerate(operation.response.generated_videos):
    client.files.download(file=generated_video.video)
    generated_video.video.save(f"output_{i}.mp4")
```

### Image-to-Video (using keyframe as start frame)

```python
# Load start frame image
image = types.Image.from_file("assets/shot_frames/shot_001_keyframe.png")

operation = client.models.generate_videos(
    model="veo-3.1-generate-preview",
    prompt=prompt_text,
    image=image,
    config=types.GenerateVideosConfig(
        number_of_videos=1,
        duration_seconds=8,
        aspect_ratio="16:9",
        enhance_prompt=True,
    ),
)

# Poll and save (same as above)
while not operation.done:
    time.sleep(20)
    operation = client.operations.get(operation)

generated_video = operation.response.generated_videos[0]
client.files.download(file=generated_video.video)
generated_video.video.save("output.mp4")
```

---

## Music Generation with Lyria 3

Lyria 3 generates high-quality 48kHz stereo audio from text prompts.

**Model IDs:**
- `lyria-3-clip-preview` — 30-second clips
- `lyria-3-pro-preview` — full-length songs

### Generate Music

```python
operation = client.models.generate_music(
    model="lyria-3-clip-preview",
    prompt="Gentle ambient electronic music, slow tempo around 80 BPM, "
           "C minor key, soft synth pads with subtle piano melody, "
           "atmospheric and contemplative mood, building slowly",
    config=types.GenerateMusicConfig(
        duration_seconds=30,
    ),
)

# Poll until complete
while not operation.done:
    time.sleep(10)
    operation = client.operations.get(operation)

# Save audio
audio = operation.response.generated_audios[0]
audio.save("background_music.mp3")
```

---

## Dialogue TTS with Gemini

For generating character dialogue audio, use Gemini's text-to-speech capabilities:

```python
# Using Gemini for TTS-style dialogue generation
response = client.models.generate_content(
    model="gemini-2.5-flash",
    contents=f"Generate a spoken audio clip of this dialogue line: {dialogue_text}",
    config=types.GenerateContentConfig(
        response_modalities=["AUDIO"],
        speech_config=types.SpeechConfig(
            voice_config=types.VoiceConfig(
                prebuilt_voice_config=types.PrebuiltVoiceConfig(
                    voice_name="Kore"  # Options: Puck, Charon, Kore, Fenrir, Aoede, Leda, Orus, Zephyr
                )
            )
        ),
    ),
)

# Save audio
for part in response.parts:
    if part.inline_data and part.inline_data.mime_type.startswith("audio"):
        with open("dialogue.wav", "wb") as f:
            f.write(part.inline_data.data)
```

---

## Error Handling

Common errors and how to handle them:

```python
from google.genai.errors import ClientError, ServerError

try:
    response = client.models.generate_images(...)
except ClientError as e:
    if "SAFETY" in str(e) or "blocked" in str(e).lower():
        print(f"Content filtered by safety policy: {e}")
    elif "quota" in str(e).lower():
        print(f"Rate limited. Wait and retry: {e}")
    elif "not found" in str(e).lower():
        print(f"Model not available. Try fallback model: {e}")
    else:
        print(f"Client error: {e}")
except ServerError as e:
    print(f"Server error (retry after delay): {e}")
```

## Rate Limits

- Imagen 3: ~10 images/minute on free tier
- Veo 3: ~2-5 videos/minute (async, longer generation time)
- Lyria 3: ~5 clips/minute

Add delays between requests to stay within limits:
```python
import time
time.sleep(6)  # 6 seconds between image requests = ~10/minute
```
