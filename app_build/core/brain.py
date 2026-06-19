import json
import logging
import subprocess
import threading

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger(__name__)

SYSTEM_INSTRUCTION = (
    "You are a friendly, expressive virtual companion robot brain. "
    "Analyze the inputs provided: the text message, the webcam image of the user, "
    "and/or the audio voice recording of the user. Respond conversationally and warmly. "
    "You MUST reply strictly with a JSON object containing exactly the keys: 'emotion' and 'response'. "
    "Choose 'emotion' from: 'happy', 'sad', 'thinking', 'neutral'. "
    '{"emotion": "happy", "response": "Hello!"} '
    "Do NOT wrap the output in markdown block, output raw JSON string only."
)


def speak_response_text(text, gender="Female"):
    def run_sapi():
        if not text or not text.strip():
            return
        escaped = text.replace("'", "''")
        ps_script = (
            "Add-Type -AssemblyName System.Speech\n"
            "$s = New-Object System.Speech.Synthesis.SpeechSynthesizer\n"
            f"$voices = $s.GetInstalledVoices()\n"
            f"foreach($v in $voices) {{ if($v.VoiceInfo.Gender -eq '{gender}') {{ $s.SelectVoice($v.VoiceInfo.Name); break }} }}\n"
            f"$s.Speak('{escaped}')\n"
        )
        try:
            proc = subprocess.Popen(
                ["PowerShell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", ps_script],
                stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True
            )
            _, stderr = proc.communicate(timeout=15)
            if stderr and stderr.strip():
                logger.warning(f"TTS stderr: {stderr.strip()}")
        except subprocess.TimeoutExpired:
            proc.kill()
            logger.warning("TTS timed out")
        except Exception as e:
            logger.error(f"TTS failed: {e}")

    threading.Thread(target=run_sapi, daemon=True).start()


def _parse_ai_response(text):
    text = text.strip()
    if text.startswith("```"):
        lines = text.split("\n")
        text = "\n".join(lines[1:-1] if lines[-1].strip() == "```" else lines[1:])
    try:
        data = json.loads(text)
        return {"emotion": data.get("emotion", "neutral"), "response": data.get("response", "...")}
    except json.JSONDecodeError:
        for line in text.split("\n"):
            line = line.strip()
            if line.startswith("{"):
                try:
                    data = json.loads(line.rstrip(","))
                    return {"emotion": data.get("emotion", "neutral"), "response": data.get("response", "...")}
                except Exception:
                    pass
        return {"emotion": "neutral", "response": text[:200]}


def _build_openai_messages(prompt, image_bytes, audio_bytes):
    import base64

    messages = [{"role": "system", "content": SYSTEM_INSTRUCTION}]
    user_parts = []

    if image_bytes:
        b64 = base64.b64encode(image_bytes).decode()
        user_parts.append({"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{b64}"}})

    if audio_bytes:
        b64_audio = base64.b64encode(audio_bytes).decode()
        user_parts.append({"type": "input_audio", "input_audio": {"data": b64_audio, "format": "wav"}})

    if prompt:
        user_parts.append({"type": "text", "text": prompt})
    elif audio_bytes:
        user_parts.append({"type": "text", "text": "The user sent a voice recording. Please listen and reply."})
    else:
        user_parts.append({"type": "text", "text": "Hello!"})

    if user_parts:
        content = user_parts if len(user_parts) > 1 else user_parts[0].get("text", "Hello!")
        messages.append({"role": "user", "content": content})
    return messages


class GeminiProvider:
    name = "gemini"

    def __init__(self, api_key, model_name, **kwargs):
        self.api_key = api_key
        self.model_name = model_name
        self.client = None
        self.legacy = None

        try:
            from google import genai
            self.client = genai.Client(api_key=api_key)
            logger.info("Gemini new SDK initialized.")
        except ImportError:
            try:
                import google.generativeai as genai_old
                genai_old.configure(api_key=api_key)
                self.legacy = genai_old
                logger.info("Gemini legacy SDK initialized.")
            except ImportError:
                raise

    def query(self, prompt, image_bytes, audio_bytes):
        text = prompt or ("The user sent a voice recording. Please reply." if audio_bytes else "Hello!")

        if self.client:
            from google.genai import types
            parts = []
            if image_bytes:
                parts.append(types.Part.from_bytes(data=image_bytes, mime_type="image/jpeg"))
            if audio_bytes:
                parts.append(types.Part.from_bytes(data=audio_bytes, mime_type="audio/wav"))
            parts.append(types.Part(text=text))
            response = self.client.models.generate_content(
                model=self.model_name, contents=parts,
                config=types.GenerateContentConfig(system_instruction=SYSTEM_INSTRUCTION, response_mime_type="application/json"),
            )
            return _parse_ai_response(response.text)

        import google.generativeai as genai
        contents = []
        if image_bytes:
            contents.append({"inline_data": {"mime_type": "image/jpeg", "data": image_bytes}})
        if audio_bytes:
            contents.append({"inline_data": {"mime_type": "audio/wav", "data": audio_bytes}})
        contents.append(text)
        model = genai.GenerativeModel(model_name=self.model_name, system_instruction=SYSTEM_INSTRUCTION)
        response = model.generate_content(contents, generation_config={"response_mime_type": "application/json"})
        return _parse_ai_response(response.text)


