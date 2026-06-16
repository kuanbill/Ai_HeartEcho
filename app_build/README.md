# 陪伴機器人 2D 雙眼表情與雙向語音/文字交談 Windows 原型 (v1.3)

這是一個陪伴機器人的大腦與視覺核心前置原型，支援**動態視窗縮放**、**雙模態中文語音/文字交談**，以及**高互動式系統狀態列與男女聲語音選項**。

## 專案架構
```text
app_build/
│
├── requirements.txt         # 相依套件列表
├── vision_processing.py     # MediaPipe 臉部與視線特徵點處理模組 (含即時繪圖標記與鏡像設定)
├── voice_recorder.py        # 麥克風音訊異步錄音模組
├── eyes_engine.py           # Pygame 眼睛渲染與動畫表情引擎 (含可點擊互動之系統狀態列)
├── main.py                  # 主程式與多模態 Gemini API 及男女聲語音合成 (TTS) 串接
└── README.md                # 專案執行說明文件 (本檔案)
```

## 功能特點
1. **互動式系統狀態面板 (Interactive Dashboard)**：
   - Pygame 視窗頂部設有高科技質感狀態列，劃分為五個區塊，各別列出目前系統配置。
   - 區塊支援**滑鼠懸停高亮效果**，可直接點擊進行設定切換！
2. **語音選項（男女聲切換）**：
   - 支援切換男聲或女聲朗讀。
   - 您可以按下鍵盤 **`V`** 鍵，或直接點擊頂部狀態列的 **`VOICE`** 面板進行切換。
   - 切換時，機器人會即時用語音朗讀「已切換為女聲」或「已切換為男聲」以提供即時音訊反饋。
3. **Webcam 狀態與除錯視窗**：
   - 顯示 `CAM: ACTIVE (SHOW)` / `CAM: ACTIVE (HIDE)`。
   - 可按 **`C`** 鍵或點擊頂部 **`CAM`** 面板來顯示/隱藏獨立視訊視窗。視訊視窗會標註臉部 478 個點與藍色中心十字線。
4. **鏡像對齊 (Mirroring)**：
   - 顯示 `MIRROR: ON` / `MIRROR: OFF`。
   - 可按 **`M`** 鍵或點擊頂部 **`MIRROR`** 面板翻轉瞳孔水平運動方向，以對齊您的 Webcam 左右鏡像配置。
5. **AI 連線狀態**：
   - 顯示 `AI: ONLINE (GEMINI)`（綠色，使用 API 金鑰）或 `AI: OFFLINE (LOCAL)`（紅色，未設定 API 金鑰並啟用本地模擬對話）。
6. **中文 IME 輸入**：
   - 打字框完整相容 Windows 各式中文輸入法，候選字視窗會貼心顯示在輸入位置旁。

---

## 安裝與執行步驟

### 1. 建立並啟用 Python 虛擬環境
建議在 `app_build/` 目錄下建立獨立的虛擬環境：

```bash
cd app_build
python -m venv venv
```

啟用虛擬環境：
* **PowerShell**:
  ```powershell
  .\venv\Scripts\activate
  ```
* **Command Prompt (CMD)**:
  ```cmd
  venv\Scripts\activate
  ```

### 2. 安裝相依套件
在虛擬環境中，安裝 `requirements.txt`：

```bash
pip install -r requirements.txt
```

### 3. 設定 Gemini API 金鑰 (選填)
若要啟用真實的 Gemini 多模態對話，請在環境變數中設定您的 `GEMINI_API_KEY`：

* **Windows PowerShell**:
  ```powershell
  $env:GEMINI_API_KEY="您的金鑰內容"
  ```
* **Windows CMD**:
  ```cmd
  set GEMINI_API_KEY=您的金鑰內容
  ```

### 4. 啟動原型程式
執行主程式：

```bash
python main.py
```

---

## 互動指令與可點擊面板對照表
| 項目 | 面板名稱 | 鍵盤按鍵 | 點擊/觸發效果 |
| :--- | :--- | :--- | :--- |
| **AI 狀態** | `AI: ONLINE / OFFLINE` | - | 顯示目前是否成功連線至 Google Gemini API |
| **視訊視窗** | `CAM: ACTIVE / INACTIVE` | **`C`** 鍵 | 顯示或隱藏獨立的 Webcam 追蹤與特徵點 debug 視窗 |
| **語音性別** | `VOICE: FEMALE / MALE` | **`V`** 鍵 | 切換 SAPI 朗讀人聲 (女聲 / 男聲)，並播放確認語音 |
| **水平鏡像** | `MIRROR: ON / OFF` | **`M`** 鍵 | 翻轉瞳孔追蹤的左右方向，使眼神對焦符合您的視訊配置 |
| **語音交談** | - | **`SPACE`** 鍵 | 按一下啟動錄音（眼睛變粉紅呼吸），再按一下停止並傳送語音 |
| **文字打字** | - | **`TAB`** 鍵 | 點選底部輸入框，即可使用中文輸入法打字對話，`Enter` 送出 |
| **退出程式** | - | **`ESC`** 鍵 | 關閉視窗並釋放所有 MediaPipe 與相機資源 |
