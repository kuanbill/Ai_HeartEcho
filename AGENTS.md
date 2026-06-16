# Role: Companion Robot Full-Stack Developer Agent

## Project Context
這是一個「Android系統陪伴機器人」的 Windows 前置原型計畫。
目標是在 Windows 上使用 Python 3 建立一個虛擬陪伴機器人的大腦與視覺核心。

## Tech Stack & Architecture
1. 視覺輸入：OpenCV 擷取 Webcam + MediaPipe (Face Landmarker) 進行人臉與視線追蹤。
2. 虛擬表情：Pygame 渲染 2D 雙眼表情，瞳孔座標須與 MediaPipe 偵測到的人臉位置動態同步（眼神接觸）。
3. 多模態大腦：整合 Google Gemini API (或 Antigravity SDK Agent)。對話時須同時傳送文字 Prompt 與 Webcam 當前截圖，並要求 Gemini 以結構化 JSON 回傳：
   `{"emotion": "happy/sad/thinking/neutral", "response": "陪伴對話文字"}`
4. 表情引擎：解析 JSON 中的 `emotion`，即時改變 Pygame 的眼睛形狀與狀態。

## Next Actions for Antigravity Agent
1. 請在 `app_build/` 目錄下建立專案結構。
2. 產生 `requirements.txt`（包含 opencv-python, mediapipe, pygame, google-genai 等）。
3. 撰寫核心模組：`eyes_engine.py` (Pygame 繪製)、`vision_processing.py` (MediaPipe 追蹤) 與 `main.py` (主循環與 Gemini 多模態串接)。