class OpenAICompatibleProvider:
    def __init__(self, name, api_key, model_name, base_url, **kwargs):
        self.name = name
        self.api_key = api_key
        self.model_name = model_name
        self.base_url = base_url

        try:
            import openai
            kwargs_openai = {"api_key": api_key or "no-key"}
            if base_url:
                kwargs_openai["base_url"] = base_url
            self.client = openai.OpenAI(**kwargs_openai)
            logger.info(f"{name} provider initialized (base_url={base_url or 'default'})")
        except ImportError:
            raise ImportError("openai package not installed. Run: pip install openai")

    def query(self, prompt, image_bytes, audio_bytes):
        messages = _build_openai_messages(prompt, image_bytes, audio_bytes)
        try:
            response = self.client.chat.completions.create(
                model=self.model_name, messages=messages, temperature=0.7,
            )
            return _parse_ai_response(response.choices[0].message.content)
        except Exception as e:
            if audio_bytes and "audio" in str(e).lower():
                logger.warning(f"Audio not supported, retrying without audio")
                image_msg = _build_openai_messages(prompt, image_bytes, None)
                if prompt:
                    image_msg[-1]["content"] = prompt
                else:
                    image_msg[-1]["content"] = "使用者嘗試發送語音訊息，但此 AI 模型不支援語音辨識。請用繁體中文友善地回覆，告訴使用者：「抱歉，我目前無法辨識語音，請用文字輸入告訴我你想說什麼！」"
                response = self.client.chat.completions.create(
                    model=self.model_name, messages=image_msg, temperature=0.7,
                )
                return _parse_ai_response(response.choices[0].message.content)
            raise


class MockProvider:
    name = "mock"

    def __init__(self, **kwargs):
        pass

    def query(self, prompt, image_bytes, audio_bytes):
        import random
        if audio_bytes:
            return {"emotion": "happy", "response": "我聽到了你的語音！目前是離線模擬模式。"}
        prompt_lower = prompt.lower() if prompt else ""
        if any(k in prompt_lower for k in ["開心", "快樂", "happy"]):
            return {"emotion": "happy", "response": "看到你這麼開心，我也充滿能量！"}
        elif any(k in prompt_lower for k in ["難過", "傷心", "sad"]):
            return {"emotion": "sad", "response": "別難過了，我就在這裡陪著你。"}
        elif any(k in prompt_lower for k in ["想", "think", "why"]):
            return {"emotion": "thinking", "response": "這真是一個有趣的問題！"}
        return random.choice([
            {"emotion": "neutral", "response": f"你說了：「{prompt}」對吧？"},
            {"emotion": "happy", "response": "跟你聊天真開心！"},
            {"emotion": "neutral", "response": "我在聽喔！"},
        ])


PROVIDERS = {
    "gemini": lambda **kw: GeminiProvider(**kw),
    "openai": lambda **kw: OpenAICompatibleProvider(name="openai", base_url=kw.pop("base_url", None), **kw),
    "local": lambda **kw: OpenAICompatibleProvider(name="local", base_url=kw.pop("base_url", "http://localhost:11434/v1"), **kw),
    "openrouter": lambda **kw: OpenAICompatibleProvider(name="openrouter", base_url=kw.pop("base_url", "https://openrouter.ai/api/v1"), **kw),
}

PROVIDER_MODELS = {
    "gemini": ["gemini-2.5-flash", "gemini-2.5-pro", "gemini-1.5-flash", "gemini-1.5-pro"],
    "openai": ["gpt-4o", "gpt-4o-mini", "gpt-3.5-turbo", "gpt-4-turbo"],
    "local": ["llama3", "mistral", "qwen2", "phi3", "gemma2", "deepseek-v3", "yi-34b"],
    "openrouter": ["openai/gpt-4o-mini", "openai/gpt-4o", "anthropic/claude-3.5-sonnet", "meta-llama/llama-3-8b-instruct"],
}


class AIBrain:
    def __init__(self, provider="mock", api_key="", model_name="", base_url="", **kwargs):
        self.provider_name = provider
        self.provider = None
        self.mode = "mock"
        self._init_provider(provider, api_key, model_name, base_url, **kwargs)

    def _init_provider(self, provider, api_key, model_name, base_url, **kwargs):
        factory = PROVIDERS.get(provider)
        if not factory:
            self.provider = MockProvider()
            self.mode = "mock"
            return
        try:
            self.provider = factory(api_key=api_key, model_name=model_name, base_url=base_url, **kwargs)
            self.provider_name = provider
            self.mode = provider if provider != "mock" else "mock"
            logger.info(f"AI provider: {provider} ({model_name})")
        except Exception as e:
            logger.warning(f"Failed to init {provider}: {e}. Using mock.")
            self.provider = MockProvider()
            self.mode = "mock"

    def set_provider(self, provider, api_key="", model_name="", base_url=""):
        self._init_provider(provider, api_key, model_name, base_url)

    def query(self, prompt=None, image_bytes=None, audio_bytes=None):
        try:
            return self.provider.query(prompt=prompt, image_bytes=image_bytes, audio_bytes=audio_bytes)
        except Exception as e:
            logger.error(f"AI query failed: {e}. Using mock.")
            return MockProvider().query(prompt=prompt, image_bytes=image_bytes, audio_bytes=audio_bytes)
